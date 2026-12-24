import base64
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.app import mealkit_app
from src.app.main import app
from src.db import plus

# 1. 실제 DB·AI 없이 확장 기능(홍보 문구 고도화·피드백·FAQ·대시보드·사진 평가)을 시험합니다.
ADMIN = {"Authorization": "Bearer demo-admin"}
MEMBER = {"Authorization": "Bearer demo-member"}
KIT = {"kit_id": 1, "name": "차돌 된장찌개", "price": 15900, "servings": 2, "cook_min": 20, "spicy": 1,
       "tags": "국물", "ingredients": "차돌박이,된장,두부", "allergens": "대두,소고기", "steps": "1. 끓입니다."}
CHAT_ID = "0f8fad5b-d9cb-469f-a165-70867728950e"
FAQS = [
    {"id": 1, "kit_id": None, "question": "보관은?", "answer": "냉장 보관", "keywords": "보관,냉장"},
    {"id": 2, "kit_id": 1, "question": "차돌은 언제?", "answer": "끓을 때", "keywords": "차돌,언제,넣"},
    {"id": 3, "kit_id": 5, "question": "닭 익음?", "answer": "속이 하얗게", "keywords": "익,닭,언제"},
    {"id": 4, "kit_id": None, "question": "간 맞추기", "answer": "물 추가", "keywords": "짜,싱거"},
]


def png_data_url(size=100):
    return "data:image/png;base64," + base64.b64encode(b"\x89PNG" + b"0" * size).decode()


