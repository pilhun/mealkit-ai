from datetime import datetime, timezone

from src.api.db_api import get_client, get_date_key
from src.db.operations import database_operation, list_page, record_or_404


@database_operation
def get_item(item_id):
    rows = get_client().table("item").select("*").eq("id", item_id).execute().data
    return record_or_404(rows)


@database_operation
def create_item(name, price, rate):
    now = datetime.now(timezone.utc).isoformat()
    record = {
        "id": get_date_key(), "name": name, "price": price, "rate": rate,
        "created_at": now, "updated_at": now,
    }
    return get_client().table("item").insert(record).execute().data[0]


@database_operation
def list_items(offset=0, limit=50):
    return list_page(get_client().table("item"), offset, limit)


@database_operation
def update_item(item_id, name, price, rate):
    record = {
        "name": name, "price": price, "rate": rate,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    rows = get_client().table("item").update(record).eq("id", item_id).execute().data
    return record_or_404(rows)


@database_operation
def delete_item(item_id):
    rows = get_client().table("item").delete().eq("id", item_id).execute().data
    return record_or_404(rows)
