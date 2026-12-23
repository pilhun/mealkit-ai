import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

from src.app import mealkit_app
from src.api.mealkit_prompt import ALLERGEN_NOTICE
from src.app.main import app
from src.db.mealkit import PUBLIC_FIELDS

# 1. 실제 계정과 DB에 연결하지 않고 시험할 가상 상품과 관리자 토큰입니다.
PRODUCT = {
    "name": "순한 버섯 수프",
    "price": 12900,
    "servings": 2,
    "cook_min": 15,
    "ingredients": "표고버섯,양파,채소 육수",
    "steps": "버섯을 손질하고 채소 육수와 함께 익힙니다.",
}
ADMIN = {"Authorization": "Bearer demo-admin"}
MEMBER = {"Authorization": "Bearer demo-member"}
COLLECTION = "/mealkit/kits"
DETAIL = f"{COLLECTION}/11"
RECOMMEND = "/mealkit/recommend"
COOK = "/mealkit/cook"
PROMO = "/mealkit/promo"
CHATS = "/mealkit/chats/demo-member"
CONDITIONS = {
    "people": 2, "max_min": 20, "spicy_ok": False,
    "likes": ["국물"], "dislikes": ["새우"], "question": "두 명이 먹을 순한 밀키트를 추천해 주세요.",
}
COOK_QUESTION = {"kit_id": 11, "question": "양파는 언제 넣나요?"}


