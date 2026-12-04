#!/usr/bin/env python3
"""Build the LongTail Radar demo video (<=3 min): rendered scenes + TTS
narration + soft music bed. Run from ~/workspace/longtail-radar/."""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FRAMES = os.path.join(HERE, "frames")
os.makedirs(FRAMES, exist_ok=True)

W, H = 1280, 720
BG = (10, 14, 24)
PANEL = (18, 24, 38)
ACCENT = (0, 220, 180)
TEXT = (230, 238, 248)
DIM = (140, 155, 175)
WARN = (255, 180, 60)
GOOD = (90, 230, 140)

MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANSB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def base():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # radar rings, top-right
    cx, cy = W - 180, 150
    for r in (40, 80, 120, 160):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(0, 90, 80), width=2)
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=ACCENT)
    return img, d


def footer(d, txt="Data by CoinGecko"):
    d.text((48, H - 44), txt, font=font(MONO, 20), fill=DIM)


def scene_title(path):
    img, d = base()
    d.text((80, 250), "LongTail Radar", font=font(SANSB, 84), fill=TEXT)
    d.text((84, 356), "An AI agent for Solana onchain research", font=font(SANS, 34), fill=ACCENT)
    d.text((84, 420), "CoinGecko x Superteam  ·  AI Agents track", font=font(SANS, 26), fill=DIM)
    footer(d)
    img.save(path)


def scene_terminal(path, lines):
    img, d = base()
    d.rounded_rectangle([60, 70, W - 60, H - 90], radius=14, fill=PANEL, outline=(40, 55, 80), width=2)
    d.ellipse([86, 92, 102, 108], fill=(255, 95, 86))
    d.ellipse([112, 92, 128, 108], fill=(255, 189, 46))
    d.ellipse([138, 92, 154, 108], fill=(39, 201, 63))
    d.text((170, 90), "longtail-radar — live scan", font=font(MONO, 20), fill=DIM)
    y = 140
    for i, (txt, col) in enumerate(lines):
        d.text((88, y), txt, font=font(MONO, 21), fill=col)
        y += 30
    footer(d)
    img.save(path)


def bar(d, x, y, w, pct, col):
    d.rounded_rectangle([x, y, x + w, y + 22], radius=6, fill=(30, 40, 58))
    d.rounded_rectangle([x, y, x + int(w * pct / 100), y + 22], radius=6, fill=col)


def scene_score(path):
    img, d = base()
    d.text((80, 90), "Radar score 0–100", font=font(SANSB, 48), fill=TEXT)
    d.text((84, 152), "#1  STONK / SOL — 87.1", font=font(SANS, 34), fill=ACCENT)
    rows = [("Liquidity", 91), ("24h volume", 100), ("Pool age", 55),
            ("Momentum", 78), ("Transactions", 100)]
    y = 230
    for name, pct in rows:
        d.text((84, y), name, font=font(SANS, 26), fill=TEXT)
        bar(d, 360, y + 2, 560, pct, ACCENT)
        d.text((940, y), str(pct), font=font(MONO, 26), fill=TEXT)
        y += 56
    d.text((84, y + 16), "liq $522.4K · vol24h $10.39M · +15.1% · age 113d · 112,305 trades",
           font=font(MONO, 24), fill=DIM)
    footer(d)
    img.save(path)


def scene_risk(path):
    img, d = base()
    d.text((80, 90), "Plain-English risk notes", font=font(SANSB, 48), fill=TEXT)
    d.rounded_rectangle([70, 180, W - 70, 330], radius=12, fill=PANEL, outline=WARN, width=2)
    d.text((100, 205), "STONK / SOL — 87.1", font=font(SANSB, 30), fill=WARN)
    d.text((100, 252), "24h volume is >10x liquidity — possible wash", font=font(SANS, 28), fill=TEXT)
    d.text((100, 290), "trading or a one-off spike.", font=font(SANS, 28), fill=TEXT)
    d.rounded_rectangle([70, 370, W - 70, 520], radius=12, fill=PANEL, outline=GOOD, width=2)
    d.text((100, 395), "USELESS / SOL — 84.9", font=font(SANSB, 30), fill=GOOD)
    d.text((100, 442), "No major red flags from liquidity, age,", font=font(SANS, 28), fill=TEXT)
    d.text((100, 480), "momentum or activity.", font=font(SANS, 28), fill=TEXT)
    d.text((84, 560), "Heuristics, not financial advice — verify contracts yourself.",
           font=font(MONO, 22), fill=DIM)
    footer(d)
    img.save(path)


def scene_report(path):
    img, d = base()
    d.text((80, 80), "Research report, every scan", font=font(SANSB, 46), fill=TEXT)
    lines = [
        "# LongTail Radar — Solana token research report",
        "- Mode: live · Pools scored: 60 · Data by CoinGecko",
        "",
        "## #1 STONK / SOL — score 87.1",
        "- Pool: zxTpi4BtaWX3mgdAPoezkMD1hxx8CdeCfrqXMWvSCLX",
        "- Price $0.0535 · Liquidity $522.4K · Volume $10.39M",
        "- Components: liq 91, vol 100, age 55, mom 78, tx 100",
        "",
        "## #2 ANT / USDC — score 85.5",
        "## #3 USELESS / SOL — score 84.9",
        "## #4 SOL / USDC — score 83.7",
        "",
        "Markdown + JSON, ready to verify onchain.",
    ]
    y = 170
    for ln in lines:
        col = ACCENT if ln.startswith("#") else TEXT
        d.text((84, y), ln, font=font(MONO, 23), fill=col)
        y += 34
    footer(d)
    img.save(path)


