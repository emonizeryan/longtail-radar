#!/usr/bin/env python3
"""LongTail Radar — an AI agent that monitors Solana onchain activity via
the CoinGecko API and produces ranked token research reports.

Usage:
    python3 radar.py scan                 one-shot report (live API)
    python3 radar.py scan --demo          one-shot report (bundled sample data)
    python3 radar.py watch --interval 300 loop, appending reports to reports/

The CoinGecko API key is read from the COINGECKO_API_KEY environment
variable (see .env.example). Data by CoinGecko.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from coingecko import CoinGeckoClient, CoinGeckoError, extract_pools, fetch_solana_pools
from scoring import rank_pools

ATTRIBUTION = "Data by CoinGecko"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_REPORT_DIR = os.path.join(HERE, "reports")
SAMPLE_PATH = os.path.join(HERE, "sample_data.json")


def load_demo_pools():
    with open(SAMPLE_PATH, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    return extract_pools(payload, source="demo")


def collect_pools(demo=False):
    """Return (pools, mode, warnings). Never raises: on API failure in live
    mode it returns an empty list plus a clear warning (no traceback)."""
    if demo:
        return load_demo_pools(), "demo", []
    client = CoinGeckoClient()
    if not client.api_key:
        return [], "live", [
            "No COINGECKO_API_KEY set. Set it in your environment (see .env.example) "
            "or run with --demo to use the bundled sample data."
        ]
    try:
        pools, errors = fetch_solana_pools(client)
    except CoinGeckoError as exc:  # defensive: fetch already isolates per-call errors
        return [], "live", ["CoinGecko request failed: %s" % exc]
    warnings = []
    for source, message in errors.items():
        if "HTTP 429" in message:
            warnings.append("CoinGecko rate limit hit (429) on %s — backing off this cycle." % source)
        elif "HTTP 401" in message or "HTTP 403" in message:
            warnings.append("CoinGecko rejected the API key (401/403) on %s — check COINGECKO_API_KEY / COINGECKO_API_PLAN." % source)
        else:
            warnings.append("CoinGecko %s fetch failed: %s" % (source, message))
    if not pools and not warnings:
        warnings.append("CoinGecko returned no Solana pools this cycle.")
    return pools, "live", warnings


def _fmt_usd(value):
    if value >= 1_000_000:
        return "$%.2fM" % (value / 1_000_000)
    if value >= 1_000:
        return "$%.1fK" % (value / 1_000)
    return "$%.2f" % value


def _fmt_age(hours):
    if hours is None:
        return "unknown"
    if hours < 1:
        return "%dm" % int(hours * 60)
    if hours < 48:
        return "%.1fh" % hours
    return "%.0fd" % (hours / 24)


def render_markdown(ranked, mode, generated_at, top_n):
    lines = [
        "# LongTail Radar — Solana token research report",
        "",
        "- Generated: %s" % generated_at,
        "- Mode: %s" % mode,
        "- Pools scored: %d" % len(ranked),
        "- %s" % ATTRIBUTION,
        "",
        "Radar score (0-100) blends liquidity depth, 24h volume, pool age, "
        "price momentum and transaction count. Risk notes are heuristics, "
        "not financial advice — always verify contracts and holders yourself.",
        "",
    ]
    for idx, entry in enumerate(ranked[:top_n], start=1):
        lines.append("## #%d %s — score %.1f" % (idx, entry["name"], entry["radar_score"]))
        lines.append("")
        lines.append("- Pool: `%s`" % entry["address"])
        lines.append("- Price: $%.8g | Liquidity: %s | 24h volume: %s | 24h change: %+.1f%%" % (
            entry["price_usd"], _fmt_usd(entry["liquidity_usd"]),
            _fmt_usd(entry["volume_h24_usd"]), entry["price_change_h24_pct"]))
        lines.append("- Age: %s | Trades 24h: %d (buys %d / sells %d) | Source: %s" % (
            _fmt_age(entry.get("age_hours")), entry["tx_h24"],
            entry["buys_h24"], entry["sells_h24"], entry["source"]))
        comp = entry["components"]
        lines.append("- Components: liquidity %.0f, volume %.0f, age %.0f, momentum %.0f, tx %.0f" % (
            comp["liquidity"], comp["volume"], comp["age"], comp["momentum"], comp["tx_count"]))
        lines.append("- Risk notes:")
        for note in entry["risk_notes"]:
            lines.append("  - %s" % note)
        lines.append("")
    lines.append("---")
    lines.append(ATTRIBUTION)
    return "\n".join(lines) + "\n"


def run_scan(demo=False, top_n=10, report_dir=DEFAULT_REPORT_DIR, quiet=False):
    """One scan cycle: collect, rank, write markdown + JSON reports.
    Returns (ranked, report_paths, warnings)."""
    pools, mode, warnings = collect_pools(demo=demo)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    ranked = rank_pools(pools)
    report = {
        "generated_at": generated_at,
        "mode": mode,
        "attribution": ATTRIBUTION,
        "pools_scored": len(ranked),
        "warnings": warnings,
        "top": ranked[:top_n],
    }
    os.makedirs(report_dir, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    md_path = os.path.join(report_dir, "radar-%s.md" % stamp)
    json_path = os.path.join(report_dir, "radar-%s.json" % stamp)
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(render_markdown(ranked, mode, generated_at, top_n))
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)

    if not quiet:
        for warning in warnings:
            print("[radar] %s" % warning)
        print("[radar] %s scan complete — %d pools scored (%s)" % (mode, len(ranked), ATTRIBUTION))
        for idx, entry in enumerate(ranked[:top_n], start=1):
            print("%2d. %-14s score %5.1f | liq %9s | vol24h %9s | %+.1f%% | age %s" % (
                idx, entry["name"], entry["radar_score"],
                _fmt_usd(entry["liquidity_usd"]), _fmt_usd(entry["volume_h24_usd"]),
                entry["price_change_h24_pct"], _fmt_age(entry.get("age_hours"))))
        print("[radar] reports written: %s , %s" % (md_path, json_path))
    return ranked, (md_path, json_path), warnings


def run_watch(interval=300, demo=False, top_n=10, report_dir=DEFAULT_REPORT_DIR):
    print("[radar] watch mode: scanning every %ds (Ctrl-C to stop)" % interval)
    try:
        while True:
            run_scan(demo=demo, top_n=top_n, report_dir=report_dir)
            time.sleep(interval)
    except KeyboardInterrupt:
        print("[radar] stopped by user")
        return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="radar.py", description="LongTail Radar — Solana token research agent (Data by CoinGecko)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="one-shot ranked report")
    p_scan.add_argument("--demo", action="store_true", help="use bundled sample data instead of the live API")
    p_scan.add_argument("--top", type=int, default=10, help="how many pools to include in the report")
    p_scan.add_argument("--report-dir", default=DEFAULT_REPORT_DIR, help="directory for report files")

    p_watch = sub.add_parser("watch", help="loop forever, appending reports")
    p_watch.add_argument("--interval", type=int, default=300, help="seconds between scans")
    p_watch.add_argument("--demo", action="store_true", help="use bundled sample data instead of the live API")
    p_watch.add_argument("--top", type=int, default=10, help="how many pools to include in each report")
    p_watch.add_argument("--report-dir", default=DEFAULT_REPORT_DIR, help="directory for report files")

    args = parser.parse_args(argv)
    if args.command == "scan":
        ranked, _paths, warnings = run_scan(demo=args.demo, top_n=args.top, report_dir=args.report_dir)
        return 0 if ranked or not warnings else 1
    if args.command == "watch":
        return run_watch(interval=args.interval, demo=args.demo, top_n=args.top, report_dir=args.report_dir)
    return 2


if __name__ == "__main__":
    sys.exit(main())
