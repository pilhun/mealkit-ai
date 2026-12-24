import json
import logging
import re
from collections import deque
from threading import Lock
from time import monotonic
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials

from src.api.llm_api import ask_llm
from src.api.mealkit_prompt import (
    ALLERGEN_NOTICE,
    cooking_prompt,
    promotion_prompt,
    recommendation_prompt,
    with_allergen_notice,
)
from src.app.auth import bearer, current_user, require_admin
from src.db import mealkit, plus
from src.db.errors import DatabaseUnavailable
from src.model.MealkitModel import (
    MealkitCooking,
    MealkitCookingAnswer,
    MealkitProduct,
    MealkitPromotion,
    MealkitPromotionCopies,
    MealkitRecommendation,
    MealkitRecommendations,
)

# 1. 밀키트 전용 경로와 상품 ID 검증 범위를 지정합니다.
router = APIRouter(prefix="/mealkit")
KitId = Annotated[int, Path(ge=1, le=9_223_372_036_854_775_807)]
UserId = Annotated[str, Path(min_length=1, max_length=128)]
logger = logging.getLogger(__name__)

# 1-1. 로그인 없는 손님을 구분하는 쿠키와, 공개 화면의 AI 비용을 막는 전체 호출 한도입니다.
GUEST_COOKIE = "mk_guest"
GUEST_COOKIE_SECONDS = 60 * 60 * 24 * 30
AI_CALLS_PER_MINUTE = 20
AI_CALLS_PER_DAY = 300
ai_calls: deque[float] = deque()
ai_calls_lock = Lock()


