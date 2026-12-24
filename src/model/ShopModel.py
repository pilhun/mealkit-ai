from pydantic import BaseModel, ConfigDict, Field, field_validator


class SignupRequest(BaseModel):
    # 1. 회원가입 입력값: 이메일 형식과 비밀번호 최소 길이를 검사합니다.
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=6, max_length=72)


class OrderItem(BaseModel):
    # 2. 장바구니 한 줄: 상품 번호와 수량만 받습니다. 가격은 서버가 DB에서 다시 계산합니다.
    model_config = ConfigDict(extra="forbid")
    kit_id: int = Field(ge=1, le=9_223_372_036_854_775_807)
    qty: int = Field(ge=1, le=10)


class OrderCreate(BaseModel):
    # 3. 주문서 입력값: 실제 주소·전화번호는 받지 않습니다 (시연용 모의 주문).
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    items: list[OrderItem] = Field(min_length=1, max_length=20)
    receiver: str = Field(min_length=1, max_length=20)
    request: str = Field(default="", max_length=100)
    points_use: int = Field(default=0, ge=0, le=1_000_000)  # 12-24 리워드 시험판: 쓸 포인트(모의)

    @field_validator("items")
    @classmethod
    def unique_kits(cls, items):
        # 4. 같은 상품이 두 줄로 오면 주문 금액이 꼬이지 않도록 막습니다.
        ids = [item.kit_id for item in items]
        if len(ids) != len(set(ids)):
            raise ValueError("같은 상품은 한 줄로 합쳐 주세요.")
        return items
