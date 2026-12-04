"""CoinGecko API client for LongTail Radar.

Thin stdlib-only wrapper around the CoinGecko Onchain API endpoints for
Solana pools. The API key is read from the COINGECKO_API_KEY environment
variable and is never hardcoded. Set COINGECKO_API_PLAN=pro to use the
pro host and header; anything else uses the demo host/header.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request

DEMO_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"
USER_AGENT = "LongTailRadar/1.0 (+https://www.coingecko.com)"


class CoinGeckoError(Exception):
    """Raised for any non-200 response or transport failure."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class CoinGeckoClient:
    def __init__(self, api_key=None, plan=None, timeout=20):
        self.api_key = api_key if api_key is not None else os.environ.get("COINGECKO_API_KEY", "")
        self.plan = (plan or os.environ.get("COINGECKO_API_PLAN", "demo")).lower()
        self.timeout = timeout
        if self.plan == "pro":
            self.base_url = PRO_BASE
            self.key_header = "x-cg-pro-api-key"
        else:
            self.base_url = DEMO_BASE
            self.key_header = "x-cg-demo-api-key"

    # -- transport ---------------------------------------------------------
    def _get(self, path, params=None):
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        if self.api_key:
            req.add_header(self.key_header, self.api_key)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            raise CoinGeckoError("HTTP %s from CoinGecko: %s" % (exc.code, body), status=exc.code)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise CoinGeckoError("network error talking to CoinGecko: %s" % exc)
        except (ValueError, UnicodeDecodeError) as exc:
            raise CoinGeckoError("unparseable response from CoinGecko: %s" % exc)

    # -- onchain endpoints -------------------------------------------------
    def trending_pools(self, network="solana"):
        """GET /onchain/networks/{network}/trending_pools"""
        return self._get("/onchain/networks/%s/trending_pools" % network)

    def new_pools(self, network="solana", page=1):
        """GET /onchain/networks/{network}/new_pools"""
        return self._get("/onchain/networks/%s/new_pools" % network, {"page": page})

    def top_pools(self, network="solana", page=1, sort="h24_volume_usd_desc"):
        """GET /onchain/networks/{network}/pools (sorted by 24h volume)."""
        return self._get("/onchain/networks/%s/pools" % network, {"page": page, "sort": sort})


# -- normalization ---------------------------------------------------------

def _to_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_pool(raw, source=""):
    """Convert one raw CoinGecko onchain pool object into the flat schema
    the scorer and reporter use. Missing fields degrade to safe defaults."""
    attrs = raw.get("attributes", {}) if isinstance(raw, dict) else {}
    rels = raw.get("relationships", {}) if isinstance(raw, dict) else {}
    volume = attrs.get("volume_usd") or {}
    change = attrs.get("price_change_percentage") or {}
    txns = (attrs.get("transactions") or {}).get("h24") or {}
    buys = int(_to_float(txns.get("buys")))
    sells = int(_to_float(txns.get("sells")))

    def rel_id(name):
        node = rels.get(name) or {}
        data = node.get("data") or {}
        return data.get("id", "")

    return {
        "id": raw.get("id", ""),
        "name": attrs.get("name", "unknown"),
        "address": attrs.get("address", ""),
        "base_token_id": rel_id("base_token"),
        "quote_token_id": rel_id("quote_token"),
        "dex_id": rel_id("dex"),
        "price_usd": _to_float(attrs.get("base_token_price_usd")),
        "liquidity_usd": _to_float(attrs.get("reserve_in_usd")),
        "volume_h24_usd": _to_float(volume.get("h24")),
        "price_change_h24_pct": _to_float(change.get("h24")),
        "tx_h24": buys + sells,
        "buys_h24": buys,
        "sells_h24": sells,
        "pool_created_at": attrs.get("pool_created_at", ""),
        "fdv_usd": _to_float(attrs.get("fdv_usd")),
        "market_cap_usd": _to_float(attrs.get("market_cap_usd")),
        "source": source,
    }


def extract_pools(payload, source=""):
    """Pull the normalized pool list out of a CoinGecko response payload."""
    data = (payload or {}).get("data") or []
    return [normalize_pool(item, source=source) for item in data if isinstance(item, dict)]


def fetch_solana_pools(client):
    """Fetch trending + new + top-volume Solana pools, deduped by address.
    Returns (pools, errors) where errors maps source name -> message so the
    caller can degrade gracefully instead of crashing."""
    pools_by_addr = {}
    errors = {}
    calls = [
        ("trending", lambda: client.trending_pools("solana")),
        ("new", lambda: client.new_pools("solana")),
        ("top_volume", lambda: client.top_pools("solana")),
    ]
    for source, call in calls:
        try:
            for pool in extract_pools(call(), source=source):
                key = pool["address"] or pool["id"]
                if key and key not in pools_by_addr:
                    pools_by_addr[key] = pool
                elif key:
                    existing = pools_by_addr[key]
                    if source not in existing["source"].split("+"):
                        existing["source"] = existing["source"] + "+" + source
        except CoinGeckoError as exc:
            errors[source] = str(exc)
    return list(pools_by_addr.values()), errors
