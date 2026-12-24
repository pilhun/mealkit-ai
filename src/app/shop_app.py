import logging
import os
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Response
from supabase import AuthApiError

from src.app import auth as auth_module
from src.app.auth import current_user, is_admin, require_admin
from src.db import reward, shop
from src.model.ShopModel import OrderCreate, SignupRequest

# 1. 회원가입·주문(모의 결제)·지도 설정을 담당하는 라우터입니다. 기존 API는 건드리지 않습니다.
router = APIRouter()
logger = logging.getLogger(__name__)
SIGNUPS_PER_HOUR = 30
signups: deque[float] = deque()
signups_lock = Lock()


def allow_signup() -> bool:
    # 2. 공개 화면에서 가입이 폭주하지 않도록 시간당 가입 수를 제한하기 위한 코드
    now = monotonic()
    with signups_lock:
        while signups and now - signups[0] > 3600:
            signups.popleft()
        if len(signups) >= SIGNUPS_PER_HOUR:
            return False
        signups.append(now)
        return True


@router.post("/auth/signup", tags=["Authentication"], summary="회원가입 (가입 즉시 로그인)")
def signup(body: SignupRequest, response: Response):
    # 3. 확인된 계정을 만든 뒤 같은 이메일로 로그인해 토큰을 돌려줍니다.
    if not allow_signup():
        raise HTTPException(429, "가입 요청이 많습니다. 잠시 뒤 다시 시도해 주세요.")
    try:
        shop.create_confirmed_user(body.email, body.password)
    except shop.DatabaseUnavailable as error:
        cause = error.__cause__
        if isinstance(cause, AuthApiError) and cause.status in (400, 409, 422):
            raise HTTPException(409, "이미 가입된 이메일이거나 쓸 수 없는 이메일입니다.") from None
        raise
    try:
        result = auth_module.auth_client().sign_in_with_password({"email": body.email, "password": body.password})
    except Exception as error:
        logger.warning("Sign-in after signup failed (%s)", type(error).__name__)
        raise HTTPException(503, "가입은 됐지만 로그인하지 못했습니다. 로그인 창에서 다시 시도해 주세요.") from None
    response.headers["Cache-Control"] = "no-store"
    return {"access_token": result.session.access_token, "is_admin": is_admin(str(result.user.id))}


@router.get("/mealkit/config", tags=["밀키트 주문"], summary="화면 설정 (지도 키·배송비 규칙)")
def config():
    # 4. 카카오 JavaScript 키는 화면에 공개되는 키입니다(도메인 등록으로 보호). 없으면 빈 값.
    return {
        "kakao_js_key": os.getenv("KAKAO_JS_KEY", "").strip(),
        "free_ship_min": shop.FREE_SHIP_MIN,
        "ship_fee": shop.SHIP_FEE,
    }


@router.post("/mealkit/orders", tags=["밀키트 주문"], summary="주문하기 (모의 결제)", status_code=201)
def create_order(body: OrderCreate, user_id: str = Depends(current_user)):
    # 5. 화면에서 온 가격은 믿지 않고 DB 가격으로 합계·배송비를 다시 계산해 저장합니다.
    kits = shop.kits_for_order([item.kit_id for item in body.items])
    missing = [item.kit_id for item in body.items if item.kit_id not in kits]
    if missing:
        raise HTTPException(400, "판매가 끝난 상품이 장바구니에 있습니다. 장바구니를 확인해 주세요.")
    items = [
        {"kit_id": item.kit_id, "name": kits[item.kit_id]["name"], "price": kits[item.kit_id]["price"], "qty": item.qty}
        for item in body.items
    ]
    subtotal = sum(item["price"] * item["qty"] for item in items)
    fee = shop.shipping_fee(subtotal)
    # 5-1. (12-24 리워드 시험판) 포인트는 잔액 안에서, 상품 합계까지만 쓸 수 있습니다.
    used = 0
    if body.points_use:
        if body.points_use > reward.point_balance(user_id):
            raise HTTPException(400, "보유 포인트보다 많이 쓸 수 없어요.")
        used = min(body.points_use, subtotal)
    order = {
        "user_id": user_id, "receiver": body.receiver, "request": body.request,
        "subtotal": subtotal, "ship_fee": fee, "total": subtotal + fee - used,
    }
    if used:
        order["points_used"] = used
    saved = shop.save_order(order, items)
    if used:
        try:
            reward.add_points(user_id, -used, f"주문 #{saved['order_id']} 결제에 사용", order_id=saved["order_id"])
        except Exception:
            shop.delete_order(saved["order_id"])
            raise
    return saved


@router.get("/mealkit/orders/me", tags=["밀키트 주문"], summary="내 주문 목록")
def my_orders(user_id: str = Depends(current_user)):
    # 6. 로그인한 사람 본인의 주문만 돌려줍니다.
    return shop.list_orders(user_id)


@router.get("/mealkit/admin/orders", tags=["밀키트 주문"], summary="전체 주문 목록 (관리자)")
def all_orders(user_id: str = Depends(current_user)):
    # 7. 관리자만 전체 주문을 볼 수 있습니다.
    require_admin(user_id)
    return shop.list_orders()
