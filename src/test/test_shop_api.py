from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from supabase import AuthApiError

from src.app import shop_app
from src.app.main import app

# 1. 실제 DB·인증 서버 없이 회원가입·주문(모의 결제)을 시험합니다.
ADMIN = {"Authorization": "Bearer demo-admin"}
MEMBER = {"Authorization": "Bearer demo-member"}
KITS = [{"kit_id": 1, "name": "차돌 된장찌개", "price": 15900}, {"kit_id": 2, "name": "김치 볶음밥", "price": 9900}]


class ShopTests(TestCase):
    def setUp(self):
        shop_app.signups.clear()
        self.client = self.enterContext(TestClient(app))
        self.auth = self.enterContext(patch("src.app.auth.auth_client")).return_value
        self.auth.get_user.side_effect = lambda token: SimpleNamespace(user=SimpleNamespace(id=token))
        self.enterContext(patch.dict("os.environ", {"AICHAT_ADMIN_USER_IDS": "demo-admin", "KAKAO_JS_KEY": "js-key"}))
        self.db = self.enterContext(patch("src.db.shop.get_client")).return_value
        self.table = self.db.table.return_value

    def test_signup_creates_confirmed_user_and_returns_token(self):
        # 2. 가입하면 인증 메일 없이 확인된 계정이 생기고 바로 로그인 토큰이 옵니다.
        self.auth.sign_in_with_password.return_value = SimpleNamespace(
            session=SimpleNamespace(access_token="tok"), user=SimpleNamespace(id="new-user"))
        response = self.client.post("/auth/signup", json={"email": "a@b.co", "password": "secret1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"access_token": "tok", "is_admin": False})
        args = self.db.auth.admin.create_user.call_args.args[0]
        self.assertTrue(args["email_confirm"])

    def test_signup_duplicate_email_is_409_and_bad_input_is_422(self):
        # 3. 이미 있는 이메일은 409, 형식이 틀리면 422 입니다.
        self.db.auth.admin.create_user.side_effect = AuthApiError("exists", 422, "email_exists")
        self.assertEqual(self.client.post("/auth/signup", json={"email": "a@b.co", "password": "secret1"}).status_code, 409)
        self.assertEqual(self.client.post("/auth/signup", json={"email": "nope", "password": "secret1"}).status_code, 422)
        self.assertEqual(self.client.post("/auth/signup", json={"email": "a@b.co", "password": "123"}).status_code, 422)

    def test_order_requires_login(self):
        # 4. 로그인하지 않으면 주문·내 주문 모두 401 이고 DB에 닿지 않습니다.
        body = {"items": [{"kit_id": 1, "qty": 1}], "receiver": "손님"}
        self.assertEqual(self.client.post("/mealkit/orders", json=body).status_code, 401)
        self.assertEqual(self.client.get("/mealkit/orders/me").status_code, 401)
        self.db.table.assert_not_called()

    def test_order_total_is_recalculated_from_db_prices(self):
        # 5. 화면 값이 아니라 DB 가격으로 합계를 계산하고, 3만 원 미만이면 배송비 3,000원
        self.table.select.return_value.in_.return_value.execute.return_value.data = KITS
        self.table.insert.return_value.execute.return_value.data = [{"order_id": 7}]
        body = {"items": [{"kit_id": 1, "qty": 1}, {"kit_id": 2, "qty": 1}], "receiver": "손님", "request": "문 앞"}
        response = self.client.post("/mealkit/orders", json=body, headers=MEMBER)
        self.assertEqual(response.status_code, 201)
        order = self.table.insert.call_args_list[0].args[0]
        self.assertEqual((order["subtotal"], order["ship_fee"], order["total"]), (25800, 3000, 28800))
        self.assertEqual(order["user_id"], "demo-member")
        items = self.table.insert.call_args_list[1].args[0]
        self.assertEqual(items[0]["price"], 15900)

    def test_free_shipping_over_30000(self):
        # 6. 3만 원 이상이면 배송비 0원
        self.table.select.return_value.in_.return_value.execute.return_value.data = KITS
        self.table.insert.return_value.execute.return_value.data = [{"order_id": 8}]
        body = {"items": [{"kit_id": 1, "qty": 2}], "receiver": "손님"}
        self.client.post("/mealkit/orders", json=body, headers=MEMBER)
        order = self.table.insert.call_args_list[0].args[0]
        self.assertEqual((order["subtotal"], order["ship_fee"]), (31800, 0))

    def test_unknown_kit_duplicate_rows_and_qty_limits(self):
        # 7. 없는 상품 400, 같은 상품 두 줄·수량 범위 밖 422
        self.table.select.return_value.in_.return_value.execute.return_value.data = KITS[:1]
        bad = {"items": [{"kit_id": 99, "qty": 1}], "receiver": "손님"}
        self.assertEqual(self.client.post("/mealkit/orders", json=bad, headers=MEMBER).status_code, 400)
        dup = {"items": [{"kit_id": 1, "qty": 1}, {"kit_id": 1, "qty": 2}], "receiver": "손님"}
        self.assertEqual(self.client.post("/mealkit/orders", json=dup, headers=MEMBER).status_code, 422)
        many = {"items": [{"kit_id": 1, "qty": 11}], "receiver": "손님"}
        self.assertEqual(self.client.post("/mealkit/orders", json=many, headers=MEMBER).status_code, 422)

    def test_my_orders_filters_by_user_and_admin_list_is_admin_only(self):
        # 8. 내 주문은 본인 것만, 전체 주문은 관리자만
        self.client.get("/mealkit/orders/me", headers=MEMBER)
        self.table.select.return_value.eq.assert_called_with("user_id", "demo-member")
        self.assertEqual(self.client.get("/mealkit/admin/orders", headers=MEMBER).status_code, 403)
        self.assertEqual(self.client.get("/mealkit/admin/orders", headers=ADMIN).status_code, 200)

    def test_config_exposes_public_map_key_and_shipping_rule(self):
        # 9. 지도용 공개 키와 배송비 규칙을 화면에 알려 줍니다.
        self.assertEqual(self.client.get("/mealkit/config").json(),
                         {"kakao_js_key": "js-key", "free_ship_min": 30000, "ship_fee": 3000})
