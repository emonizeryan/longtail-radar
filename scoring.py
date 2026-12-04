"""Scoring for LongTail Radar.

Combines liquidity depth, 24h volume, pool age, price momentum and
transaction count into a 0-100 radar score, and attaches plain-English
risk notes. Pure functions over the normalized pool schema from
coingecko.normalize_pool — no I/O, fully unit-testable.
"""

import math
from datetime import datetime, timezone

WEIGHTS = {
    "liquidity": 30,
    "volume": 25,
    "age": 15,
    "momentum": 15,
    "tx_count": 15,
}


def _clamp(value, lo=0.0, hi=100.0):
    return max(lo, min(hi, value))


def _log_score(value, floor_value, ceil_value):
    """Map a USD/count value onto 0-100 on a log scale between floor and ceil."""
    if value <= 0:
        return 0.0
    lo, hi = math.log10(floor_value), math.log10(ceil_value)
    return _clamp((math.log10(value) - lo) / (hi - lo) * 100.0)


def pool_age_hours(pool, now=None):
    """Hours since pool_created_at (ISO-8601). None if unparseable."""
    raw = pool.get("pool_created_at") or ""
    if not raw:
        return None
    try:
        created = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    now = now or datetime.now(timezone.utc)
    return max(0.0, (now - created).total_seconds() / 3600.0)


def age_score(hours):
    """Sweet spot: a few hours to a few days old. Brand-new pools are
    unproven; ancient pools are no longer 'long tail' opportunities."""
    if hours is None:
        return 40.0
    if hours < 1:
        return 35.0
    if hours < 6:
        return 70.0
    if hours < 24 * 7:
        return 100.0
    if hours < 24 * 30:
        return 75.0
    return 55.0


def momentum_score(pct_change_h24):
    """Reward healthy positive momentum; punish dumps and vertical pumps."""
    pct = pct_change_h24
    if pct <= -50:
        return 5.0
    if pct < 0:
        return _clamp(45.0 + pct * 0.8)
    if pct <= 30:
        return _clamp(55.0 + pct * 1.5)
    if pct <= 100:
        return _clamp(100.0 - (pct - 30) * 0.4)
    return _clamp(72.0 - (pct - 100) * 0.15, 10.0, 72.0)


def risk_notes(pool, hours):
    """Plain-English warnings a human should see before touching a pool."""
    notes = []
    liq = pool.get("liquidity_usd", 0.0)
    vol = pool.get("volume_h24_usd", 0.0)
    pct = pool.get("price_change_h24_pct", 0.0)
    tx = pool.get("tx_h24", 0)

    if liq <= 0:
        notes.append("No measurable liquidity — treat as untradeable until proven otherwise.")
    elif liq < 10_000:
        notes.append("Very low liquidity ($%s) — exits will slip hard." % _fmt_usd(liq))
    elif liq < 50_000:
        notes.append("Thin liquidity ($%s) — size positions small." % _fmt_usd(liq))

    if hours is not None and hours < 1:
        notes.append("Pool is under 1 hour old — unproven, rug risk is highest here.")
    elif hours is not None and hours < 6:
        notes.append("Pool is only a few hours old — contract and holders unverified by time.")

    if pct > 200:
        notes.append("Up %s%% in 24h — vertical move, chasing here is high risk." % _fmt_num(pct))
    elif pct < -40:
        notes.append("Down %s%% in 24h — falling knife until it bases." % _fmt_num(abs(pct)))

    if liq > 0 and vol / liq > 10:
        notes.append("24h volume is >10x liquidity — possible wash trading or a one-off spike.")

    if tx == 0:
        notes.append("No trades in the last 24h — dead or frozen pool.")
    elif tx < 20:
        notes.append("Only %d trades in 24h — very little real interest." % tx)

    buys, sells = pool.get("buys_h24", 0), pool.get("sells_h24", 0)
    if sells > 0 and buys / max(sells, 1) < 0.3 and tx >= 50:
        notes.append("Sell pressure dominates (%d buys vs %d sells in 24h)." % (buys, sells))

    if not notes:
        notes.append("No major red flags from liquidity, age, momentum or activity.")
    return notes


def _fmt_usd(value):
    if value >= 1_000_000:
        return "%.1fM" % (value / 1_000_000)
    if value >= 1_000:
        return "%.1fK" % (value / 1_000)
    return "%.0f" % value


def _fmt_num(value):
    return "%.0f" % value


def score_pool(pool, now=None):
    """Return (score, components, notes) for one normalized pool."""
    hours = pool_age_hours(pool, now=now)
    components = {
        "liquidity": _log_score(pool.get("liquidity_usd", 0.0), 1_000, 1_000_000),
        "volume": _log_score(pool.get("volume_h24_usd", 0.0), 1_000, 5_000_000),
        "age": age_score(hours),
        "momentum": momentum_score(pool.get("price_change_h24_pct", 0.0)),
        "tx_count": _log_score(pool.get("tx_h24", 0), 10, 5_000),
    }
    total_weight = sum(WEIGHTS.values())
    score = sum(components[k] * WEIGHTS[k] for k in WEIGHTS) / total_weight
    return round(_clamp(score), 1), {k: round(v, 1) for k, v in components.items()}, risk_notes(pool, hours)


def rank_pools(pools, now=None):
    """Score every pool and return them best-first with score attached."""
    ranked = []
    for pool in pools:
        score, components, notes = score_pool(pool, now=now)
        entry = dict(pool)
        entry["radar_score"] = score
        entry["components"] = components
        entry["risk_notes"] = notes
        entry["age_hours"] = pool_age_hours(pool, now=now)
        ranked.append(entry)
    ranked.sort(key=lambda e: e["radar_score"], reverse=True)
    return ranked
