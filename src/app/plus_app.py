import base64
import binascii
import logging
import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from src.api.mealkit_prompt import with_allergen_notice
from src.api.plus_prompt import photo_prompt, promotion_v2_prompt, review_copy
from src.api.vision_api import ask_gemini_image
from src.app.mealkit_app import (
    ai_calls,
    call_model,
    load_model_json,
    mealkit_visitor_id,
    require_mealkit_admin,
    reserve_ai_call,
)
from src.app.auth import current_user, require_admin
from src.db import mealkit, plus
from src.model.PlusModel import FaqCreate, FavoriteUpdate, FeedbackRequest, PhotoCheckRequest, PromotionRequest

# 1. 확장 기능 라우터: 홍보 문구 고도화·피드백·FAQ·대시보드·사진 평가. 기존 API는 그대로 둡니다.
router = APIRouter(prefix="/mealkit")
logger = logging.getLogger(__name__)
RowId = Annotated[int, Path(ge=1, le=9_223_372_036_854_775_807)]
ChatId = Annotated[str, Path(pattern=r"^[0-9a-fA-F-]{36}$")]
MAX_IMAGE_BYTES = 2 * 1024 * 1024
PHOTO_NOTICE = "※ 사진만 보고 드린 의견이에요. 속까지 익었는지는 직접 확인해 주세요."
DATA_URL = re.compile(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=\s]+)$")


# ── 1. 홍보 문구 고도화 ────────────────────────────────────────────
@router.post("/promo/v2", summary="홍보 문구 만들기 (채널·말투 선택, 자동 검수, 이력 저장)", tags=["밀키트 홍보 문구"])
def promote_v2(body: PromotionRequest, admin_id: str = Depends(current_user)):
    # 2. 상품 정보와 즐겨찾기 예시로 채널별 문구를 만들고, 검수 결과와 함께 이력에 저장하기 위한 코드
    require_admin(admin_id)
    record = mealkit.get_kit(body.kit_id)
    fields = ("name", "price", "servings", "cook_min", "spicy", "tags", "ingredients")
    kit = {field: record[field] for field in fields}
    examples = plus.favorite_examples(body.channels)
    result = call_model(promotion_v2_prompt(kit, body.channels, body.tone, examples), body.provider)
    data = load_model_json(result["answer"], "홍보 문구")

    rows = []
    for channel in body.channels:
        text = data.get(channel) if isinstance(data, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise HTTPException(502, "AI가 일부 채널 문구를 만들지 못했습니다. 다시 시도해 주세요.")
        issues = review_copy(text, record)
        rows.append({
            "kit_id": body.kit_id, "channel": channel, "tone": body.tone,
            "body": with_allergen_notice(text.strip()), "passed": not issues,
            "issues": " / ".join(issues), "model": result["model"], "created_by": admin_id,
        })
    saved = plus.save_promos(rows)
    return {"copies": saved, "model": result["model"], "examples_used": sorted(examples)}


@router.get("/promos", summary="홍보 문구 이력", tags=["밀키트 홍보 문구"], dependencies=[Depends(require_mealkit_admin)])
def promo_history(kit_id: int | None = Query(None, ge=1)):
    return plus.list_promos(kit_id)


@router.patch("/promos/{promo_id}", summary="홍보 문구 즐겨찾기(⭐) 설정", tags=["밀키트 홍보 문구"], dependencies=[Depends(require_mealkit_admin)])
def promo_favorite(promo_id: RowId, body: FavoriteUpdate):
    return plus.set_favorite(promo_id, body.favorite)


# ── 2. 조리 답변 피드백 ───────────────────────────────────────────
@router.post("/chats/{chat_id}/feedback", summary="조리 답변 👍/👎", tags=["밀키트 AI"])
def chat_feedback(chat_id: ChatId, body: FeedbackRequest, user_id: str = Depends(mealkit_visitor_id)):
    # 3. 본인(같은 계정이나 같은 브라우저)의 조리 답변에만 평가를 남기기 위한 코드
    plus.set_helpful(chat_id, user_id, body.helpful)
    return {"ok": True, "helpful": body.helpful}


# ── 3. 관리자 대시보드 ────────────────────────────────────────────
@router.get("/admin/stats", summary="관리자 대시보드 숫자", tags=["밀키트 관리"], dependencies=[Depends(require_mealkit_admin)])
def admin_stats():
    # 4. DB 집계에 서버 메모리의 오늘 AI 호출 수를 더하기 위한 코드
    return {**plus.stats(), "ai_calls_24h": len(ai_calls)}


# ── 4. 가게 FAQ (RAG 맛보기 자료) ─────────────────────────────────
@router.get("/faqs", summary="가게 FAQ 목록", tags=["밀키트 FAQ"])
def faqs():
    return plus.list_faqs()


@router.post("/faqs", summary="가게 FAQ 추가", tags=["밀키트 FAQ"], status_code=201, dependencies=[Depends(require_mealkit_admin)])
def add_faq(body: FaqCreate):
    return plus.create_faq(body.model_dump())


@router.delete("/faqs/{faq_id}", summary="가게 FAQ 삭제", tags=["밀키트 FAQ"], dependencies=[Depends(require_mealkit_admin)])
def remove_faq(faq_id: RowId):
    return plus.delete_faq(faq_id)


# ── 5. 완성 요리 사진 평가 ────────────────────────────────────────
def decode_image(data_url: str) -> tuple[bytes, str]:
    # 5. data URL에서 사진 형식과 내용을 꺼내고 크기를 확인하기 위한 코드
    match = DATA_URL.match(data_url)
    if not match:
        raise HTTPException(422, "JPG·PNG·WEBP 사진만 올릴 수 있습니다.")
    try:
        image = base64.b64decode(match.group(2), validate=False)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "사진을 읽을 수 없습니다.") from None
    if not image or len(image) > MAX_IMAGE_BYTES:
        raise HTTPException(422, "사진은 2MB 이하로 올려 주세요.")
    return image, f"image/{match.group(1)}"


@router.post("/photo-check", summary="완성 요리 사진 평가 (사진은 저장하지 않음)", tags=["밀키트 AI"])
def photo_check(body: PhotoCheckRequest, _visitor: str = Depends(mealkit_visitor_id)):
    # 6. 고른 밀키트의 조리 순서와 사진을 비교해 3문장 평가를 돌려주기 위한 코드
    image, mime = decode_image(body.image)
    record = mealkit.get_kit(body.kit_id)
    kit = {field: record[field] for field in ("name", "ingredients", "steps")}
    reserve_ai_call()
    try:
        result = ask_gemini_image(photo_prompt(kit), image, mime)
    except Exception as error:
        logger.warning("사진 평가 모델 호출 실패 (%s)", type(error).__name__)
        raise HTTPException(502, "사진 평가 AI가 응답하지 못했습니다.") from None
    sentences = re.split(r"(?<=[.!?。！？])\s+|\n+", result["answer"].strip())
    comment = " ".join(s for s in sentences[:3] if s)
    return {"comment": f"{comment}\n\n{PHOTO_NOTICE}", "model": result["model"]}
