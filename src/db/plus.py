from collections import Counter

from src.api.db_api import get_client
from src.db.operations import database_operation, record_or_404

# 1. 확장 기능(홍보 문구 이력·피드백·FAQ·대시보드)의 DB 읽기·쓰기입니다.
PROMO_LIST_LIMIT = 50
FEW_SHOT_LIMIT = 2
FAQ_TOP = 2
STATS_ROWS = 5000


@database_operation
def save_promos(rows: list[dict]):
    # 2. 생성한 문구와 검수 결과를 한꺼번에 저장하기 위한 코드
    return get_client().table("mk_promos").insert(rows).execute().data


@database_operation
def list_promos(kit_id: int | None):
    # 3. 최근 문구 이력을 가져오기 위한 코드 (상품을 고르면 그 상품만)
    query = get_client().table("mk_promos").select("*, kit:mk_kits(name)")
    if kit_id is not None:
        query = query.eq("kit_id", kit_id)
    return query.order("created_at", desc=True).order("id", desc=True).limit(PROMO_LIST_LIMIT).execute().data


@database_operation
def set_favorite(promo_id: int, favorite: bool):
    # 4. 문구를 즐겨찾기(⭐)하거나 해제하기 위한 코드
    rows = get_client().table("mk_promos").update({"favorite": favorite}).eq("id", promo_id).execute().data
    return record_or_404(rows)


@database_operation
def favorite_examples(channels: list[str]) -> dict[str, str]:
    # 5. 채널마다 가장 최근 즐겨찾기 문구 1개를 예시로 가져오기 위한 코드
    rows = (
        get_client().table("mk_promos").select("channel,body").eq("favorite", True).eq("passed", True)
        .in_("channel", channels).order("created_at", desc=True).limit(20).execute().data
    )
    examples = {}
    for row in rows:
        examples.setdefault(row["channel"], row["body"])
    return examples


@database_operation
def set_helpful(chat_id: str, user_id: str, helpful: bool):
    # 6. 자기 조리 답변에만 👍/👎를 남기기 위한 코드
    rows = (
        get_client().table("mk_chats").update({"helpful": helpful})
        .eq("id", chat_id).eq("user_id", user_id).eq("type", "조리").execute().data
    )
    return record_or_404(rows)


@database_operation
def helpful_examples(kit_id: int):
    # 7. 같은 상품에서 👍 받은 조리 답변을 Few-shot 예시로 가져오기 위한 코드
    return (
        get_client().table("mk_chats").select("question,answer").eq("kit_id", kit_id)
        .eq("type", "조리").eq("helpful", True).order("created_at", desc=True)
        .limit(FEW_SHOT_LIMIT).execute().data
    )


@database_operation
def list_faqs():
    # 8. 가게 FAQ 전체를 가져오기 위한 코드 (공통 먼저, 그다음 상품별)
    return (
        get_client().table("mk_faqs").select("id,kit_id,question,answer,keywords")
        .order("kit_id", desc=False, nullsfirst=True).order("id").execute().data
    )


def search_faqs(faqs: list[dict], kit_id: int, question: str) -> list[dict]:
    # 9. 질문과 키워드가 겹치는 FAQ를 점수순으로 고르기 위한 코드 (RAG 맛보기: 키워드 검색)
    scored = []
    for faq in faqs:
        if faq["kit_id"] not in (None, kit_id):
            continue
        words = [word.strip() for word in faq["keywords"].split(",") if word.strip()]
        score = sum(word in question for word in words)
        if score:
            scored.append((score + (1 if faq["kit_id"] == kit_id else 0), faq["id"], faq))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [{"question": faq["question"], "answer": faq["answer"]} for _, _, faq in scored[:FAQ_TOP]]


@database_operation
def create_faq(record: dict):
    # 10. 관리자가 FAQ를 추가하기 위한 코드
    return get_client().table("mk_faqs").insert(record).execute().data[0]


@database_operation
def delete_faq(faq_id: int):
    # 11. 관리자가 FAQ를 지우기 위한 코드
    rows = get_client().table("mk_faqs").delete().eq("id", faq_id).execute().data
    return record_or_404(rows)


@database_operation
def stats():
    # 12. 대시보드 숫자(주문·매출·인기 상품·AI 기록·피드백·문구)를 계산하기 위한 코드
    client = get_client()
    orders = client.table("mk_orders").select("total").limit(STATS_ROWS).execute().data
    items = client.table("mk_order_items").select("name,qty").limit(STATS_ROWS).execute().data
    chats = client.table("mk_chats").select("type,helpful").limit(STATS_ROWS).execute().data
    promos = client.table("mk_promos").select("passed").limit(STATS_ROWS).execute().data

    sold = Counter()
    for item in items:
        sold[item["name"]] += item["qty"]
    revenue = sum(order["total"] for order in orders)
    return {
        "orders": len(orders),
        "revenue": revenue,
        "avg_order": round(revenue / len(orders)) if orders else 0,
        "top_kits": [{"name": name, "qty": qty} for name, qty in sold.most_common(5)],
        "chats": {"추천": sum(c["type"] == "추천" for c in chats), "조리": sum(c["type"] == "조리" for c in chats)},
        "feedback": {"up": sum(c["helpful"] is True for c in chats), "down": sum(c["helpful"] is False for c in chats)},
        "promos": {"total": len(promos), "passed": sum(p["passed"] for p in promos)},
    }