def mealkit_visitor_id(
    request: Request,
    response: Response,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    # 2. 로그인했으면 계정 ID, 아니면 브라우저마다 다른 손님 번호를 사용합니다.
    if credentials is not None:
        try:
            return current_user(credentials)
        except HTTPException:
            pass  # 로그인이 만료됐어도 손님 기능은 계속 쓸 수 있습니다.
    guest = request.cookies.get(GUEST_COOKIE, "")
    if not re.fullmatch(r"[0-9a-f]{32}", guest):
        guest = uuid4().hex
        is_https = "https" in (request.url.scheme, request.headers.get("x-forwarded-proto"))
        response.set_cookie(
            GUEST_COOKIE, guest, max_age=GUEST_COOKIE_SECONDS, httponly=True, samesite="lax", secure=is_https,
        )
    return f"guest-{guest}"


def require_mealkit_admin(user_id: str = Depends(current_user)) -> None:
    # 3. 기존 관리자 권한으로 밀키트 관리 요청을 확인합니다.
    require_admin(user_id)


def save_product(product: MealkitProduct, kit_id: int | None = None):
    # 4. 등록과 수정의 상품명 중복을 동일한 HTTP 응답으로 변환합니다.
    try:
        return mealkit.save_kit(product.model_dump(), kit_id)
    except mealkit.DuplicateMealkitName:
        raise HTTPException(409, "이미 등록된 밀키트 상품명입니다.") from None


# 5. 상품 목록은 누구에게나 제공하고 상세·등록·수정·삭제는 관리자에게 허용합니다.
@router.get("/kits", summary="밀키트 상품 목록 조회", tags=["밀키트 상품"])
def list_kits(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    return mealkit.list_kits(offset, limit)


@router.get("/kits/{kit_id}", summary="밀키트 상품 상세 조회", tags=["밀키트 상품"], dependencies=[Depends(require_mealkit_admin)])
def get_kit(kit_id: KitId):
    return mealkit.get_kit(kit_id)


@router.post("/kits", summary="밀키트 상품 등록", tags=["밀키트 상품"], dependencies=[Depends(require_mealkit_admin)])
def create_kit(product: MealkitProduct):
    return save_product(product)


@router.put("/kits/{kit_id}", summary="밀키트 상품 수정", tags=["밀키트 상품"], dependencies=[Depends(require_mealkit_admin)])
def update_kit(kit_id: KitId, product: MealkitProduct):
    return save_product(product, kit_id)


@router.delete("/kits/{kit_id}", summary="밀키트 상품 삭제", tags=["밀키트 상품"], dependencies=[Depends(require_mealkit_admin)])
def delete_kit(kit_id: KitId):
    return mealkit.delete_kit(kit_id)


def check_chat_owner(requested_id: str | None, user_id: str):
    # 6. 기존 요청의 사용자 ID는 확인만 하고, 실제 기록의 사용자 ID는 로그인이나 손님 쿠키에서 가져옵니다.
    if requested_id is not None and requested_id != user_id:
        raise HTTPException(403, "현재 사용자와 요청의 사용자 ID가 다릅니다.")


def reserve_ai_call() -> None:
    # 6-1. 모든 방문자의 AI 호출을 합쳐 1분·하루 한도를 넘으면 모델을 부르지 않습니다.
    with ai_calls_lock:
        now = monotonic()
        while ai_calls and now - ai_calls[0] >= 86_400:
            ai_calls.popleft()
        if len(ai_calls) >= AI_CALLS_PER_DAY:
            raise HTTPException(429, "오늘 준비한 AI 사용량을 모두 썼습니다. 내일 다시 이용해 주세요.")
        if sum(now - called < 60 for called in ai_calls) >= AI_CALLS_PER_MINUTE:
            raise HTTPException(429, "지금 이용자가 많습니다. 1분 뒤 다시 시도해 주세요.")
        ai_calls.append(now)


def call_model(prompt: str, provider: str):
    # 7. 모델 호출 실패를 DB 실패와 구별하고 내부 오류는 응답에 노출하지 않습니다.
    reserve_ai_call()
    try:
        return ask_llm(prompt, provider)
    except Exception as error:
        logger.warning("밀키트 모델 호출 실패 (%s)", type(error).__name__)
        raise HTTPException(502, "밀키트 AI가 응답하지 못했습니다.") from None


def load_model_json(answer: str, label: str):
    # 8-1. AI가 JSON을 코드 블록(```json … ```)으로 감싸도 안쪽 내용만 꺼내 읽습니다.
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", answer.strip(), flags=re.IGNORECASE)
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        raise HTTPException(502, f"밀키트 AI {label} 응답의 JSON 형식이 올바르지 않습니다.") from None


def parse_recommendations(answer: str, candidate_ids: set[int]):
    # 8-2. JSON 구조를 검사한 뒤 목록 밖 ID, 중복 ID, 빈 추천 이유를 제거합니다.
    data = load_model_json(answer, "추천")
    if not isinstance(data, dict) or not isinstance(data.get("picks"), list) or not isinstance(data.get("tip"), str):
        raise HTTPException(502, "밀키트 AI 추천 응답의 JSON 형식이 올바르지 않습니다.")

    picks = []
    seen = set()
    for pick in data["picks"]:
        if not isinstance(pick, dict):
            continue
        kit_id = pick.get("kit_id")
        reason = pick.get("reason")
        if type(kit_id) is not int or kit_id not in candidate_ids or kit_id in seen:
            continue
        if not isinstance(reason, str) or not reason.strip():
            continue
        picks.append({"kit_id": kit_id, "reason": reason.strip()})
        seen.add(kit_id)
        if len(picks) == 2:
            break
    return picks, data["tip"].strip()


@router.post("/recommend", summary="조건에 맞는 밀키트 추천", tags=["밀키트 AI"], response_model=MealkitRecommendations)
def recommend(body: MealkitRecommendation, user_id: str = Depends(mealkit_visitor_id)):
    # 9. 조건에 맞는 DB 상품만 모델에 전달하고 최종 검증된 응답을 기록합니다.
    check_chat_owner(body.user_id, user_id)
    candidates = mealkit.recommendation_candidates(body.people, body.max_min, body.spicy_ok, body.dislikes)
    if candidates:
        conditions = body.model_dump(exclude={"user_id", "provider"})
        result = call_model(recommendation_prompt(conditions, candidates), body.provider)
        picks, tip = parse_recommendations(result["answer"], {kit["kit_id"] for kit in candidates})
        if len(picks) < 2:
            tip = f"조건에 맞고 확인된 추천이 {len(picks)}개입니다."
        model = result["model"]
    else:
        picks, tip, model = [], "상품 목록에서 조건에 맞는 밀키트를 찾지 못했습니다.", "filter"

    response = {"picks": picks, "tip": with_allergen_notice(tip)}
    mealkit.save_chat(user_id, "추천", body.question, json.dumps(response, ensure_ascii=False), model)
    return response


@router.post("/cook", summary="선택한 밀키트의 조리 질문에 답변", tags=["밀키트 AI"], response_model=MealkitCookingAnswer)
def cook(body: MealkitCooking, user_id: str = Depends(mealkit_visitor_id)):
    # 10. 선택된 상품의 조리 단계와 해당 사용자의 조리 기록 3개를 시간순으로 전달합니다.
    check_chat_owner(body.user_id, user_id)
    record = mealkit.get_kit(body.kit_id)
    kit = {field: record[field] for field in ("kit_id", "name", "ingredients", "allergens", "steps")}
    history = mealkit.recent_cooking_chats(user_id, body.kit_id)
    examples, faqs = cooking_references(body.kit_id, body.question)
    prompt = cooking_prompt(kit, list(reversed(history)), body.question, examples, faqs)
    result = call_model(prompt, body.provider)
    sentences = re.split(r"(?<=[.!?。！？])\s+|\n+", result["answer"].replace(ALLERGEN_NOTICE, "").strip())
    answer = with_allergen_notice(" ".join(sentences[:3]))
    chat_id = mealkit.save_chat(user_id, "조리", body.question, answer, result["model"], body.kit_id)
    return {"answer": answer, "model": result["model"], "chat_id": chat_id,
            "sources": [faq["question"] for faq in faqs]}


def cooking_references(kit_id: int, question: str):
    # 10-1. (12-24) 👍 답변 예시와 질문에 맞는 FAQ를 가져옵니다. 실패해도 조리 답변은 계속합니다.
    try:
        examples = plus.helpful_examples(kit_id)
        faqs = plus.search_faqs(plus.list_faqs(), kit_id, question)
    except DatabaseUnavailable:
        return [], []
    return examples, faqs


def parse_promotion(answer: str, kit: dict):
    # 11. 두 문구가 모두 있고 실제 상품 이름과 가격이 들어 있는지 검사합니다.
    data = load_model_json(answer, "홍보 문구")
    copies = {}
    for channel in ("instagram", "daangn"):
        text = data.get(channel) if isinstance(data, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise HTTPException(502, "밀키트 AI 홍보 문구 응답의 JSON 형식이 올바르지 않습니다.")
        numbers = re.findall(r"\d+", text.replace(",", ""))
        if kit["name"] not in text or str(kit["price"]) not in numbers:
            raise HTTPException(502, "AI 홍보 문구의 상품 이름이나 가격이 등록 정보와 다릅니다. 다시 만들어 주세요.")
        copies[channel] = with_allergen_notice(text)
    return copies


@router.post("/promo", summary="밀키트 홍보 문구 만들기", tags=["밀키트 AI"], response_model=MealkitPromotionCopies, dependencies=[Depends(require_mealkit_admin)])
def promote(body: MealkitPromotion):
    # 12. 관리자가 고른 상품의 등록 정보만 모델에 전달하고 검사를 통과한 문구를 반환합니다.
    record = mealkit.get_kit(body.kit_id)
    fields = ("name", "price", "servings", "cook_min", "spicy", "tags", "ingredients")
    result = call_model(promotion_prompt({field: record[field] for field in fields}), body.provider)
    return {**parse_promotion(result["answer"], record), "model": result["model"]}


# 13. 관리자만 URL에 지정한 사용자의 밀키트 대화 기록에 접근할 수 있습니다.
@router.get("/chats/{user_id}", summary="사용자별 밀키트 대화 기록 조회", tags=["밀키트 대화 기록"], dependencies=[Depends(require_mealkit_admin)])
def list_chats(user_id: UserId, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    return mealkit.list_chats(user_id, offset, limit)


@router.delete("/chats/{user_id}", summary="사용자별 밀키트 대화 기록 삭제", tags=["밀키트 대화 기록"], dependencies=[Depends(require_mealkit_admin)])
def delete_chats(user_id: UserId):
    return {"deleted": mealkit.delete_chats(user_id)}
