from postgrest.exceptions import APIError

from src.api.db_api import get_client
from src.db.errors import DatabaseUnavailable
from src.db.operations import database_operation, record_or_404

# 1. 로그인 없이 공개할 상품 목록 필드와 상품명 고유 인덱스를 지정합니다.
PUBLIC_FIELDS = "kit_id,name,price,servings,cook_min,spicy,tags,allergens"
NAME_INDEX = "mk_kits_name_uidx"
CANDIDATE_PAGE_SIZE = 100
MAX_PROMPT_KITS = 40
COOK_HISTORY_LIMIT = 3


class DuplicateMealkitName(Exception):
    """이미 사용 중인 밀키트 상품명입니다."""


@database_operation
def list_kits(offset: int, limit: int):
    # 2. 상품 ID 역순으로 공개 목록 한 페이지를 가져옵니다.
    return (
        get_client().table("mk_kits").select(PUBLIC_FIELDS)
        .order("kit_id", desc=True).range(offset, offset + limit - 1).execute().data
    )


@database_operation
def get_kit(kit_id: int):
    # 3. 관리자 상세 화면에 필요한 상품 전체 정보를 가져옵니다.
    rows = get_client().table("mk_kits").select("*").eq("kit_id", kit_id).execute().data
    return record_or_404(rows)


@database_operation
def _save_kit(record: dict, kit_id: int | None):
    # 4. 신규 상품 ID는 DB에서 생성하고, 수정할 때만 기존 ID를 조건에 사용합니다.
    table = get_client().table("mk_kits")
    if kit_id is None:
        return table.insert(record).execute().data[0]
    rows = table.update(record).eq("kit_id", kit_id).execute().data
    return record_or_404(rows)


def save_kit(record: dict, kit_id: int | None = None):
    # 5. 공통 DB 예외에서 상품명 고유 인덱스 위반만 따로 구분합니다.
    try:
        return _save_kit(record, kit_id)
    except DatabaseUnavailable as error:
        cause = error.__cause__
        if isinstance(cause, APIError) and cause.code == "23505":
            if f'"{NAME_INDEX}"' in (cause.message or ""):
                raise DuplicateMealkitName from error
        raise


@database_operation
def delete_kit(kit_id: int):
    # 6. 대상 상품만 삭제하고 없는 ID는 공통 404 처리에 전달합니다.
    rows = get_client().table("mk_kits").delete().eq("kit_id", kit_id).execute().data
    return record_or_404(rows)


@database_operation
def recommendation_candidates(people: int, max_min: int, spicy_ok: bool, dislikes: list[str]):
    # 7. 인분·시간·매운맛은 DB에서 걸러 내고 제외 재료는 모델 호출 전에 확인합니다.
    table = get_client().table("mk_kits")
    excluded = [term.casefold() for term in dislikes]
    candidates = []
    offset = 0
    while len(candidates) < MAX_PROMPT_KITS:
        page = (
            table.select(f"{PUBLIC_FIELDS},ingredients").gte("servings", people)
            .lte("cook_min", max_min).lte("spicy", 3 if spicy_ok else 0)
            .order("servings").order("cook_min").order("kit_id")
            .range(offset, offset + CANDIDATE_PAGE_SIZE - 1).execute().data
        )
        for kit in page:
            product_text = " ".join(
                kit[field] for field in ("name", "tags", "ingredients", "allergens")
            ).casefold()
            if not any(term in product_text for term in excluded):
                candidates.append(kit)
        if len(page) < CANDIDATE_PAGE_SIZE:
            break
        offset += CANDIDATE_PAGE_SIZE
    return candidates[:MAX_PROMPT_KITS]


@database_operation
def save_chat(user_id: str, kind: str, question: str, answer: str, model: str, kit_id: int | None = None):
    # 8. DB가 기록 ID를 생성하도록 하고 추천 기록에는 상품 ID를 정하지 않습니다.
    record = {
        "user_id": user_id, "type": kind, "question": question,
        "answer": answer, "model": model, "kit_id": kit_id,
    }
    rows = get_client().table("mk_chats").insert(record).execute().data
    chat_id = rows[0].get("id") if rows and isinstance(rows[0], dict) else None
    return chat_id if isinstance(chat_id, str) else None  # 12-24: 조리 답변 👍/👎에 쓸 기록 번호


@database_operation
def recent_cooking_chats(user_id: str, kit_id: int):
    # 9. 인증된 사용자와 동일 상품의 조리 기록만 최신 3개까지 가져옵니다.
    return (
        get_client().table("mk_chats").select("question,answer").eq("user_id", user_id)
        .eq("kit_id", kit_id).eq("type", "조리").order("created_at", desc=True)
        .order("id", desc=True).limit(COOK_HISTORY_LIMIT).execute().data
    )


@database_operation
def list_chats(user_id: str, offset: int, limit: int):
    # 10. 지정한 사용자 기록만 최신순으로 한 페이지 조회합니다.
    return (
        get_client().table("mk_chats").select("*").eq("user_id", user_id)
        .order("created_at", desc=True).order("id", desc=True)
        .range(offset, offset + limit - 1).execute().data
    )


@database_operation
def delete_chats(user_id: str):
    # 11. 해당 사용자 기록만 삭제하고 DB가 계산한 전체 삭제 건수를 반환합니다.
    result = get_client().table("mk_chats").delete(count="exact", returning="minimal").eq("user_id", user_id).execute()
    return result.count
