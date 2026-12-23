import logging
from functools import wraps

from src.db.errors import DatabaseUnavailable, RecordNotFound

logger = logging.getLogger(__name__)


def database_operation(operation):
    @wraps(operation)
    def execute(*args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except RecordNotFound:
            raise
        except Exception as error:
            logger.warning("Database operation %s failed (%s)", operation.__name__, type(error).__name__)
            raise DatabaseUnavailable from error

    return execute


def record_or_404(rows):
    if not rows:
        raise RecordNotFound
    return rows[0]


def list_page(table, offset, limit):
    return table.select("*").order("id", desc=True).range(offset, offset + limit - 1).execute().data
