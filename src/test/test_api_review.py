from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import UUID

from fastapi.testclient import TestClient
from supabase import AuthApiError

from src.app.aichat_app import recent_users
from src.app.main import app
from src.db.aichat import create_chat


class ApiReviewTests(TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(app))
        self.auth = self.enterContext(patch("src.app.auth.auth_client")).return_value
        self.auth.get_user.side_effect = lambda token: SimpleNamespace(user=SimpleNamespace(id=token))
        self.enterContext(patch.dict("os.environ", {"AICHAT_ADMIN_USER_IDS": "admin-id"}))
        recent_users.clear()
        self.addCleanup(recent_users.clear)

    def test_login_returns_admin_status_and_disables_caching(self):
        self.auth.sign_in_with_password.return_value = SimpleNamespace(
            session=SimpleNamespace(access_token="admin-token"),
            user=SimpleNamespace(id="admin-id"),
        )
        response = self.client.post("/auth/login", json={"email": "test@example.com", "password": "test"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json(), {"access_token": "admin-token", "is_admin": True})

    def test_chat_insert_supplies_an_id_for_existing_text_columns(self):
        with patch("src.db.aichat.get_client") as get_client:
            table = get_client.return_value.table.return_value
            table.insert.return_value.execute.return_value.data = [{"answer": "reply"}]
            self.assertEqual(create_chat("user-a", "question", "reply", "fake"), {"answer": "reply"})
            record = table.insert.call_args.args[0]
            self.assertEqual(UUID(record["id"]).version, 4)
            self.assertEqual(record["user_id"], "user-a")

    def test_chat_uses_validated_user_and_limits_repeated_requests(self):
        with (
            patch("src.db.aichat.list_chat", return_value=[]) as history,
            patch("src.db.aichat.create_chat") as save,
            patch("src.app.aichat_app.ask_llm", return_value={"answer": "reply", "model": "fake"}) as model,
        ):
            headers = {"Authorization": "Bearer user-a"}
            body = {"user_id": "user-b", "question": "A question"}
            self.assertEqual(self.client.post("/aichat/", json=body).status_code, 401)
            self.assertEqual(self.client.post("/aichat/", json=body, headers=headers).json(), "reply")
            history.assert_called_once_with("user-a", 15)
            save.assert_called_once_with("user-a", "A question", "reply", "fake")
            self.assertEqual(self.client.post("/aichat/", json=body, headers=headers).status_code, 429)
            model.assert_called_once()

    def test_invalid_token_and_oversized_question(self):
        self.auth.get_user.side_effect = AuthApiError("invalid token", 401, None)
        headers = {"Authorization": "Bearer invalid"}
        self.assertEqual(self.client.post("/aichat/", headers=headers, json={"question": "hi"}).status_code, 401)
        self.auth.get_user.side_effect = None
        self.auth.get_user.return_value = SimpleNamespace(user=SimpleNamespace(id="member"))
        self.assertEqual(
            self.client.post("/aichat/", headers=headers, json={"question": "q" * 4001}).status_code, 422,
        )

    def test_only_admin_can_mutate_records(self):
        cases = [
            ("POST", "/board/create", "create_board", {"title": "t", "content": "c"}),
            ("PUT", "/board/modify/1", "update_board", {"title": "t", "content": "c"}),
            ("DELETE", "/board/delete/1", "delete_board", None),
            ("POST", "/item/create", "create_item", {"name": "n", "price": 0, "rate": 0}),
            ("PUT", "/item/modify/1", "update_item", {"name": "n", "price": 0, "rate": 0}),
            ("DELETE", "/item/delete/1", "delete_item", None),
        ]
        for method, url, function, body in cases:
            table = url.split("/")[1]
            with self.subTest(url=url), patch(f"src.db.{table}.{function}", return_value={"id": "1"}) as write:
                self.assertEqual(self.client.request(method, url, json=body).status_code, 401)
                self.assertEqual(
                    self.client.request(method, url, json=body, headers={"Authorization": "Bearer member"}).status_code,
                    403,
                )
                write.assert_not_called()
                response = self.client.request(method, url, json=body, headers={"Authorization": "Bearer admin-id"})
                self.assertEqual(response.status_code, 200)
                write.assert_called_once()

    def test_public_list_pages_and_database_failures(self):
        with patch("src.db.board.list_boards", return_value=[{"id": "20"}]) as listing:
            self.assertEqual(self.client.get("/board/getall?offset=20&limit=10").json(), [{"id": "20"}])
            listing.assert_called_once_with(20, 10)
            self.assertEqual(self.client.get("/board/getall?limit=101").status_code, 422)
        db = Mock()
        db.table.return_value.select.return_value.eq.return_value.execute.return_value.data = []
        with patch("src.db.board.get_client", return_value=db):
            self.assertEqual(self.client.get("/board/get/missing").status_code, 404)
        with patch("src.db.board.get_client", side_effect=RuntimeError("sensitive DB detail")):
            response = self.client.get("/board/get/missing")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("sensitive DB detail", response.text)

    def test_pages_and_assets_are_available(self):
        first = self.client.get("/", follow_redirects=False)
        self.assertEqual(first.headers["location"], "/ui/mealkit")
        paths = ("/", "/ui/mealkit", "/ui/home", "/ui/chat", "/ui/board", "/ui/items", "/assets/site.css", "/assets/site.js", "/health")
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
