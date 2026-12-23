from src.api.db_api import get_client, get_date_key
from src.db.operations import database_operation, list_page, record_or_404


@database_operation
def get_board(board_id):
    rows = get_client().table("board").select("*").eq("id", board_id).execute().data
    return record_or_404(rows)


@database_operation
def create_board(title, content):
    record = {"id": get_date_key(), "title": title, "content": content}
    return get_client().table("board").insert(record).execute().data[0]


@database_operation
def list_boards(offset=0, limit=50):
    return list_page(get_client().table("board"), offset, limit)


@database_operation
def update_board(board_id, title, content):
    record = {"title": title, "content": content}
    rows = get_client().table("board").update(record).eq("id", board_id).execute().data
    return record_or_404(rows)


@database_operation
def delete_board(board_id):
    rows = get_client().table("board").delete().eq("id", board_id).execute().data
    return record_or_404(rows)
