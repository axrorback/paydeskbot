"""Chatda yozilgan summani o'qish: "2 000 000", "2.000.000", "500 ming", "1,5 mln"."""

import re
from decimal import Decimal

from apps.core.exceptions import InvalidInput
from apps.core.money import require_positive

_UNITS = {"": 1, "ming": 1_000, "k": 1_000, "mln": 1_000_000, "million": 1_000_000, "mlrd": 1_000_000_000}
_PATTERN = re.compile(
    r"^([\d\s.,'’_]+?)\s*(ming|k|mln|million|mlrd)?\s*(?:so['’ʻ`]?m|uzs|sum)?$", re.IGNORECASE | re.ASCII
)


def parse_amount(text: str) -> Decimal:
    error = InvalidInput("Summani tushunmadim. Masalan: 500000, 500 ming yoki 1,5 mln")
    match = _PATTERN.match(text.strip())
    if match is None:
        raise error
    number, unit = re.sub(r"[\s'’_]", "", match[1]), (match[2] or "").lower()
    grouped = re.fullmatch(r"[0-9]{1,3}([.,][0-9]{3})+", number)
    if grouped and not unit:
        number = re.sub(r"[.,]", "", number)
    elif not re.fullmatch(r"[0-9]+([.,][0-9]+)?", number):
        raise error
    return require_positive(Decimal(number.replace(",", ".")) * _UNITS[unit])