class PlusTests(TestCase):
    def setUp(self):
        mealkit_app.ai_calls.clear()
        self.client = self.enterContext(TestClient(app))
        self.auth = self.enterContext(patch("src.app.auth.auth_client")).return_value
        self.auth.get_user.side_effect = lambda token: SimpleNamespace(user=SimpleNamespace(id=token))
        self.enterContext(patch.dict("os.environ", {"AICHAT_ADMIN_USER_IDS": "demo-admin"}))
        self.get_kit = self.enterContext(patch("src.db.mealkit.get_kit", return_value=KIT))
        self.llm = self.enterContext(patch("src.app.mealkit_app.ask_llm"))
        self.db = self.enterContext(patch("src.db.plus.get_client")).return_value
        self.table = self.db.table.return_value

    # ── 홍보 문구 고도화 ──
    def test_promo_v2_requires_admin(self):
        # 2. 손님은 401, 일반 회원은 403, 둘 다 AI를 부르지 않습니다.
        body = {"kit_id": 1, "channels": ["instagram"]}
        self.assertEqual(self.client.post("/mealkit/promo/v2", json=body).status_code, 401)
        self.assertEqual(self.client.post("/mealkit/promo/v2", json=body, headers=MEMBER).status_code, 403)
        self.llm.assert_not_called()

    def test_promo_v2_reviews_each_channel_and_saves_history(self):
        # 3. 세 채널 문구를 검수: 통과 / 금지 표현 / 가격 다름 이 각각 기록됩니다.
        self.enterContext(patch("src.db.plus.favorite_examples", return_value={"instagram": "예시"}))
        self.llm.return_value = {"model": "m", "answer": json.dumps({
            "instagram": "차돌 된장찌개 15,900원 #국물",
            "daangn": "차돌 된장찌개 15900원, 오늘만 무료!",
            "blog": "차돌 된장찌개를 소개합니다. 맛있어요.",
        }, ensure_ascii=False)}
        self.table.insert.return_value.execute.return_value.data = [{"id": 1}, {"id": 2}, {"id": 3}]
        body = {"kit_id": 1, "channels": ["instagram", "daangn", "blog"], "tone": "정중"}
        response = self.client.post("/mealkit/promo/v2", json=body, headers=ADMIN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["examples_used"], ["instagram"])
        rows = self.table.insert.call_args.args[0]
        self.assertEqual([row["passed"] for row in rows], [True, False, False])
        self.assertIn("금지 표현: 무료", rows[1]["issues"])
        self.assertIn("가격", rows[2]["issues"])
        self.assertEqual({row["created_by"] for row in rows}, {"demo-admin"})
        self.assertIn("합니다체", self.llm.call_args.args[0])

    def test_promo_v2_missing_channel_is_502_and_duplicate_channel_is_422(self):
        # 4. AI가 채널 하나를 빠뜨리면 502(저장 안 함), 같은 채널 두 번은 422 입니다.
        self.enterContext(patch("src.db.plus.favorite_examples", return_value={}))
        self.llm.return_value = {"model": "m", "answer": '{"instagram": "차돌 된장찌개 15900원"}'}
        body = {"kit_id": 1, "channels": ["instagram", "blog"]}
        self.assertEqual(self.client.post("/mealkit/promo/v2", json=body, headers=ADMIN).status_code, 502)
        self.table.insert.assert_not_called()
        body = {"kit_id": 1, "channels": ["blog", "blog"]}
        self.assertEqual(self.client.post("/mealkit/promo/v2", json=body, headers=ADMIN).status_code, 422)

    def test_promo_favorite_and_history_are_admin_only(self):
        # 5. 즐겨찾기·이력은 관리자만 씁니다.
        self.table.update.return_value.eq.return_value.execute.return_value.data = [{"id": 3, "favorite": True}]
        self.assertEqual(self.client.patch("/mealkit/promos/3", json={"favorite": True}, headers=MEMBER).status_code, 403)
        response = self.client.patch("/mealkit/promos/3", json={"favorite": True}, headers=ADMIN)
        self.assertEqual(response.json()["favorite"], True)
        self.assertEqual(self.client.get("/mealkit/promos", headers=MEMBER).status_code, 403)

    # ── 피드백·Few-shot·FAQ ──
    def test_feedback_only_updates_own_cooking_answer(self):
        # 6. 내 조리 답변이면 200, 남의 기록이거나 없으면 404, 번호 형식이 틀리면 422
        chain = self.table.update.return_value.eq.return_value.eq.return_value.eq.return_value
        chain.execute.return_value.data = [{"id": CHAT_ID}]
        response = self.client.post(f"/mealkit/chats/{CHAT_ID}/feedback", json={"helpful": True}, headers=MEMBER)
        self.assertEqual(response.status_code, 200)
        self.table.update.assert_called_with({"helpful": True})
        self.table.update.return_value.eq.return_value.eq.assert_called_with("user_id", "demo-member")
        chain.execute.return_value.data = []
        self.assertEqual(self.client.post(f"/mealkit/chats/{CHAT_ID}/feedback", json={"helpful": False}, headers=MEMBER).status_code, 404)
        self.assertEqual(self.client.post("/mealkit/chats/abc/feedback", json={"helpful": True}).status_code, 422)

    def test_search_faqs_uses_keywords_and_kit(self):
        # 7. 질문 키워드가 맞는 FAQ만, 그 상품 것과 공통 것만, 최대 2개 고릅니다.
        found = plus.search_faqs(FAQS, 1, "차돌은 언제 넣고 보관은 어떻게 해요?")
        self.assertEqual([faq["question"] for faq in found], ["차돌은 언제?", "보관은?"])
        self.assertEqual(plus.search_faqs(FAQS, 1, "안녕하세요"), [])

    def test_cook_adds_examples_and_faqs_and_returns_sources(self):
        # 8. 조리 답변 프롬프트에 👍 예시와 FAQ가 들어가고, 응답에 기록 번호와 참고 자료가 옵니다.
        self.enterContext(patch("src.db.mealkit.recent_cooking_chats", return_value=[]))
        self.enterContext(patch("src.db.mealkit.save_chat", return_value=CHAT_ID))
        self.enterContext(patch("src.db.plus.helpful_examples", return_value=[{"question": "Q", "answer": "좋은 답"}]))
        self.enterContext(patch("src.db.plus.list_faqs", return_value=FAQS))
        self.llm.return_value = {"model": "m", "answer": "끓기 시작하면 넣으세요."}
        response = self.client.post("/mealkit/cook", json={"kit_id": 1, "question": "차돌은 언제 넣어요?"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["chat_id"], CHAT_ID)
        self.assertEqual(response.json()["sources"], ["차돌은 언제?"])
        prompt = self.llm.call_args.args[0]
        self.assertIn("store_faqs", prompt)
        self.assertIn("good_answer_examples", prompt)

    def test_cook_still_works_when_references_fail(self):
        # 9. FAQ·예시를 못 읽어도 조리 답변은 그대로 나옵니다.
        from src.db.errors import DatabaseUnavailable
        self.enterContext(patch("src.db.mealkit.recent_cooking_chats", return_value=[]))
        self.enterContext(patch("src.db.mealkit.save_chat", return_value=None))
        self.enterContext(patch("src.db.plus.helpful_examples", side_effect=DatabaseUnavailable))
        self.llm.return_value = {"model": "m", "answer": "단계대로 하세요."}
        response = self.client.post("/mealkit/cook", json={"kit_id": 1, "question": "다음은요?"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sources"], [])
        self.assertNotIn("store_faqs", self.llm.call_args.args[0])

    def test_faq_list_is_public_and_changes_are_admin_only(self):
        # 10. FAQ 목록은 누구나, 추가·삭제는 관리자만
        self.enterContext(patch("src.db.plus.list_faqs", return_value=FAQS))
        self.assertEqual(len(self.client.get("/mealkit/faqs").json()), 4)
        body = {"question": "새 질문", "answer": "새 답"}
        self.assertEqual(self.client.post("/mealkit/faqs", json=body, headers=MEMBER).status_code, 403)
        self.table.insert.return_value.execute.return_value.data = [{"id": 9, **body}]
        self.assertEqual(self.client.post("/mealkit/faqs", json=body, headers=ADMIN).status_code, 201)

    # ── 대시보드 ──
    def test_admin_stats(self):
        # 11. 대시보드는 관리자만, DB 집계 + 서버의 AI 호출 수
        self.enterContext(patch("src.db.plus.stats", return_value={"orders": 2, "revenue": 31800}))
        self.assertEqual(self.client.get("/mealkit/admin/stats", headers=MEMBER).status_code, 403)
        body = self.client.get("/mealkit/admin/stats", headers=ADMIN).json()
        self.assertEqual((body["orders"], body["revenue"], body["ai_calls_24h"]), (2, 31800, 0))

    def test_stats_calculation(self):
        # 12. 매출·평균·인기 상품·피드백 수 계산
        data = {
            "mk_orders": [{"total": 18900}, {"total": 12900}],
            "mk_order_items": [{"name": "A", "qty": 1}, {"name": "B", "qty": 3}, {"name": "A", "qty": 1}],
            "mk_chats": [{"type": "조리", "helpful": True}, {"type": "추천", "helpful": None}, {"type": "조리", "helpful": False}],
            "mk_promos": [{"passed": True}, {"passed": False}],
        }
        self.db.table.side_effect = lambda name: SimpleNamespace(select=lambda *_: SimpleNamespace(
            limit=lambda *_: SimpleNamespace(execute=lambda: SimpleNamespace(data=data[name]))))
        result = plus.stats()
        self.assertEqual((result["orders"], result["revenue"], result["avg_order"]), (2, 31800, 15900))
        self.assertEqual(result["top_kits"][0], {"name": "B", "qty": 3})
        self.assertEqual(result["feedback"], {"up": 1, "down": 1})
        self.assertEqual(result["promos"], {"total": 2, "passed": 1})

    # ── 사진 평가 ──
    def test_photo_check_validates_and_does_not_store(self):
        # 13. 사진 형식·크기 검사 후 3문장 평가 + 안내 문구. DB에 사진을 쓰지 않습니다.
        vision = self.enterContext(patch("src.app.plus_app.ask_gemini_image",
            return_value={"model": "g", "answer": "색이 좋아요. 대파를 더 넣어 보세요. 불을 줄이세요. 네 번째 문장."}))
        bad = self.client.post("/mealkit/photo-check", json={"kit_id": 1, "image": "data:text/plain;base64,aGVsbG8gd29ybGQgaGVsbG8gd29ybGQ="})
        self.assertEqual(bad.status_code, 422)
        big = self.client.post("/mealkit/photo-check", json={"kit_id": 1, "image": png_data_url(2 * 1024 * 1024 + 10)})
        self.assertEqual(big.status_code, 422)
        vision.assert_not_called()
        ok = self.client.post("/mealkit/photo-check", json={"kit_id": 1, "image": png_data_url()})
        self.assertEqual(ok.status_code, 200)
        self.assertNotIn("네 번째", ok.json()["comment"])
        self.assertIn("직접 확인", ok.json()["comment"])
        self.assertEqual(vision.call_args.args[2], "image/png")
        self.db.table.assert_not_called()
