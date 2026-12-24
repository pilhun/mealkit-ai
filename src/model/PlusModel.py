from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

KitIdField = Field(ge=1, le=9_223_372_036_854_775_807)
Channel = Literal["instagram", "daangn", "blog"]
MAX_IMAGE_CHARS = 2_900_000  # base64로 2MB 사진이 약 2.8백만 글자


class PromotionRequest(BaseModel):
    # 1. 홍보 문구 고도화: 상품·채널(1~3개)·말투·모델을 검사하기 위한 코드
    model_config = ConfigDict(extra="forbid")
    kit_id: int = KitIdField
    channels: list[Channel] = Field(default_factory=lambda: ["instagram", "daangn"], min_length=1, max_length=3)
    tone: Literal["친근", "정중", "재치"] = "친근"
    provider: Literal["gemini", "openai"] = "gemini"

    @field_validator("channels")
    @classmethod
    def unique_channels(cls, channels):
        # 2. 같은 채널을 두 번 고르지 못하게 하기 위한 코드
        if len(set(channels)) != len(channels):
            raise ValueError("같은 채널은 한 번만 고를 수 있습니다.")
        return channels


class FavoriteUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    favorite: bool


class FeedbackRequest(BaseModel):
    # 3. 조리 답변 👍(true)/👎(false)
    model_config = ConfigDict(extra="forbid")
    helpful: bool


class FaqCreate(BaseModel):
    # 4. 관리자 FAQ 추가 (kit_id가 없으면 모든 상품 공통)
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    kit_id: int | None = Field(default=None, ge=1, le=9_223_372_036_854_775_807)
    question: str = Field(min_length=1, max_length=200)
    answer: str = Field(min_length=1, max_length=1000)
    keywords: str = Field(default="", max_length=200)


class PhotoCheckRequest(BaseModel):
    # 5. 완성 요리 사진 평가: 상품 ID와 data URL 형식 사진(2MB 이하)
    model_config = ConfigDict(extra="forbid")
    kit_id: int = KitIdField
    image: str = Field(min_length=30, max_length=MAX_IMAGE_CHARS)
