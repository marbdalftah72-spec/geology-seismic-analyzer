"""Reusable input validation helpers (standard library only)."""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone

from .errors import ValidationError

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}$")


def require_id(value: str, field: str = "id") -> str:
    if not isinstance(value, str) or not _ID_RE.match(value.strip()):
        raise ValidationError(f"{field} must be 1-64 chars of letters/digits/_/./-")
    return value.strip()


def require_text(value: str, field: str, *, max_len: int = 500, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be text")
    value = value.strip()
    if not allow_empty and not value:
        raise ValidationError(f"{field} must not be empty")
    if len(value) > max_len:
        raise ValidationError(f"{field} exceeds {max_len} characters")
    return value


def require_number(value, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field} must be a number")
    out = float(value)
    if not math.isfinite(out):
        raise ValidationError(f"{field} must be finite")
    return out


def require_range(value, field: str, lo: float, hi: float) -> float:
    out = require_number(value, field)
    if not (lo <= out <= hi):
        raise ValidationError(f"{field}={out} outside [{lo}, {hi}]")
    return out


def require_positive(value, field: str, *, allow_zero: bool = False) -> float:
    out = require_number(value, field)
    if out < 0 or (out == 0 and not allow_zero):
        raise ValidationError(f"{field} must be {'non-negative' if allow_zero else 'positive'}")
    return out


def require_int_range(value, field: str, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{field} must be an integer")
    if not (lo <= value <= hi):
        raise ValidationError(f"{field}={value} outside [{lo}, {hi}]")
    return value


def validate_latitude(value) -> float:
    return require_range(value, "latitude", -90.0, 90.0)


def validate_longitude(value) -> float:
    return require_range(value, "longitude", -180.0, 180.0)


def validate_depth_km(value) -> float:
    return require_range(value, "depth_km", -5.0, 800.0)


def validate_magnitude(value) -> float:
    return require_range(value, "magnitude", -2.0, 10.5)


def parse_datetime(value) -> datetime:
    """Parse ISO-8601 text (accepting trailing Z) into aware UTC datetime."""
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        text = value.strip().replace("Z", "+00:00") if value.strip().endswith("Z") else value.strip()
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValidationError(f"invalid datetime: {value!r}") from exc
    else:
        raise ValidationError("datetime must be ISO-8601 text or datetime")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def validate_samples(samples, field: str = "samples") -> list[float]:
    if samples is None:
        raise ValidationError(f"{field} must not be None")
    try:
        items = list(samples)
    except TypeError as exc:
        raise ValidationError(f"{field} must be a sequence") from exc
    if not items:
        raise ValidationError(f"{field} must not be empty")
    return [require_number(v, f"{field}[{i}]") for i, v in enumerate(items)]
