from fastapi import Depends, FastAPI, Query
from src.app.auth import require_admin
from src.model.ItemModel import ItemModel
import src.db.item as item

app = FastAPI()

# CRUD API SERVER 개발

@app.get("/get/{item_id}")
def item_get(item_id: str):
    result = item.get_item(item_id)
    return result

@app.get("/getall")
def item_getall(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    result = item.list_items(offset, limit)
    return result

@app.post("/create", dependencies=[Depends(require_admin)])
def item_create(item_model: ItemModel):
    result = item.create_item(item_model.name, item_model.price, item_model.rate)
    return result

# 아이템 수정 (PUT)
@app.put("/modify/{item_id}", dependencies=[Depends(require_admin)])
def item_modify(item_id: str, item_model: ItemModel):
    result = item.update_item(item_id, item_model.name, item_model.price, item_model.rate)
    return result

# 아이템 삭제 (DELETE)
@app.delete("/delete/{item_id}", dependencies=[Depends(require_admin)])
def item_delete(item_id: str):
    result = item.delete_item(item_id)
    return result
