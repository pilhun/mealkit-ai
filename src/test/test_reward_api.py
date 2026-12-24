from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.plus_prompt import DISCLOSURE, SHARE_POINTS
from src.app import mealkit_app
from src.app.main import app

# 1. 실제 DB·AI 없이 고객 홍보 리워드 시험판(후기 공유·모의 포인트)을 시험합니다.
ADMIN = {"Authorization": "Bearer demo-admin"}
MEMBER = {"Authorization": "Bearer demo-member"}
OTHER = {"Authorization": "Bearer other-member"}
KIT = {"kit_id": 1, "name": "차돌 된장찌개", "price": 15900, "tags": "국물", "steps": "1."}
SHARE = {"id": 5, "user_id": "demo-member", "order_id": 3, "kit_id": 1, "channel": "instagram", "status": "초안",
         "comment": "차돌 된장찌개 국물이 진했어요"}
DRAFT = {"order_id": 3, "kit_id": 1, "channel": "instagram", "comment": "아이랑 같이 먹었는데 국물이 진했어요"}


class RewardTests(TestCase):
    def setUp(self):
        mealkit_app.ai_calls.clear()
        self.client = self.enterContext(TestClient(app))
        self.auth = self.enterContext(patch("src.app.auth.auth_client")).return_value
        self.auth.get_user.side_effect = lambda token: SimpleNamespace(user=SimpleNamespace(id=token))
        self.enterContext(patch.dict("os.environ", {"AICHAT_ADMIN_USER_IDS": "demo-admin"}))
        self.enterContext(patch("src.db.mealkit.get_kit", return_value=KIT))
        self.llm = self.enterContext(patch("src.app.mealkit_app.ask_llm"))
        self.r = {name: self.enterContext(patch(f"src.db.reward.{name}")) for name in (
            "order_has_kit", "active_share_exists", "save_share", "get_share", "update_share",
            "list_shares", "point_balance", "point_history", "add_points")}
        self.r["active_share_exists"].return_value = False
        self.r["save_share"].side_effect = lambda record: {"id": 5, **record}

    # ── 초안 ──
    def test_draft_only_for_buyer(self):
        # 2. 내가 주문하지 않은 상품이면 403, AI를 부르지 않습니다. 로그인 안 하면 401
        self.r["order_has_kit"].return_value = False
        self.assertEqual(self.client.post("/mealkit/shares/draft", json=DRAFT, headers=MEMBER).status_code, 403)
        self.assertEqual(self.client.post("/mealkit/shares/draft", json=DRAFT).status_code, 401)
        self.llm.assert_not_called()

    def test_draft_puts_disclosure_first_and_reviews(self):
        # 3. AI가 다듬은 글 맨 첫 줄에 광고 표시가 들어가고, 금지 표현은 검수에서 걸립니다.
        self.r["order_has_kit"].return_value = True
        self.llm.return_value = {"model": "m", "answer": "아이랑 같이 먹었는데 차돌 된장찌개 국물이 진했어요.\n#오끼"}
        body = self.client.post("/mealkit/shares/draft", json=DRAFT, headers=MEMBER).json()
        self.assertTrue(body["body"].startswith(DISCLOSURE))
        self.assertEqual((body["status"], body["issues"]), ("초안", []))
        self.assertIn("customer_comment", self.llm.call_args.args[0])
        self.llm.return_value = {"model": "m", "answer": "차돌 된장찌개 최고! 무료배송"}
        body = self.client.post("/mealkit/shares/draft", json=DRAFT, headers=MEMBER).json()
        self.assertIn("금지 표현: 무료, 최고", body["issues"])

    def test_draft_duplicate_and_short_comment(self):
        # 4. 같은 주문·상품으로 이미 공유했으면 409, 소감이 10자 미만이면 422
        self.r["order_has_kit"].return_value = True
        self.r["active_share_exists"].return_value = True
        self.assertEqual(self.client.post("/mealkit/shares/draft", json=DRAFT, headers=MEMBER).status_code, 409)
        self.assertEqual(self.client.post("/mealkit/shares/draft", json={**DRAFT, "comment": "맛있음"}, headers=MEMBER).status_code, 422)

    # ── 제출 ──
    def test_submit_checks_owner_url_and_review(self):
        # 5. 남의 공유는 404, 채널 사이트가 아닌 주소는 422, 금지 표현은 422, 표시 문구가 빠져도 서버가 다시 넣음
        self.r["get_share"].return_value = SHARE
        self.r["update_share"].side_effect = lambda share_id, fields, **kw: [{**SHARE, **fields}]
        good = {"body": "차돌 된장찌개 국물이 진했어요.", "url": "https://www.instagram.com/p/abc123"}
        self.assertEqual(self.client.post("/mealkit/shares/5/submit", json=good, headers=OTHER).status_code, 404)
        bad_url = {**good, "url": "https://evil.example.com/instagram.com"}
        self.assertEqual(self.client.post("/mealkit/shares/5/submit", json=bad_url, headers=MEMBER).status_code, 422)
        http_url = {**good, "url": "http://www.instagram.com/p/abc123"}
        self.assertEqual(self.client.post("/mealkit/shares/5/submit", json=http_url, headers=MEMBER).status_code, 422)
        banned = {**good, "body": "차돌 된장찌개 할인해서 샀어요 최고"}
        self.assertEqual(self.client.post("/mealkit/shares/5/submit", json=banned, headers=MEMBER).status_code, 422)
        ok = self.client.post("/mealkit/shares/5/submit", json=good, headers=MEMBER)
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.json()["body"].startswith(DISCLOSURE))
        self.assertEqual(ok.json()["status"], "제출")

    # ── 관리자 확인 ──
    def test_review_requires_admin_and_disclosure_check(self):
        # 6. 회원은 403, 표시 확인 체크 없이 승인하면 422, 승인하면 500P 적립, 제출 상태가 아니면 409
        self.assertEqual(self.client.post("/mealkit/admin/shares/5/review", json={"approve": True, "disclosure_checked": True}, headers=MEMBER).status_code, 403)
        self.assertEqual(self.client.post("/mealkit/admin/shares/5/review", json={"approve": True}, headers=ADMIN).status_code, 422)
        self.r["update_share"].return_value = [{**SHARE, "status": "승인"}]
        ok = self.client.post("/mealkit/admin/shares/5/review", json={"approve": True, "disclosure_checked": True}, headers=ADMIN)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(self.r["add_points"].call_args.args[:2], ("demo-member", SHARE_POINTS))
        self.r["update_share"].return_value = []
        self.assertEqual(self.client.post("/mealkit/admin/shares/5/review", json={"approve": False}, headers=ADMIN).status_code, 409)

    def test_reject_gives_no_points(self):
        # 7. 반려는 포인트를 주지 않습니다.
        self.r["update_share"].return_value = [{**SHARE, "status": "반려"}]
        self.client.post("/mealkit/admin/shares/5/review", json={"approve": False}, headers=ADMIN)
        self.r["add_points"].assert_not_called()

    # ── 포인트로 주문 ──
    def test_order_uses_points_within_balance(self):
        # 8. 잔액보다 많이 쓰면 400, 쓰면 결제 금액에서 빠지고 장부에 -로 기록됩니다.
        db = self.enterContext(patch("src.db.shop.get_client")).return_value
        table = db.table.return_value
        table.select.return_value.in_.return_value.execute.return_value.data = [{"kit_id": 1, "name": "차돌 된장찌개", "price": 15900}]
        table.insert.return_value.execute.return_value.data = [{"order_id": 9}]
        self.r["point_balance"].return_value = 600
        base = {"items": [{"kit_id": 1, "qty": 1}], "receiver": "테스트"}
        self.assertEqual(self.client.post("/mealkit/orders", json={**base, "points_use": 1000}, headers=MEMBER).status_code, 400)
        response = self.client.post("/mealkit/orders", json={**base, "points_use": 500}, headers=MEMBER)
        self.assertEqual(response.status_code, 201)
        order = table.insert.call_args_list[-2].args[0]
        self.assertEqual((order["total"], order["points_used"]), (15900 + 3000 - 500, 500))
        self.assertEqual(self.r["add_points"].call_args.args[:2], ("demo-member", -500))

    def test_order_without_points_is_unchanged(self):
        # 9. 포인트를 안 쓰면 예전과 똑같이 저장되고 포인트 장부를 건드리지 않습니다.
        db = self.enterContext(patch("src.db.shop.get_client")).return_value
        table = db.table.return_value
        table.select.return_value.in_.return_value.execute.return_value.data = [{"kit_id": 1, "name": "차돌 된장찌개", "price": 15900}]
        table.insert.return_value.execute.return_value.data = [{"order_id": 9}]
        self.client.post("/mealkit/orders", json={"items": [{"kit_id": 1, "qty": 1}], "receiver": "테스트"}, headers=MEMBER)
        self.assertNotIn("points_used", table.insert.call_args_list[0].args[0])
        self.r["point_balance"].assert_not_called()
        self.r["add_points"].assert_not_called()

    def test_my_points(self):
        # 10. 내 포인트 잔액·내역은 로그인한 본인 것만
        self.r["point_balance"].return_value = 500
        self.r["point_history"].return_value = [{"amount": 500, "reason": "후기 공유 #5 승인"}]
        self.assertEqual(self.client.get("/mealkit/points/me").status_code, 401)
        body = self.client.get("/mealkit/points/me", headers=MEMBER).json()
        self.assertEqual((body["balance"], body["per_share"]), (500, SHARE_POINTS))
        self.r["point_balance"].assert_called_with("demo-member")

    def test_added_sentences_are_flagged(self):
        # 11. (12-24 실제 시험에서 발견) AI가 소감에 없는 문장을 덧붙이면 초안에 경고, 그대로 제출하면 422
        self.r["order_has_kit"].return_value = True
        self.llm.return_value = {"model": "m", "answer": "차돌 된장찌개 국물이 진했어요.\n아이들이 잘 먹네요.\n다음에 또 먹어야겠어요.\n#오끼"}
        body = self.client.post("/mealkit/shares/draft", json={**DRAFT, "comment": "차돌 된장찌개 국물이 진했어요"}, headers=MEMBER).json()
        self.assertTrue(any("문장이 늘었" in issue for issue in body["issues"]))
        self.r["get_share"].return_value = SHARE
        bad = {"body": body["body"], "url": "https://www.instagram.com/p/abc123"}
        self.assertEqual(self.client.post("/mealkit/shares/5/submit", json=bad, headers=MEMBER).status_code, 422)
        self.r["update_share"].side_effect = lambda share_id, fields, **kw: [{**SHARE, **fields}]
        fixed = {"body": "차돌 된장찌개 국물이 진했어요.\n#오끼 #된장찌개", "url": "https://www.instagram.com/p/abc123"}
        self.assertEqual(self.client.post("/mealkit/shares/5/submit", json=fixed, headers=MEMBER).status_code, 200)

    def test_hashtag_name_is_accepted(self):
        # 12. 상품 이름을 해시태그(띄어쓰기 없이)로만 넣어도 검수 통과
        from src.api.plus_prompt import review_share, with_disclosure
        self.assertEqual(review_share(with_disclosure("간이 아이들 먹기 좋아요.\n#차돌된장찌개"), "차돌 된장찌개"), [])
        self.assertEqual(review_share(with_disclosure("간이 아이들 먹기 좋아요."), "차돌 된장찌개"), ["상품 이름 없음"])
