from fastapi import Depends, FastAPI, Query
from src.app.auth import require_admin
from src.model.BoradModel import BoardModel
import src.db.board as board

app = FastAPI()

#CRUD API SERVER 개발

@app.get("/get/{board_id}")
def board_get(board_id:str):
    result =board.get_board(board_id)
    return result

@app.get("/getall")
def board_getall(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    result =board.list_boards(offset, limit)
    return result

@app.post("/create", dependencies=[Depends(require_admin)])
def board_create(board_model:BoardModel):
    result=board.create_board(board_model.title, board_model.content)
    return result

# 게시글 수정 (PUT)
@app.put("/modify/{board_id}", dependencies=[Depends(require_admin)])
def board_modify(board_id: str, board_model: BoardModel):
    result = board.update_board(board_id, board_model.title, board_model.content)
    return result

# 게시글 삭제 (DELETE)
@app.delete("/delete/{board_id}", dependencies=[Depends(require_admin)])
def board_delete(board_id: str):
    result = board.delete_board(board_id)
    return result
