import logging

from apps.core.context import get_context


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_context().request_id
        return True