def scene_close(path):
    img, d = base()
    d.text((80, 130), "Built for the long tail", font=font(SANSB, 56), fill=TEXT)
    bullets = [
        "Live CoinGecko onchain endpoints: trending, new, top-volume pools",
        "Watch mode: continuous monitoring, reports appended automatically",
        "Stdlib-only Python · 9/9 tests passing · demo mode offline",
        "One API key in .env — never committed, never shared",
    ]
    y = 250
    for b in bullets:
        d.text((84, y), "▸", font=font(SANS, 28), fill=ACCENT)
        d.text((124, y), b, font=font(SANS, 27), fill=TEXT)
        y += 62
    d.text((84, y + 30), "LongTail Radar — Data by CoinGecko", font=font(SANSB, 30), fill=ACCENT)
    footer(d)
    img.save(path)


NARRATION = [
    ("title", "LongTail Radar. An AI agent that watches Solana's long tail, powered by CoinGecko onchain data."),
    ("terminal", "One command runs a live scan. The agent pulls trending pools, brand new pools, and the highest volume pools on Solana from the CoinGecko API, and scores sixty pools in seconds."),
    ("score", "Every pool gets a radar score from zero to one hundred, blending liquidity depth, twenty-four hour volume, pool age, price momentum, and transaction activity. STONK leads today at eighty-seven point one."),
    ("risk", "Scores are only half the story. The agent attaches plain English risk notes, like flagging when volume runs ten times liquidity, a classic wash trading signal."),
    ("report", "Each scan writes a full research report with pool addresses, score components, and trade breakdowns, ready to verify onchain."),
    ("close", "LongTail Radar runs in watch mode for continuous monitoring, ships with a full test suite, and needs only a CoinGecko API key. Data by CoinGecko."),
]


def run(cmd):
    print("+", " ".join(cmd[:6]), "...")
    subprocess.run(cmd, check=True)


def duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", path],
        capture_output=True, text=True, check=True)
    return float(json.loads(out.stdout)["format"]["duration"])


def main():
    scan_lines = [
        ("$ python3 radar.py scan", ACCENT),
        ("[radar] live scan complete — 60 pools scored (Data by CoinGecko)", TEXT),
        (" 1. STONK / SOL    score  87.1 | liq   $522.4K | vol24h   $10.39M | +15.1%", TEXT),
        (" 2. ANT / USDC     score  85.5 | liq   $255.3K | vol24h   $24.41M | +8.4%", TEXT),
        (" 3. USELESS / SOL  score  84.9 | liq    $2.54M | vol24h    $2.12M | +4.1%", TEXT),
        (" 4. SOL / USDC     score  83.7 | liq   $17.00M | vol24h  $113.41M | -11.0%", TEXT),
        (" 5. SOL / USDC     score  83.7 | liq    $5.20M | vol24h   $25.51M | -11.0%", TEXT),
        (" 6. cbBTC / USDC   score  83.6 | liq    $3.22M | vol24h   $19.70M | -11.4%", TEXT),
        (" 7. TRUMP / USDC   score  83.1 | liq    $3.49M | vol24h    $2.86M | -2.6%", TEXT),
        (" 8. JOB / SOL      score  83.0 | liq   $261.4K | vol24h    $1.48M | +44.9%", TEXT),
        (" 9. STONK / USDC   score  80.3 | liq   $110.7K | vol24h    $6.91M | +14.8%", TEXT),
        ("10. TROLL / SOL    score  78.8 | liq    $1.69M | vol24h    $1.18M | -11.5%", TEXT),
        ("[radar] reports written: reports/radar-20261203-113114.md + .json", DIM),
    ]
    makers = {
        "title": lambda p: scene_title(p),
        "terminal": lambda p: scene_terminal(p, scan_lines),
        "score": scene_score,
        "risk": scene_risk,
        "report": scene_report,
        "close": scene_close,
    }
    segments = []
    for name, text in NARRATION:
        png = os.path.join(FRAMES, f"{name}.png")
        makers[name](png)
        mp3 = os.path.join(FRAMES, f"{name}.mp3")
        run(["/opt/hatch/bin/tts", "speak", "--text", text, "--language", "en",
             "--output", mp3])
        dur = duration(mp3) + 0.7
        seg = os.path.join(FRAMES, f"{name}.mp4")
        run(["ffmpeg", "-y", "-loop", "1", "-i", png, "-i", mp3,
             "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac",
             "-pix_fmt", "yuv420p", "-r", "30", "-t", f"{dur:.2f}", seg])
        segments.append(seg)
        print(f"segment {name}: {dur:.1f}s")

    listfile = os.path.join(FRAMES, "list.txt")
    with open(listfile, "w") as fh:
        for s in segments:
            fh.write(f"file '{s}'\n")
    joined = os.path.join(FRAMES, "joined.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile,
         "-c", "copy", joined])

    total = duration(joined)
    music = os.path.join(FRAMES, "music.wav")
    # soft pad: A2 + E3 + A3 sines, slow tremolo, very quiet
    run(["ffmpeg", "-y",
         "-f", "lavfi", "-i", "sine=frequency=110:sample_rate=44100",
         "-f", "lavfi", "-i", "sine=frequency=164.81:sample_rate=44100",
         "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=44100",
         "-filter_complex",
         "[0][1][2]amix=inputs=3:duration=longest,tremolo=f=0.15:d=0.6,volume=0.05",
         "-t", f"{total:.2f}", music])

    out = os.path.join(HERE, "longtail-radar-demo.mp4")
    run(["ffmpeg", "-y", "-i", joined, "-i", music,
         "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=2[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
         "-shortest", out])
    print(f"DONE {out} duration={duration(out):.1f}s")


if __name__ == "__main__":
    main()
