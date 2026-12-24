from src.api.db_api import get_client
from src.db.operations import database_operation, record_or_404

# 1. 고객 홍보 리워드 시험판의 DB 읽기·쓰기 (후기 공유·포인트 장부)
SHARE_LIST_LIMIT = 50
POINT_HISTORY_LIMIT = 20
ACTIVE = ["제출", "승인"]


@database_operation
def order_has_kit(user_id: str, order_id: int, kit_id: int) -> bool:
    # 2. 본인 주문에 그 상품이 실제로 들어 있는지 확인하기 위한 코드 (구매한 사람만 후기 공유)
    rows = (
        get_client().table("mk_orders").select("order_id, items:mk_order_items(kit_id)")
        .eq("order_id", order_id).eq("user_id", user_id).execute().data
    )
    return bool(rows) and any(item["kit_id"] == kit_id for item in rows[0].get("items") or [])


@database_operation
def active_share_exists(order_id: int, kit_id: int) -> bool:
    # 3. 같은 주문·상품으로 이미 제출했거나 승인받은 공유가 있는지 확인하기 위한 코드 (반복 적립 방지)
    rows = (
        get_client().table("mk_shares").select("id").eq("order_id", order_id).eq("kit_id", kit_id)
        .in_("status", ACTIVE).limit(1).execute().data
    )
    return bool(rows)


@database_operation
def save_share(record: dict):
    return get_client().table("mk_shares").insert(record).execute().data[0]


@database_operation
def get_share(share_id: int):
    rows = get_client().table("mk_shares").select("*").eq("id", share_id).execute().data
    return record_or_404(rows)


@database_operation
def update_share(share_id: int, fields: dict, *, user_id: str | None = None, status_in: list[str] | None = None):
    # 4. 조건(본인·현재 상태)이 맞을 때만 고치기 위한 코드. 맞는 줄이 없으면 빈 목록
    query = get_client().table("mk_shares").update(fields).eq("id", share_id)
    if user_id is not None:
        query = query.eq("user_id", user_id)
    if status_in is not None:
        query = query.in_("status", status_in)
    return query.execute().data


@database_operation
def list_shares(user_id: str | None = None, status: str | None = None):
    # 5. 내 공유 목록 또는 (관리자) 상태별 목록을 최신순으로 읽기 위한 코드
    query = get_client().table("mk_shares").select("*, kit:mk_kits(name)")
    if user_id is not None:
        query = query.eq("user_id", user_id)
    if status is not None:
        query = query.eq("status", status)
    return query.order("created_at", desc=True).limit(SHARE_LIST_LIMIT).execute().data


@database_operation
def point_balance(user_id: str) -> int:
    # 6. 포인트 잔액 = 장부의 적립(+)·사용(-) 합계
    rows = get_client().table("mk_points").select("amount").eq("user_id", user_id).limit(5000).execute().data
    return sum(row["amount"] for row in rows)


@database_operation
def point_history(user_id: str):
    return (
        get_client().table("mk_points").select("amount,reason,created_at").eq("user_id", user_id)
        .order("created_at", desc=True).limit(POINT_HISTORY_LIMIT).execute().data
    )


@database_operation
def add_points(user_id: str, amount: int, reason: str, share_id: int | None = None, order_id: int | None = None):
    # 7. 포인트 장부에 한 줄 쓰기 위한 코드 (적립은 +, 사용은 -)
    record = {"user_id": user_id, "amount": amount, "reason": reason, "share_id": share_id, "order_id": order_id}
    return get_client().table("mk_points").insert(record).execute().data[0]
