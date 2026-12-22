import html
import json
import re
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

MESSAGES = [
    "Hi, I'm Geon.",
    "I study at The Catholic University of Korea in Bucheon,\nwhere it's supposed to be {temp}° C and {emoji} today.",
    "Alongside my studies, I work at Quorate.",
    "Thanks for stopping by. Have a great {weekday}! 👋",
]
LATITUDE = 37.4866
LONGITUDE = 126.8019
UTC_OFFSET_HOURS = 9
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
OUTPUT = "chat.svg"

WIDTH = 560
FONT_SIZE = 17
LINE_HEIGHT = 24
PAD_X = 16
PAD_Y = 10
GAP = 6
RADIUS = 20
MARGIN = 2
TYPING_SECONDS = 1.2
STEP_SECONDS = 2

FONT_FAMILY = (
    '-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, '
    'sans-serif, "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji"'
)
ASCII_WIDTHS = [
    272, 279, 363, 599, 563, 830, 710, 203, 332, 334, 421, 624, 235, 343, 258, 367,
    563, 563, 563, 563, 563, 563, 563, 563, 563, 563, 251, 240, 604, 618, 609, 502,
    975, 668, 634, 677, 707, 592, 562, 729, 729, 277, 479, 637, 532, 885, 742, 755,
    632, 755, 658, 609, 589, 700, 654, 940, 640, 619, 605, 287, 363, 287, 534, 484,
    309, 547, 580, 505, 581, 547, 319, 580, 569, 241, 239, 511, 241, 874, 569, 582,
    580, 583, 347, 490, 321, 569, 498, 747, 495, 495, 492, 331, 253, 331, 662,
]
EXTRA_WIDTHS = {"°": 400, "’": 230, "‘": 230, "“": 360, "”": 360, "–": 550, "—": 950, "…": 800, "·": 270}
URL = re.compile(r"https?://\S+")


def char_width(ch):
    code = ord(ch)
    if 32 <= code < 127:
        return ASCII_WIDTHS[code - 32]
    if ch in EXTRA_WIDTHS:
        return EXTRA_WIDTHS[ch]
    if unicodedata.category(ch) in ("Mn", "Me", "Cf") or 0x1F3FB <= code <= 0x1F3FF:
        return 0
    if 0x1F000 <= code <= 0x1FAFF or 0x2190 <= code <= 0x2BFF:
        return 1250
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 920
    base = ord(unicodedata.normalize("NFD", ch)[0])
    return ASCII_WIDTHS[base - 32] if 32 <= base < 127 else 560


def text_width(text):
    return sum(map(char_width, text)) * FONT_SIZE / 1000


def greedy_wrap(text, limit):
    lines, line = [], ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if line and text_width(candidate) > limit:
            lines.append(line)
            line = word
        else:
            line = candidate
    return lines + [line]


def wrap(text, limit):
    count = len(greedy_wrap(text, limit))
    while limit > 8 and len(greedy_wrap(text, limit - 8)) == count:
        limit -= 8
    return greedy_wrap(text, limit)


def split_runs(line):
    runs, pos = [], 0
    for match in URL.finditer(line):
        runs += [(line[pos:match.start()].strip(), False), (match.group(), True)]
        pos = match.end()
    runs.append((line[pos:].strip(), False))
    return [run for run in runs if run[0]]


