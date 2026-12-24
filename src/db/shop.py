from src.api.db_api import get_client
from src.db.errors import DatabaseUnavailable  # noqa: F401 (shop_app에서 사용)
from src.db.operations import database_operation

# 1. 배송비 규칙: 3만 원 이상 무료, 그 아래는 3,000원 (화면과 같은 값)
FREE_SHIP_MIN = 30_000
SHIP_FEE = 3_000
ORDER_LIST_LIMIT = 50


def shipping_fee(subtotal: int) -> int:
    # 2. 상품 합계로 배송비를 계산하기 위한 코드
    return 0 if subtotal >= FREE_SHIP_MIN else SHIP_FEE


@database_operation
def kits_for_order(kit_ids: list[int]):
    # 3. 주문할 상품의 현재 이름·가격을 DB에서 읽기 위한 코드
    rows = get_client().table("mk_kits").select("kit_id,name,price").in_("kit_id", kit_ids).execute().data
    return {row["kit_id"]: row for row in rows}


@database_operation
def save_order(order: dict, items: list[dict]):
    # 4. 주문 1건과 주문 상품을 저장하기 위한 코드. 상품 저장이 실패하면 주문도 지웁니다.
    client = get_client()
    saved = client.table("mk_orders").insert(order).execute().data[0]
    try:
        rows = [{**item, "order_id": saved["order_id"]} for item in items]
        saved_items = client.table("mk_order_items").insert(rows).execute().data
    except Exception:
        client.table("mk_orders").delete().eq("order_id", saved["order_id"]).execute()
        raise
    return {**saved, "items": saved_items}


@database_operation
def list_orders(user_id: str | None = None):
    # 5. 주문 목록(주문 상품 포함)을 최신순으로 읽기 위한 코드. user_id가 없으면 전체(관리자용)
    query = get_client().table("mk_orders").select("*, items:mk_order_items(kit_id,name,price,qty)")
    if user_id is not None:
        query = query.eq("user_id", user_id)
    return query.order("created_at", desc=True).limit(ORDER_LIST_LIMIT).execute().data


@database_operation
def create_confirmed_user(email: str, password: str):
    # 6. 인증 메일 없이 바로 쓸 수 있는 계정을 만들기 위한 코드 (서버 전용 키 사용)
    return get_client().auth.admin.create_user({"email": email, "password": password, "email_confirm": True})


@database_operation
def delete_order(order_id: int):
    # 7. (12-24) 포인트 기록이 실패했을 때 방금 만든 주문을 되돌리기 위한 코드
    get_client().table("mk_orders").delete().eq("order_id", order_id).execute()
