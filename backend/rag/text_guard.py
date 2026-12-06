import re
from collections import Counter

_MEASURE = re.compile(
    r"(?P<num>\d[\d,，]*(?:\.\d+)?)\s*"
    r"(?P<unit>万元|千元|元|周岁|个工作日|工作日|天|日|月|年|次|小时|%|％)"
)
_CURRENCY = re.compile(r"[¥￥]\s*(?P<num>\d[\d,，]*(?:\.\d+)?)")
_WHITESPACE = re.compile(r"\s+")


def _normalized_number(value: str) -> str:
    digits = value.replace(",", "").replace("，", "").rstrip(".")
    stripped = digits.lstrip("0")
    return stripped or "0"


def _facts(text: str) -> Counter[str]:
    measures = Counter(
        f"{_normalized_number(match.group('num'))}{match.group('unit')}"
        for match in _MEASURE.finditer(text)
    )
    currencies = Counter(
        f"¥{_normalized_number(match.group('num'))}"
        for match in _CURRENCY.finditer(text)
    )
    return measures + currencies


def is_safe_rewrite(raw: str, rewritten: str) -> bool:
    if not rewritten.strip():
        return False

    raw_compact = _WHITESPACE.sub("", raw)
    rewritten_compact = _WHITESPACE.sub("", rewritten)
    if not raw_compact:
        return False

    ratio = len(rewritten_compact) / len(raw_compact)
    if not 0.55 <= ratio <= 1.7:
        return False

    return _facts(raw) == _facts(rewritten)
