#ItemModel.py

from pydantic import BaseModel, Field


class ItemModel(BaseModel):
    name: str = Field(min_length=1)
    price: int = Field(ge=0, le=2_147_483_647)
    rate: float = Field(ge=0.0, le=999.99)    # 0.0 이상 소수점 숫자
