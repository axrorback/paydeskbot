from decimal import Decimal
from typing import Any

from rest_framework.renderers import JSONRenderer
from rest_framework.utils.encoders import JSONEncoder


class ExactDecimalEncoder(JSONEncoder):
    """DRF serializersiz qaytgan Decimalni floatga aylantiradi, pul uchun bu aniqlikni yo'qotadi."""

    def default(self, obj: Any) -> Any:
        return str(obj) if isinstance(obj, Decimal) else super().default(obj)


class ExactJSONRenderer(JSONRenderer):
    encoder_class = ExactDecimalEncoder
