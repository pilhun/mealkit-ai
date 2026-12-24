from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class MealkitProduct(BaseModel):
    # 1. 입력 문자열의 앞뒤 공백을 정리하고 DB 생성 필드의 입력을 막습니다.
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    # 2. 밀키트 테이블에 저장할 상품 정보와 허용 범위를 정의합니다.
    name: str = Field(min_length=1)
    price: int = Field(ge=0, le=2_147_483_647)
    servings: int = Field(ge=1, le=6)
    cook_min: int = Field(ge=1, le=180)
    spicy: int = Field(default=0, ge=0, le=3)
    tags: str = ""
    ingredients: str = Field(min_length=1)
    allergens: str = ""
    steps: str = Field(min_length=1)


# 3. 선호 및 제외 조건의 항목별 최대 길이를 정합니다.
Preference = Annotated[str, Field(min_length=1, max_length=80)]


class MealkitQuestion(BaseModel):
    # 4. 공통 질문과 모델 공급자, 기존 호출자용 선택 사용자 ID를 검증합니다.
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    user_id: str | None = Field(default=None, min_length=1, max_length=128)
    question: str = Field(min_length=1, max_length=4000)
    provider: Literal["gemini", "openai"] = "gemini"


class MealkitRecommendation(MealkitQuestion):
    # 5. 추천 후보를 좁힐 조건입니다. dislikes에 제외할 재료를 입력합니다.
    people: int = Field(ge=1, le=6)
    max_min: int = Field(ge=1, le=180)
    spicy_ok: bool
    likes: list[Preference] = Field(default_factory=list, max_length=20)
    dislikes: list[Preference] = Field(default_factory=list, max_length=20)


class MealkitCooking(MealkitQuestion):
    # 6. 조리 답변에 사용할 상품 ID를 검증합니다.
    kit_id: int = Field(ge=1, le=9_223_372_036_854_775_807)


class MealkitPromotion(BaseModel):
    # 7. 홍보 문구를 만들 상품 ID와 모델 공급자를 검증합니다.
    model_config = ConfigDict(extra="forbid")
    kit_id: int = Field(ge=1, le=9_223_372_036_854_775_807)
    provider: Literal["gemini", "openai"] = "gemini"


class MealkitPick(BaseModel):
    kit_id: int
    reason: str


class MealkitRecommendations(BaseModel):
    picks: list[MealkitPick]
    tip: str


class MealkitCookingAnswer(BaseModel):
    answer: str
    model: str
    chat_id: str | None = None  # 12-24: 👍/👎 평가용 기록 번호
    sources: list[str] = []  # 12-24: 답변에 참고한 가게 FAQ 질문


class MealkitPromotionCopies(BaseModel):
    instagram: str
    daangn: str
    model: str