class MealkitProductTests(TestCase):
    def setUp(self):
        # 2. 공통 인증 로직은 실행하되 외부 인증 서버와 DB 응답은 대신 제공합니다.
        mealkit_app.ai_calls.clear()
        self.client = self.enterContext(TestClient(app))
        self.auth = self.enterContext(patch("src.app.auth.auth_client")).return_value
        self.auth.get_user.side_effect = lambda token: SimpleNamespace(user=SimpleNamespace(id=token))
        self.enterContext(patch.dict("os.environ", {"AICHAT_ADMIN_USER_IDS": "demo-admin"}))
        self.get_db = self.enterContext(patch("src.db.mealkit.get_client"))
        self.table = self.get_db.return_value.table.return_value

    def test_public_list_is_paginated_without_authentication(self):
        # 3. 목록은 공개용 열만 읽고 상품 ID를 기준으로 페이지를 나눕니다.
        query = self.table.select.return_value.order.return_value.range.return_value
        query.execute.return_value.data = [{"kit_id": 11, "name": PRODUCT["name"]}]
        response = self.client.get(COLLECTION, params={"offset": 5, "limit": 2})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [{"kit_id": 11, "name": PRODUCT["name"]}])
        self.auth.get_user.assert_not_called()
        self.get_db.return_value.table.assert_called_once_with("mk_kits")
        self.table.select.assert_called_once_with(PUBLIC_FIELDS)
        self.table.select.return_value.order.assert_called_once_with("kit_id", desc=True)
        self.table.select.return_value.order.return_value.range.assert_called_once_with(5, 6)

    def test_admin_operations_reject_anonymous_users_and_members(self):
        # 4. 권한이 없는 상세 조회와 변경 요청은 DB에 도달하지 않습니다.
        cases = [
            ("GET", DETAIL, {}),
            ("POST", COLLECTION, {"json": PRODUCT}),
            ("PUT", DETAIL, {"json": PRODUCT}),
            ("DELETE", DETAIL, {}),
        ]
        for method, url, options in cases:
            with self.subTest(method=method):
                self.assertEqual(self.client.request(method, url, **options).status_code, 401)
                response = self.client.request(method, url, headers=MEMBER, **options)
                self.assertEqual(response.status_code, 403)
        self.get_db.assert_not_called()

    def test_admin_can_create_read_update_and_delete(self):
        # 5. 관리자는 등록·상세 조회·수정·삭제를 정상적으로 수행할 수 있습니다.
        record = {"kit_id": 11, **PRODUCT}
        self.table.insert.return_value.execute.return_value.data = [record]
        self.table.select.return_value.eq.return_value.execute.return_value.data = [record]
        self.table.update.return_value.eq.return_value.execute.return_value.data = [record]
        self.table.delete.return_value.eq.return_value.execute.return_value.data = [record]
        cases = [
            ("POST", COLLECTION, {"json": {**PRODUCT, "name": "  " + PRODUCT["name"] + "  "}}),
            ("GET", DETAIL, {}),
            ("PUT", DETAIL, {"json": PRODUCT}),
            ("DELETE", DETAIL, {}),
        ]
        for method, url, options in cases:
            with self.subTest(method=method):
                response = self.client.request(method, url, headers=ADMIN, **options)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), record)
        payload = self.table.insert.call_args.args[0]
        self.assertEqual(payload["name"], PRODUCT["name"])
        self.assertNotIn("kit_id", payload)
        self.table.select.return_value.eq.assert_called_once_with("kit_id", 11)
        self.table.update.return_value.eq.assert_called_once_with("kit_id", 11)
        self.table.delete.return_value.eq.assert_called_once_with("kit_id", 11)

    def test_duplicate_product_name_returns_409_on_create_and_update(self):
        # 6. 상품명 고유 위반은 등록과 수정에서 동일한 409 응답을 냅니다.
        conflict = APIError({
            "code": "23505",
            "message": 'duplicate key value violates unique constraint "mk_kits_name_uidx"',
            "details": "private database details",
            "hint": None,
        })
        self.table.insert.return_value.execute.side_effect = conflict
        self.table.update.return_value.eq.return_value.execute.side_effect = conflict
        for method, url in (("POST", COLLECTION), ("PUT", DETAIL)):
            with self.subTest(method=method):
                response = self.client.request(method, url, headers=ADMIN, json=PRODUCT)
                self.assertEqual(response.status_code, 409)
                self.assertNotIn("private database details", response.text)

    def test_missing_product_returns_404(self):
        # 7. 없는 상품을 조회하거나 변경하면 공통 404 응답을 냅니다.
        for query in (self.table.select, self.table.update, self.table.delete):
            query.return_value.eq.return_value.execute.return_value.data = []
        for method, options in (("GET", {}), ("PUT", {"json": PRODUCT}), ("DELETE", {})):
            with self.subTest(method=method):
                response = self.client.request(method, DETAIL, headers=ADMIN, **options)
                self.assertEqual(response.status_code, 404)

    def test_other_database_errors_use_common_503_response(self):
        # 8. 다른 제약 위반이나 연결 오류는 상품명 중복으로 분류하지 않습니다.
        self.table.insert.return_value.execute.side_effect = APIError({
            "code": "23505",
            "message": 'duplicate key value violates unique constraint "mk_kits_pkey"',
        })
        response = self.client.post(COLLECTION, headers=ADMIN, json=PRODUCT)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("mk_kits_pkey", response.text)
        self.get_db.side_effect = RuntimeError("private connection details")
        response = self.client.get(COLLECTION)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private connection details", response.text)

    def test_invalid_input_returns_422_without_database_calls(self):
        # 9. 잘못된 상품 정보, 상품 ID, 페이지 범위는 DB 접근 전에 거부합니다.
        for invalid in ({"name": "   "}, {"price": -1}, {"servings": 7}, {"cook_min": 181}, {"spicy": 4}, {"kit_id": 1}):
            with self.subTest(invalid=invalid):
                response = self.client.post(COLLECTION, headers=ADMIN, json={**PRODUCT, **invalid})
                self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get(f"{COLLECTION}/0", headers=ADMIN).status_code, 422)
        self.assertEqual(self.client.get(COLLECTION, params={"limit": 101}).status_code, 422)
        self.get_db.assert_not_called()

    def test_swagger_lists_product_operations_with_korean_summaries(self):
        # 10. 새 경로와 한글 요약이 Swagger 문서에 표시되는지 확인합니다.
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertEqual(set(paths[COLLECTION]), {"get", "post"})
        self.assertEqual(set(paths[f"{COLLECTION}/{{kit_id}}"]), {"get", "put", "delete"})
        for path in (COLLECTION, f"{COLLECTION}/{{kit_id}}"):
            for operation in paths[path].values():
                self.assertEqual(operation["tags"], ["밀키트 상품"])
                self.assertIn("밀키트", operation["summary"])

    def test_recommendation_filters_products_before_calling_model(self):
        # 11. DB 조건과 제외 재료를 먼저 적용하고 최종 추천만 저장하는지 확인합니다.
        query = self.table.select.return_value.gte.return_value.lte.return_value.lte.return_value
        page = query.order.return_value.order.return_value.order.return_value.range.return_value
        candidates = [
            {"kit_id": 11, "name": "순한 버섯 수프", "tags": "국물", "ingredients": "표고버섯,양파", "allergens": ""},
            {"kit_id": 12, "name": "새우 없는 이름의 전골", "tags": "국물", "ingredients": "새우,배추", "allergens": "새우"},
            {"kit_id": 13, "name": "순한 감자 수프", "tags": "국물", "ingredients": "감자,양파", "allergens": ""},
        ]
        page.execute.return_value.data = candidates
        model_result = {"model": "test-model", "answer": json.dumps({
            "picks": [
                {"kit_id": 12, "reason": "제외된 후보"},
                {"kit_id": 999, "reason": "목록 밖"},
                {"kit_id": 11, "reason": "버섯 국물"},
                {"kit_id": 11, "reason": "중복"},
                {"kit_id": 13, "reason": "감자 국물"},
            ], "tip": "따뜻하게 즐기세요.",
        })}
        with patch("src.app.mealkit_app.ask_llm", return_value=model_result) as ask:
            response = self.client.post(RECOMMEND, headers=MEMBER, json=CONDITIONS)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([pick["kit_id"] for pick in response.json()["picks"]], [11, 13])
        self.assertTrue(response.json()["tip"].endswith(ALLERGEN_NOTICE))
        self.table.select.return_value.gte.assert_called_once_with("servings", 2)
        self.table.select.return_value.gte.return_value.lte.assert_called_once_with("cook_min", 20)
        self.table.select.return_value.gte.return_value.lte.return_value.lte.assert_called_once_with("spicy", 0)
        prompt, provider = ask.call_args.args
        self.assertEqual(provider, "gemini")
        self.assertNotIn(candidates[1]["name"], prompt)
        stored = self.table.insert.call_args.args[0]
        self.assertEqual((stored["user_id"], stored["type"], stored["kit_id"]), ("demo-member", "추천", None))
        self.assertEqual(json.loads(stored["answer"]), response.json())

    def test_recommendation_with_no_candidates_skips_model(self):
        # 12. 적합한 후보가 없으면 모델을 호출하지 않고 빈 추천을 기록합니다.
        with (
            patch("src.db.mealkit.recommendation_candidates", return_value=[]),
            patch("src.app.mealkit_app.ask_llm") as ask,
        ):
            response = self.client.post(RECOMMEND, headers=MEMBER, json=CONDITIONS)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["picks"], [])
        self.assertIn("찾지 못했습니다", response.json()["tip"])
        ask.assert_not_called()
        self.assertEqual(self.table.insert.call_args.args[0]["model"], "filter")

    def test_invalid_model_json_does_not_create_chat(self):
        # 13. JSON 구문 또는 필수 구조가 잘못된 응답은 저장하지 않습니다.
        for answer in ("JSON 아님", '{"picks": [], "tip": 123}'):
            with (
                self.subTest(answer=answer),
                patch("src.db.mealkit.recommendation_candidates", return_value=[{"kit_id": 11}]),
                patch("src.app.mealkit_app.ask_llm", return_value={"model": "test-model", "answer": answer}),
            ):
                response = self.client.post(RECOMMEND, headers=MEMBER, json=CONDITIONS)
                self.assertEqual(response.status_code, 502)
                self.assertIn("JSON", response.json()["detail"])
        self.table.insert.assert_not_called()

    def test_recommendation_returns_only_valid_picks_when_less_than_two(self):
        # 14. 숫자처럼 보이는 값과 불리언 ID를 거르고 부족한 결과를 그대로 반환합니다.
        result = {"model": "test-model", "answer": json.dumps({
            "picks": [
                {"kit_id": True, "reason": "불리언 ID"},
                {"kit_id": "1", "reason": "문자열 ID"},
                {"kit_id": 11, "reason": "   "},
                {"kit_id": 11, "reason": "유효한 이유"},
            ], "tip": "추가 팁",
        })}
        with (
            patch("src.db.mealkit.recommendation_candidates", return_value=[{"kit_id": 1}, {"kit_id": 11}]),
            patch("src.app.mealkit_app.ask_llm", return_value=result),
        ):
            response = self.client.post(RECOMMEND, headers=MEMBER, json=CONDITIONS)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["picks"], [{"kit_id": 11, "reason": "유효한 이유"}])
        self.assertIn("1개", response.json()["tip"])

    def test_cooking_uses_selected_kit_and_user_history(self):
        # 15. 조리 단계와 본인·동일 상품의 최근 기록 3개를 전달하고 조리 답변을 저장합니다.
        self.table.select.return_value.eq.return_value.execute.return_value.data = [
            {"kit_id": 11, "allergens": "", **PRODUCT}
        ]
        selection = self.table.select.return_value
        user_query = selection.eq.return_value
        kit_query = user_query.eq.return_value
        type_query = kit_query.eq.return_value
        sorted_history = type_query.order.return_value.order.return_value
        sorted_history.limit.return_value.execute.return_value.data = [
            {"question": f"이전 질문 {number}", "answer": f"이전 답변 {number}"} for number in (3, 2, 1)
        ]
        response_text = "양파를 손질하세요. 표고버섯과 함께 넣으세요. 육수를 사용하세요. 네 번째 문장입니다."
        with patch("src.app.mealkit_app.ask_llm", return_value={"model": "test-model", "answer": response_text}) as ask:
            response = self.client.post(COOK, headers=MEMBER, json={**COOK_QUESTION, "provider": "openai"})
        self.assertEqual(response.status_code, 200)
        selection.eq.assert_any_call("user_id", "demo-member")
        user_query.eq.assert_called_once_with("kit_id", 11)
        kit_query.eq.assert_called_once_with("type", "조리")
        sorted_history.limit.assert_called_once_with(3)
        prompt, provider = ask.call_args.args
        prompt_data = json.loads(prompt.split("참고 데이터: ", 1)[1])
        self.assertEqual(prompt_data["kit"]["steps"], PRODUCT["steps"])
        self.assertEqual([row["question"] for row in prompt_data["history_oldest_first"]], [
            "이전 질문 1", "이전 질문 2", "이전 질문 3",
        ])
        self.assertEqual(provider, "openai")
        self.assertNotIn("네 번째 문장", response.json()["answer"])
        self.assertTrue(response.json()["answer"].endswith(ALLERGEN_NOTICE))
        stored = self.table.insert.call_args.args[0]
        self.assertEqual((stored["user_id"], stored["type"], stored["kit_id"]), ("demo-member", "조리", 11))
        self.assertEqual(stored["answer"], response.json()["answer"])

    def test_cooking_returns_404_before_calling_model_for_missing_kit(self):
        # 16. 상품이 없으면 모델을 호출하거나 조리 기록을 만들지 않습니다.
        self.table.select.return_value.eq.return_value.execute.return_value.data = []
        with patch("src.app.mealkit_app.ask_llm") as ask:
            response = self.client.post(COOK, headers=MEMBER, json=COOK_QUESTION)
        self.assertEqual(response.status_code, 404)
        ask.assert_not_called()
        self.table.insert.assert_not_called()

    def test_model_failure_returns_502_without_storing_chat(self):
        # 17. 모델의 접속 오류를 외부 세부 정보 없이 반환합니다.
        with (
            patch("src.db.mealkit.recommendation_candidates", return_value=[{"kit_id": 11}]),
            patch("src.app.mealkit_app.ask_llm", side_effect=RuntimeError("private model details")),
        ):
            response = self.client.post(RECOMMEND, headers=MEMBER, json=CONDITIONS)
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private model details", response.text)
        self.table.insert.assert_not_called()

    def test_guests_use_ai_without_login_and_keep_separate_ids(self):
        # 18-1. 손님은 로그인 없이 추천받고, 같은 브라우저는 같은 번호·다른 브라우저는 다른 번호를 씁니다.
        with patch("src.db.mealkit.recommendation_candidates", return_value=[]):
            first = self.client.post(RECOMMEND, json=CONDITIONS)
            self.assertEqual(first.status_code, 200)
            self.assertIn("HttpOnly", first.headers["set-cookie"])
            again = self.client.post(RECOMMEND, json=CONDITIONS)
            self.assertNotIn("set-cookie", again.headers)
            self.client.cookies.clear()
            self.client.post(RECOMMEND, json=CONDITIONS)
            self.client.cookies.clear()
            self.client.cookies.set("mk_guest", "demo-member")
            self.client.post(RECOMMEND, json=CONDITIONS)
        ids = [call.args[0]["user_id"] for call in self.table.insert.call_args_list]
        self.assertEqual(ids[0], ids[1])
        self.assertEqual(len(set(ids)), 3)
        self.assertTrue(all(user_id.startswith("guest-") for user_id in ids))
        self.assertNotIn("guest-demo-member", ids)

    def test_expired_login_falls_back_to_guest_but_not_for_admin_work(self):
        # 18-2. 만료된 로그인은 손님으로 처리하되 관리자 기능은 계속 401입니다.
        self.auth.get_user.side_effect = lambda token: None
        with patch("src.db.mealkit.recommendation_candidates", return_value=[]):
            self.assertEqual(self.client.post(RECOMMEND, headers=ADMIN, json=CONDITIONS).status_code, 200)
        self.assertEqual(self.client.post(COLLECTION, headers=ADMIN, json=PRODUCT).status_code, 401)
        self.assertEqual(self.client.delete(DETAIL).status_code, 401)

    def test_ai_call_limits_return_429_before_calling_model(self):
        # 18-3. 1분·하루 한도를 넘으면 모델을 부르지 않고, 시간이 지나면 다시 열립니다.
        with (
            patch("src.db.mealkit.recommendation_candidates", return_value=[{"kit_id": 11}]),
            patch("src.app.mealkit_app.ask_llm", return_value={"model": "m", "answer": '{"picks": [], "tip": ""}'}) as ask,
            patch("src.app.mealkit_app.monotonic", return_value=1000.0) as clock,
            patch("src.app.mealkit_app.AI_CALLS_PER_MINUTE", 2),
            patch("src.app.mealkit_app.AI_CALLS_PER_DAY", 3),
        ):
            def status():
                return self.client.post(RECOMMEND, json=CONDITIONS).status_code
            self.assertEqual([status(), status(), status()], [200, 200, 429])
            clock.return_value += 60
            self.assertEqual([status(), status()], [200, 429])
            self.assertEqual(ask.call_count, 3)
            clock.return_value += 86_400
            self.assertEqual(status(), 200)

    def test_ai_rejects_mismatched_user_id(self):
        # 18. 다른 사용자 UID 요청을 DB에 전달하기 전에 거부합니다.
        for path, body in ((RECOMMEND, CONDITIONS), (COOK, COOK_QUESTION)):
            with self.subTest(path=path):
                response = self.client.post(path, headers=MEMBER, json={**body, "user_id": "other-user"})
                self.assertEqual(response.status_code, 403)
        self.get_db.assert_not_called()

    def test_recommendation_accepts_json_wrapped_in_code_block(self):
        # 20. 모델이 JSON을 코드 블록으로 감싸도 정상 추천으로 읽습니다.
        answer = '```json\n{"picks": [{"kit_id": 11, "reason": "따뜻한 국물"}], "tip": "팁"}\n```'
        with (
            patch("src.db.mealkit.recommendation_candidates", return_value=[{"kit_id": 11}]),
            patch("src.app.mealkit_app.ask_llm", return_value={"model": "test-model", "answer": answer}),
        ):
            response = self.client.post(RECOMMEND, headers=MEMBER, json=CONDITIONS)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["picks"], [{"kit_id": 11, "reason": "따뜻한 국물"}])

    def test_promotion_is_admin_only(self):
        # 21. 미로그인 401, 일반 사용자 403이며 DB와 모델에 도달하지 않습니다.
        with patch("src.app.mealkit_app.ask_llm") as ask:
            self.assertEqual(self.client.post(PROMO, json={"kit_id": 11}).status_code, 401)
            self.assertEqual(self.client.post(PROMO, headers=MEMBER, json={"kit_id": 11}).status_code, 403)
        ask.assert_not_called()
        self.get_db.assert_not_called()

    def test_promotion_uses_registered_facts_and_returns_two_copies(self):
        # 22. 등록 정보만 전달하고 두 문구 끝에 알레르기 안내를 붙입니다. 기록은 저장하지 않습니다.
        kit = {"kit_id": 11, "spicy": 0, "tags": "국물", "allergens": "", "created_at": "2026-12-22", **PRODUCT}
        self.table.select.return_value.eq.return_value.execute.return_value.data = [kit]
        copies = {"instagram": f"{PRODUCT['name']} 12,900원 #버섯", "daangn": f"이웃님, {PRODUCT['name']} 12900원이에요."}
        with patch("src.app.mealkit_app.ask_llm", return_value={"model": "test-model", "answer": json.dumps(copies)}) as ask:
            response = self.client.post(PROMO, headers=ADMIN, json={"kit_id": 11, "provider": "openai"})
        self.assertEqual(response.status_code, 200)
        for channel, text in copies.items():
            self.assertEqual(response.json()[channel], f"{text}\n\n{ALLERGEN_NOTICE}")
        prompt, provider = ask.call_args.args
        self.assertEqual(provider, "openai")
        self.assertEqual(json.loads(prompt.split("참고 데이터: ", 1)[1])["kit"]["price"], 12900)
        self.assertNotIn("created_at", prompt)
        self.table.insert.assert_not_called()

    def test_promotion_rejects_wrong_facts_and_broken_answers(self):
        # 23. 이름·가격이 다르거나 문구가 빠진 응답은 화면에 내보내지 않습니다.
        kit = {"kit_id": 11, "spicy": 0, "tags": "", "allergens": "", **PRODUCT}
        self.table.select.return_value.eq.return_value.execute.return_value.data = [kit]
        good = f"{PRODUCT['name']} 12,900원"
        for answer in (
            "JSON 아님", "[]", json.dumps({"instagram": good}),
            json.dumps({"instagram": good, "daangn": "  "}),
            json.dumps({"instagram": good, "daangn": f"{PRODUCT['name']} 9,900원"}),
            json.dumps({"instagram": good, "daangn": f"{PRODUCT['name']} 112,900원"}),
            json.dumps({"instagram": "다른 수프 12,900원", "daangn": good}),
        ):
            with self.subTest(answer=answer), patch(
                "src.app.mealkit_app.ask_llm", return_value={"model": "test-model", "answer": answer}
            ):
                self.assertEqual(self.client.post(PROMO, headers=ADMIN, json={"kit_id": 11}).status_code, 502)

    def test_promotion_missing_kit_and_invalid_input(self):
        # 24. 없는 상품은 404, 잘못된 입력은 422이며 모델을 호출하지 않습니다.
        self.table.select.return_value.eq.return_value.execute.return_value.data = []
        with patch("src.app.mealkit_app.ask_llm") as ask:
            self.assertEqual(self.client.post(PROMO, headers=ADMIN, json={"kit_id": 11}).status_code, 404)
            for body in ({}, {"kit_id": 0}, {"kit_id": 11, "provider": "other"}, {"kit_id": 11, "price": 1}):
                self.assertEqual(self.client.post(PROMO, headers=ADMIN, json=body).status_code, 422)
        ask.assert_not_called()

    def test_history_admin_only_and_scoped_to_requested_user(self):
        # 19. 관리자만 지정한 사용자의 밀키트 기록을 조회·삭제할 수 있습니다.
        for method in ("GET", "DELETE"):
            self.assertEqual(self.client.request(method, CHATS).status_code, 401)
            self.assertEqual(self.client.request(method, CHATS, headers=MEMBER).status_code, 403)
        self.get_db.assert_not_called()

        query = self.table.select.return_value.eq.return_value.order.return_value.order.return_value
        query.range.return_value.execute.return_value.data = [{"user_id": "demo-member", "type": "조리"}]
        deletion = self.table.delete.return_value.eq.return_value.execute
        deletion.return_value.count = 1
        response = self.client.get(CHATS, headers=ADMIN, params={"offset": 5, "limit": 10})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [{"user_id": "demo-member", "type": "조리"}])
        response = self.client.delete(CHATS, headers=ADMIN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"deleted": 1})
        self.table.select.return_value.eq.assert_called_once_with("user_id", "demo-member")
        query.range.assert_called_once_with(5, 14)
        self.table.delete.assert_called_once_with(count="exact", returning="minimal")
        self.table.delete.return_value.eq.assert_called_once_with("user_id", "demo-member")
        self.assertTrue(all(call.args == ("mk_chats",) for call in self.get_db.return_value.table.call_args_list))