def build(messages):
    limit = WIDTH - 2 * MARGIN - 2 * PAD_X
    space = text_width(" ")
    single = LINE_HEIGHT + 2 * PAD_Y
    baseline = PAD_Y + round(LINE_HEIGHT / 2 + FONT_SIZE * 0.35)
    rows, delays, y = [], [], MARGIN

    for i, message in enumerate(m for m in messages if m.strip()):
        lines = [line for part in message.split("\n") for line in wrap(part, limit)]
        texts, bubble_width = [], 0
        for j, line in enumerate(lines):
            runs = split_runs(line)
            total = sum(text_width(text) for text, _ in runs) + space * max(len(runs) - 1, 0)
            scale = min(1, limit / total) if total else 1
            squeeze = ' lengthAdjust="spacingAndGlyphs"' if scale < 1 else ""
            x = PAD_X
            for text, is_link in runs:
                width = text_width(text) * scale
                link = ' class="l"' if is_link else ""
                texts.append(
                    f'<text x="{x:.1f}" y="{baseline + j * LINE_HEIGHT}" '
                    f'textLength="{width:.1f}"{squeeze}{link}>{html.escape(text, quote=False)}</text>'
                )
                x += width + space * scale
            bubble_width = max(bubble_width, total * scale)

        height = len(lines) * LINE_HEIGHT + 2 * PAD_Y
        mid = single / 2
        rows.append(
            f'  <g transform="translate({MARGIN} {y})">\n'
            f'    <g class="t t{i}">\n'
            f'      <rect class="b" width="68" height="{single}" rx="{mid:g}"/>\n'
            f'      <circle class="d" cx="22" cy="{mid:g}" r="4"/>\n'
            f'      <circle class="d d2" cx="34" cy="{mid:g}" r="4"/>\n'
            f'      <circle class="d d3" cx="46" cy="{mid:g}" r="4"/>\n'
            f"    </g>\n"
            f'    <g class="m m{i}">\n'
            f'      <rect class="b" width="{bubble_width + 2 * PAD_X:.1f}" height="{height}" rx="{RADIUS}"/>\n'
            + "".join(f"      {text}\n" for text in texts)
            + "    </g>\n"
            "  </g>\n"
        )
        start = i * STEP_SECONDS
        delays.append(
            f"    .t{i} {{ animation-delay: {start:g}s; }} "
            f".m{i} {{ animation-delay: {start + TYPING_SECONDS + 0.1:g}s; }}\n"
        )
        y += height + GAP

    total_height = max(y - GAP, 0) + MARGIN
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{total_height}" '
        f'viewBox="0 0 {WIDTH} {total_height}" fill="none">\n'
        "  <style>\n"
        f"    text {{ font-family: {FONT_FAMILY}; font-size: {FONT_SIZE}px; fill: #1f2328; }}\n"
        "    .b { fill: #eceef1; }\n"
        "    .l { fill: #0969da; }\n"
        "    .d { fill: #8b949e; animation: blink 1s ease-in-out infinite; }\n"
        "    .d2 { animation-delay: 0.2s; }\n"
        "    .d3 { animation-delay: 0.4s; }\n"
        f"    .t {{ opacity: 0; animation: typing {TYPING_SECONDS:g}s both; }}\n"
        "    .m { animation: pop 0.25s ease-out both; }\n"
        + "".join(delays)
        + "    @keyframes typing { 0%, 100% { opacity: 0; } 20%, 85% { opacity: 1; } }\n"
        "    @keyframes pop { from { opacity: 0; transform: translateY(6px); } }\n"
        "    @keyframes blink { 0%, 100% { opacity: 0.35; } 50% { opacity: 1; } }\n"
        "    @media (prefers-color-scheme: dark) {\n"
        "      text { fill: #e6edf3; }\n"
        "      .b { fill: #30363d; }\n"
        "      .l { fill: #4493f8; }\n"
        "    }\n"
        "  </style>\n" + "".join(rows) + "</svg>\n"
    )


def weather():
    request = urllib.request.Request(
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={LATITUDE}&longitude={LONGITUDE}"
        "&daily=temperature_2m_max,weather_code&timezone=auto&forecast_days=1",
        headers={"User-Agent": "profile-readme-chat"},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                daily = json.load(response)["daily"]
            return round(daily["temperature_2m_max"][0]), int(daily["weather_code"][0])
        except OSError:
            if attempt == 2:
                raise
            time.sleep(10)


def weather_emoji(code):
    table = (
        (0, "☀️"), (1, "🌤️"), (2, "⛅"), (3, "☁️"), (48, "🌫️"), (57, "🌦️"),
        (67, "🌧️"), (77, "❄️"), (82, "🌧️"), (86, "🌨️"), (99, "⛈️"),
    )
    return next((emoji for limit, emoji in table if code <= limit), "🌡️")


def main():
    now = datetime.now(timezone(timedelta(hours=UTC_OFFSET_HOURS)))
    values = {"{weekday}": WEEKDAYS[now.weekday()]}
    if any("{temp}" in message or "{emoji}" in message for message in MESSAGES):
        temp, code = weather()
        values.update({"{temp}": str(temp), "{emoji}": weather_emoji(code)})
    messages = MESSAGES
    for key, value in values.items():
        messages = [message.replace(key, value) for message in messages]
    Path(__file__).with_name(OUTPUT).write_text(build(messages), encoding="utf-8")


if __name__ == "__main__":
    main()
