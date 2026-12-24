import logging
import re
from datetime import datetime, timezone
from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from src.api.plus_prompt import DISCLOSURE, SHARE_POINTS, added_sentences, review_share, share_prompt, with_disclosure
from src.app.auth import current_user, require_admin
from src.app.mealkit_app import call_model
from src.db import mealkit, reward
from src.model.RewardModel import ShareDraftRequest, ShareReviewRequest, ShareSubmitRequest

# 1. 고객 홍보 리워드 시험판: 구매한 회원이 후기를 공유하면 관리자 확인 후 모의 포인트를 줍니다.
#    실제 돈은 없고, 포인트도 '경제적 대가'이므로 글 첫 줄에 광고 표시를 서버가 강제합니다.
router = APIRouter(prefix="/mealkit")
logger = logging.getLogger(__name__)
RowId = Annotated[int, Path(ge=1, le=9_223_372_036_854_775_807)]

# 2. 채널별로 받아 주는 게시물 주소 (다른 사이트 주소는 받지 않음)
ALLOWED_HOSTS = {
    "instagram": ("instagram.com",),
    "daangn": ("daangn.com",),
    "blog": ("blog.naver.com", "tistory.com"),
}


def check_url(url: str, channel: str) -> str:
    # 3. https 주소이고 고른 채널의 사이트인지 확인하기 위한 코드
    parts = urlparse(url)
    host = (parts.hostname or "").lower()
    allowed = ALLOWED_HOSTS[channel]
    if parts.scheme != "https" or not any(host == h or host.endswith("." + h) for h in allowed):
        raise HTTPException(422, f"게시물 주소는 {', '.join(allowed)}의 https 주소여야 합니다.")
    return url


@router.get("/points/me", summary="내 포인트 잔액과 내역", tags=["고객 홍보 리워드"])
def my_points(user_id: str = Depends(current_user)):
    return {"balance": reward.point_balance(user_id), "history": reward.point_history(user_id), "per_share": SHARE_POINTS}


@router.get("/shares/me", summary="내 후기 공유 목록", tags=["고객 홍보 리워드"])
def my_shares(user_id: str = Depends(current_user)):
    return reward.list_shares(user_id=user_id)


@router.post("/shares/draft", summary="후기 공유 초안 만들기 (내 소감을 AI가 다듬음)", tags=["고객 홍보 리워드"], status_code=201)
def share_draft(body: ShareDraftRequest, user_id: str = Depends(current_user)):
    # 4. 본인이 산 상품인지 확인 → AI가 소감을 다듬음 → 첫 줄 광고 표시 → 검수 결과와 함께 초안 저장
    if not reward.order_has_kit(user_id, body.order_id, body.kit_id):
        raise HTTPException(403, "내가 주문한 상품만 후기를 공유할 수 있어요.")
    if reward.active_share_exists(body.order_id, body.kit_id):
        raise HTTPException(409, "이 주문의 이 상품은 이미 후기를 공유했어요.")
    kit = mealkit.get_kit(body.kit_id)
    result = call_model(share_prompt({"name": kit["name"], "tags": kit["tags"]}, body.channel, body.comment), body.provider)
    text = re.sub(r"^```\w*\s*|\s*```$", "", result["answer"].strip())
    final = with_disclosure(text)
    issues = review_share(final, kit["name"])
    if added_sentences(body.comment, final):
        # 4-1. (12-24 시험 결과) 지시만으로는 AI가 말을 덧붙여서, 문장이 늘면 손님이 직접 확인하도록 경고합니다.
        issues.append("내 소감보다 문장이 늘었어요. 내가 하지 않은 말은 지워 주세요")
    saved = reward.save_share({
        "user_id": user_id, "order_id": body.order_id, "kit_id": body.kit_id, "channel": body.channel,
        "comment": body.comment, "body": final, "status": "초안",
    })
    return {**saved, "issues": issues, "disclosure": DISCLOSURE}


@router.post("/shares/{share_id}/submit", summary="게시 후 주소 제출", tags=["고객 홍보 리워드"])
def share_submit(share_id: RowId, body: ShareSubmitRequest, user_id: str = Depends(current_user)):
    # 5. 고객이 고친 글도 다시 검수하고(첫 줄 표시 강제), 채널 사이트 주소인지 확인한 뒤 '제출' 상태로 바꿈
    share = reward.get_share(share_id)
    if share["user_id"] != user_id:
        raise HTTPException(404, "Record not found.")
    url = check_url(body.url, share["channel"])
    final = with_disclosure(body.body)
    kit = mealkit.get_kit(share["kit_id"]) if share["kit_id"] else {"name": ""}
    issues = review_share(final, kit["name"])
    if added_sentences(share["comment"], final):
        issues.append("내 소감보다 문장이 늘었어요. 내가 하지 않은 말은 지워 주세요")
    if issues:
        raise HTTPException(422, "검수를 통과하지 못했어요: " + " / ".join(issues))
    if reward.active_share_exists(share["order_id"], share["kit_id"]):
        raise HTTPException(409, "이 주문의 이 상품은 이미 후기를 공유했어요.")
    rows = reward.update_share(share_id, {"body": final, "url": url, "status": "제출"}, user_id=user_id, status_in=["초안", "반려"])
    if not rows:
        raise HTTPException(409, "이미 제출했거나 확인이 끝난 후기예요.")
    return rows[0]


@router.get("/admin/shares", summary="후기 공유 목록 (관리자)", tags=["고객 홍보 리워드"])
def admin_shares(status: str | None = Query(None, pattern="^(초안|제출|승인|반려)$"), user_id: str = Depends(current_user)):
    require_admin(user_id)
    return reward.list_shares(status=status)


@router.post("/admin/shares/{share_id}/review", summary="후기 공유 승인·반려 (관리자)", tags=["고객 홍보 리워드"])
def admin_review(share_id: RowId, body: ShareReviewRequest, admin_id: str = Depends(current_user)):
    # 6. 승인은 관리자가 실제 게시물 첫 부분의 광고 표시를 확인했다고 체크해야만 가능, 승인 때 포인트 적립
    require_admin(admin_id)
    if body.approve and not body.disclosure_checked:
        raise HTTPException(422, "게시물 첫 부분의 광고 표시를 확인한 뒤 체크해 주세요.")
    now = datetime.now(timezone.utc).isoformat()
    fields = {"status": "승인" if body.approve else "반려", "reviewed_by": admin_id, "reviewed_at": now,
              "points": SHARE_POINTS if body.approve else 0}
    rows = reward.update_share(share_id, fields, status_in=["제출"])
    if not rows:
        raise HTTPException(409, "제출 상태인 후기만 확인할 수 있어요.")
    share = rows[0]
    if body.approve:
        try:
            reward.add_points(share["user_id"], SHARE_POINTS, f"후기 공유 #{share_id} 승인", share_id=share_id)
        except Exception:
            reward.update_share(share_id, {"status": "제출", "points": 0, "reviewed_by": "", "reviewed_at": None})
            raise
    return share
