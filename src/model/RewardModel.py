from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

IdField = Field(ge=1, le=9_223_372_036_854_775_807)


class ShareDraftRequest(BaseModel):
    # 1. 후기 공유 초안 요청: 어느 주문의 어느 상품인지, 채널, 고객이 직접 쓴 소감(10~300자)
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    order_id: int = IdField
    kit_id: int = IdField
    channel: Literal["instagram", "daangn", "blog"] = "instagram"
    comment: str = Field(min_length=10, max_length=300)
    provider: Literal["gemini", "openai"] = "gemini"


class ShareSubmitRequest(BaseModel):
    # 2. 게시 후 제출: 고객이 고친 최종 글과 게시물 주소(https)
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    body: str = Field(min_length=10, max_length=3000)
    url: str = Field(min_length=10, max_length=300)


class ShareReviewRequest(BaseModel):
    # 3. 관리자 확인: 승인하려면 '게시물 첫 부분의 광고 표시'를 직접 확인했다는 체크가 필요
    model_config = ConfigDict(extra="forbid")
    approve: bool
    disclosure_checked: bool = False
