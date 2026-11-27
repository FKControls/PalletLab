"""JavaScript number semantics used by the original PalletLab engine.

The machine files must come out byte-for-byte the same as the original browser app,
so rounding, remainder and number-to-text conversion follow the JavaScript rules here.
"""
from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

INF = math.inf


def js_round(x: float) -> float:
    """Math.round: nearest integer, ties toward +infinity."""
    if not math.isfinite(x):
        return x
    f = math.floor(x)
    return float(f + 1 if x - f >= 0.5 else f)


def r1(v: float) -> float:
    """Round to the nearest 0.5 mm (JS: Math.round(v*2)/2)."""
    return js_round(v * 2) / 2


def jsmod(a: float, b: float) -> float:
    """JS % operator: the result takes the sign of the dividend."""
    if b == 0:
        return math.nan
    return math.fmod(a, b)


def norm180(rot: float) -> int:
    """(((Math.round(rot)%180)+180)%180)"""
    return int(jsmod(jsmod(js_round(rot), 180) + 180, 180))


def to_int32(v) -> int:
    """JS `v|0`."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0
    if not math.isfinite(v):
        return 0
    v = int(v)  # truncates toward zero
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


def plus(v) -> float:
    """JS unary plus (NaN for junk)."""
    if isinstance(v, bool):
        return float(v)
    if v is None:
        return 0.0
    if v == "":
        return 0.0
    try:
        return float(v)
    except (TypeError, ValueError):
        return math.nan


def or_num(v, default: float) -> float:
    """JS `+v || default` (falls back on 0 and NaN)."""
    f = plus(v)
    return default if (f == 0 or math.isnan(f)) else f


def truthy(v) -> bool:
    if isinstance(v, float) and math.isnan(v):
        return False
    return bool(v)


def js_str(v) -> str:
    """String(v) for numbers, booleans, strings and None."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "undefined"
    if isinstance(v, str):
        return v
    if isinstance(v, int):
        return str(v)
    f = float(v)
    if math.isnan(f):
        return "NaN"
    if math.isinf(f):
        return "Infinity" if f > 0 else "-Infinity"
    if f == 0:
        return "0"
    if f.is_integer() and abs(f) < 1e21:
        return str(int(f))
    r = repr(f)
    if "e" in r or "E" in r:
        mant, exp = r.split("e")
        e = int(exp)
        if -7 < e < 21:
            d = Decimal(r)
            s = format(d, "f")
            return s
        mant = mant.rstrip("0").rstrip(".") if "." in mant else mant
        return f"{mant}e{'+' if e > 0 else '-'}{abs(e)}"
    return r


def to_fixed(v: float, d: int) -> str:
    """Number.prototype.toFixed: exact decimal value, ties away from zero."""
    if not math.isfinite(v):
        return js_str(v)
    if abs(v) >= 1e21:
        return js_str(v)
    q = Decimal(1).scaleb(-d)
    s = format(Decimal(v).quantize(q, rounding=ROUND_HALF_UP), "f")
    if s.startswith("-") and Decimal(s) == 0:
        s = s[1:]
    return s


def f1(v: float) -> str:
    return to_fixed(js_round(v * 10) / 10, 1)


def f3(v: float) -> str:
    return to_fixed(js_round(v * 1000) / 1000, 3)


def fmt(v, d: int = 0) -> str:
    """toLocaleString('en-AU', {minimumFractionDigits:d, maximumFractionDigits:d})."""
    f = plus(v)
    if math.isnan(f):
        return "NaN"
    if math.isinf(f):
        return "∞" if f > 0 else "-∞"
    q = Decimal(1).scaleb(-d)
    dec = Decimal(f).quantize(q, rounding=ROUND_HALF_UP)
    neg = dec < 0
    s = format(abs(dec), f",.{d}f")
    if neg and Decimal(s.replace(",", "")) != 0:
        s = "-" + s
    return s


def js_max(*vals) -> float:
    if not vals:
        return -INF
    return max(vals)


def js_min(*vals) -> float:
    if not vals:
        return INF
    return min(vals)


def hypot(*vals) -> float:
    return math.hypot(*vals)


def int_if_whole(v):
    """Numbers that JSON.stringify would print without a decimal point."""
    if isinstance(v, float) and v.is_integer() and math.isfinite(v):
        return int(v)
    return v
