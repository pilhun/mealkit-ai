from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import src.app.aichat_app as aichat
import src.app.board_app as board
import src.app.item_app as item ##요기
from src.app.auth import router as auth_router
from src.app.mealkit_app import router as mealkit_router
from src.app.shop_app import router as shop_router
from src.app.plus_app import router as plus_router
from src.app.reward_app import router as reward_router
from src.db.errors import DatabaseUnavailable, RecordNotFound

app  =FastAPI(title="Total API Server")
web_dir = Path(__file__).resolve().parents[1] / "web"
app.mount("/assets", StaticFiles(directory=web_dir / "assets"), name="assets")
app.include_router(auth_router)
# 밀키트 상품 API를 기존 서버에 연결합니다.
app.include_router(mealkit_router)
# 회원가입·주문(모의 결제)·지도 설정 API를 연결합니다.
app.include_router(shop_router)
# 12-24 확장 기능(홍보 문구 고도화·피드백·FAQ·대시보드·사진 평가) API를 연결합니다.
app.include_router(plus_router)
# 12-24 고객 홍보 리워드 시험판(후기 공유·모의 포인트) API를 연결합니다.
app.include_router(reward_router)


@app.exception_handler(DatabaseUnavailable)
async def database_unavailable(request, error):
    return JSONResponse(status_code=503, content={"detail": "Database service unavailable."})


@app.exception_handler(RecordNotFound)
async def record_not_found(request, error):
    return JSONResponse(status_code=404, content={"detail": "Record not found."})

app.include_router(
    aichat.app.router,
    prefix="/aichat",
    tags=["Ai Chat"]
)

app.include_router(
    board.app.router,
    prefix="/board",
    tags=["Board API"]
)
# 2. Item API 라우터 등록 추가 ##요기
app.include_router(
    item.app.router,
    prefix="/item",
    tags=["Item API"]
)


@app.get("/health")
def health():
    return {"status":"OK"}

# 첫 주소는 밀키트 화면으로 연결합니다. 수업 때 만든 홈은 /ui/home에 그대로 있습니다.
@app.get("/", include_in_schema=False)
def first_page():
    return RedirectResponse("/ui/mealkit")


@app.get("/ui/home", include_in_schema=False)
@app.get("/ui/chat", include_in_schema=False)
@app.get("/ui/board", include_in_schema=False)
@app.get("/ui/items", include_in_schema=False)
def main():
    return FileResponse(web_dir / "index.html")


# 밀키트 화면: 12-24부터 한 페이지 새 화면(okki.html). 이전 화면은 /ui/mealkit-classic에 그대로 둡니다.
@app.get("/ui/mealkit", include_in_schema=False)
def mealkit_page():
    return FileResponse(web_dir / "okki.html")


@app.get("/ui/mealkit-classic", include_in_schema=False)
def mealkit_classic_page():
    return FileResponse(web_dir / "mealkit.html")
