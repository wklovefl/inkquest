"""Procedural crime-scene backdrops (SVG, 1600x900)."""
from __future__ import annotations


TIMES = {
    "dusk": {"sky": ["#f2a76a", "#5c3a55"], "wall": "#3b2b24", "floor": "#241a16", "light": "#ffcf94", "dark": "#1c1410"},
    "night": {"sky": ["#0d1626", "#22334d"], "wall": "#232733", "floor": "#151920", "light": "#9fc0ff", "dark": "#0b0f16"},
    "dawn": {"sky": ["#f6cdb0", "#6d7fa8"], "wall": "#3a3030", "floor": "#231b1a", "light": "#ffd9c0", "dark": "#1a1414"},
    "day": {"sky": ["#bfd8e8", "#eef2f4"], "wall": "#4a4238", "floor": "#2a241d", "light": "#fff4d8", "dark": "#1e1a15"},
    "rain": {"sky": ["#2b3440", "#4c5a68"], "wall": "#2a2c33", "floor": "#171a20", "light": "#b8c6d8", "dark": "#101216"},
}
W, H = 1600, 900


def _defs(p: dict) -> str:
    return f'''<defs>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{p['sky'][0]}"/><stop offset="1" stop-color="{p['sky'][1]}"/></linearGradient>
  <linearGradient id="wall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{p['wall']}"/><stop offset="1" stop-color="{p['dark']}"/></linearGradient>
  <linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{p['floor']}"/><stop offset="1" stop-color="#0c0a08"/></linearGradient>
  <radialGradient id="lamp"><stop offset="0" stop-color="{p['light']}" stop-opacity=".95"/><stop offset="1" stop-color="{p['light']}" stop-opacity="0"/></radialGradient>
  <radialGradient id="vig" cx=".5" cy=".45" r=".8"><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".62"/></radialGradient>
</defs>'''


def _frame(p: dict) -> str:
    return (
        f'<rect width="{W}" height="900" fill="url(#wall)"/>'
        f'<rect y="0" width="{W}" height="560" fill="url(#wall)"/>'
        f'<path d="M0 560 L1600 560 L1600 900 L0 900 Z" fill="url(#floor)"/>'
        f'<path d="M0 560 L1600 560" stroke="{p["light"]}" stroke-opacity=".18" stroke-width="3"/>'
        + "".join(
            f'<path d="M{120 + i * 170} 560 L{40 + i * 210} 900" stroke="#000" stroke-opacity=".22" stroke-width="2"/>'
            for i in range(9)
        )
        + "".join(
            f'<path d="M0 {610 + i * 55} L1600 {610 + i * 55}" stroke="#000" stroke-opacity=".16" stroke-width="2"/>'
            for i in range(6)
        )
    )


def _dust(p: dict, seed: int) -> str:
    out = []
    for i in range(26):
        x = (seed * (i + 3) * 37) % 1600
        y = 90 + (seed * (i + 7) * 53) % 520
        r = 1 + (i % 3)
        out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{p["light"]}" opacity="{0.08 + (i % 4) * 0.04:.2f}"/>')
    return "".join(out)


def _study(p: dict, seed: int) -> str:
    out = [
        '<rect x="70" y="120" width="470" height="420" fill="#2b211a" stroke="#120d0a" stroke-width="6"/>'
        + "".join(
            f'<rect x="{86 + col * 74}" y="{150 + row * 78}" width="62" height="64" fill="#3b2c21"/>'
            for col in range(6) for row in range(4)
        )
        + "".join(
            f'<rect x="{92 + col * 74}" y="{158 + row * 78}" width="10" height="48" fill="{["#6b5427", "#4a3a30", "#7a5238"][(col + row) % 3]}"/>'
            for col in range(6) for row in range(4)
        ),
        '<rect x="1080" y="110" width="380" height="400" fill="#101820" stroke="#0a0c10" stroke-width="6"/>',
        '<rect x="1094" y="124" width="352" height="372" fill="url(#sky)" opacity=".55"/>',
        '<path d="M1280 124 L1280 496 M1094 310 L1446 310" stroke="#0a0c10" stroke-width="8"/>',
        '<rect x="880" y="470" width="420" height="26" rx="4" fill="#3a2a1e" stroke="#120d0a" stroke-width="4"/>',
        '<rect x="900" y="496" width="20" height="120" fill="#2b1f16"/><rect x="1260" y="496" width="20" height="120" fill="#2b1f16"/>',
        '<ellipse cx="1090" cy="452" rx="150" ry="70" fill="url(#lamp)" opacity=".55"/>',
        '<path d="M1060 470 L1060 410 Q1090 380 1120 410 L1120 470 Z" fill="#c9a45c" opacity=".9"/>',
        '<circle cx="1090" cy="404" r="10" fill="#ffe9b8"/>',
        '<rect x="180" y="470" width="520" height="30" rx="4" fill="#4a3524" stroke="#120d0a" stroke-width="4"/>',
        '<rect x="220" y="500" width="26" height="130" fill="#2f2318"/><rect x="640" y="500" width="26" height="130" fill="#2f2318"/>',
        '<path d="M300 470 L300 430 Q340 418 380 430 L380 470 Z" fill="#2b1f16"/>',
        '<path d="M250 470 L250 440 L290 452 L290 470 Z" fill="#2b1f16" opacity=".8"/>',
        '<rect x="60" y="300" width="150" height="260" fill="#241a14" stroke="#0e0a08" stroke-width="5"/>',
        f'<path d="M135 500 C110 450 112 400 135 360 C158 400 160 450 135 500 Z" fill="{p["light"]}" opacity=".55"/>',
        '<path d="M135 500 C120 462 122 424 135 396 C148 424 150 462 135 500 Z" fill="#ffb46a" opacity=".8"/>',
        '<rect x="760" y="520" width="240" height="16" fill="#d8cfc0" opacity=".18" transform="rotate(-8 880 528)"/>',
        '<rect x="980" y="560" width="200" height="14" fill="#d8cfc0" opacity=".12" transform="rotate(6 1080 567)"/>',
    ]
    return "".join(out)


def _hall(p: dict, seed: int) -> str:
    out = [
        '<path d="M180 560 L1420 560 L1120 780 L480 780 Z" fill="#3a2a1e" stroke="#120d0a" stroke-width="5"/>',
        '<path d="M240 560 L1360 560 L1080 700 L520 700 Z" fill="#4a3524" opacity=".9"/>'
        + "".join(
            f'<rect x="{260 + i * 220}" y="470" width="90" height="90" rx="8" fill="#2f2318"/>'
            for i in range(6)
        ),
        '<rect x="700" y="60" width="200" height="24" fill="#2b1f16"/>',
        '<path d="M780 84 L780 170 M820 84 L820 170" stroke="#2b1f16" stroke-width="6"/>',
        '<circle cx="800" cy="190" r="58" fill="url(#lamp)" opacity=".7"/>'
        + "".join(
            f'<rect x="{760 + i * 28}" y="150" width="8" height="34" fill="#e8dcc0"/><circle cx="{764 + i * 28}" cy="146" r="5" fill="#ffd28a"/>'
            for i in range(4)
        ),
        '<rect x="150" y="120" width="260" height="300" fill="#101820" stroke="#0a0c10" stroke-width="6"/>',
        '<rect x="1190" y="120" width="260" height="300" fill="#101820" stroke="#0a0c10" stroke-width="6"/>',
        '<rect x="164" y="134" width="232" height="272" fill="url(#sky)" opacity=".5"/>',
        '<rect x="1204" y="134" width="232" height="272" fill="url(#sky)" opacity=".5"/>',
        '<path d="M280 134 L280 406 M1340 134 L1340 406" stroke="#0a0c10" stroke-width="7"/>',
        '<path d="M300 760 L1300 760 L1180 900 L420 900 Z" fill="#5a2f2f" opacity=".45"/>',
        '<path d="M245 578 L1355 578 L1120 704 L520 704 Z" fill="#6b4a34" opacity=".95"/>',
        '<path d="M560 592 L1040 592 L968 688 L648 688 Z" fill="#7a3b36" opacity=".8"/>'
        + "".join(
            f'<rect x="{600 + i * 120}" y="556" width="10" height="26" fill="#e8dcc0"/>'
            f'<circle cx="{605 + i * 120}" cy="552" r="5" fill="#ffd28a"/>'
            for i in range(4)
        ),
        '<rect x="660" y="600" width="280" height="16" fill="#d8cfc0" opacity=".16"/>',
    ]
    return "".join(out)


def _lighthouse(p: dict, seed: int) -> str:
    out = [
        '<rect x="0" y="420" width="1600" height="140" fill="#0f1a22" opacity=".85"/>',
        '<path d="M0 470 Q400 430 800 470 T1600 470 L1600 900 L0 900 Z" fill="#0a141a" opacity=".8"/>',
        '<circle cx="800" cy="300" r="250" fill="none" stroke="#2b2f38" stroke-width="18"/>'
        + "".join(
            f'<path d="M800 50 L{800 + 250 * __import__("math").cos(i * 3.14159 / 6):.0f} {300 + 250 * __import__("math").sin(i * 3.14159 / 6):.0f}" stroke="#2b2f38" stroke-width="10"/>'
            for i in range(12)
        ),
        '<circle cx="800" cy="300" r="110" fill="url(#lamp)" opacity=".85"/>',
        '<rect x="760" y="250" width="80" height="110" rx="8" fill="#c9a45c" opacity=".9"/>',
        '<circle cx="800" cy="300" r="42" fill="#ffe9b8"/>',
        f'<path d="M800 300 L1600 120 L1600 300 Z" fill="{p["light"]}" opacity=".18"/>',
        f'<path d="M800 300 L0 120 L0 300 Z" fill="{p["light"]}" opacity=".14"/>',
        '<path d="M380 900 C420 720 470 640 560 600" fill="none" stroke="#2b2f38" stroke-width="16"/>',
        '<path d="M560 600 C650 560 700 520 760 470" fill="none" stroke="#2b2f38" stroke-width="16"/>',
    ]
    return "".join(out)


def _warehouse(p: dict, seed: int) -> str:
    out = [
        '<rect x="120" y="150" width="520" height="410" fill="#1a2028" stroke="#0a0c10" stroke-width="6"/>',
        '<rect x="140" y="170" width="480" height="370" fill="url(#sky)" opacity=".35"/>',
        '<path d="M380 170 L380 540" stroke="#0a0c10" stroke-width="8"/>'
        + "".join(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#3a2a1e" stroke="#120d0a" stroke-width="4"/>'
            for x, y, w, h in ((980, 470, 210, 160), (1190, 500, 150, 130), (1010, 350, 160, 120), (1200, 380, 130, 120))
        ),
        '<path d="M1180 80 L1180 330" stroke="#6b6f78" stroke-width="6"/>',
        '<path d="M1180 330 L1150 380 L1210 380 Z" fill="none" stroke="#6b6f78" stroke-width="8"/>',
        '<circle cx="1180" cy="392" r="12" fill="none" stroke="#6b6f78" stroke-width="6"/>',
        '<rect x="1360" y="520" width="130" height="26" fill="#2f2318"/>',
        f'<path d="M560 700 Q700 680 820 710 Q960 740 1120 708" stroke="{p["light"]}" stroke-opacity=".18" stroke-width="26" fill="none"/>',
    ]
    return "".join(out)


def _office(p: dict, seed: int) -> str:
    out = [
        '<rect x="980" y="110" width="500" height="420" fill="#101820" stroke="#0a0c10" stroke-width="6"/>',
        '<rect x="996" y="126" width="468" height="388" fill="url(#sky)" opacity=".65"/>'
        + "".join(
            f'<path d="M{1000 + i * 60} 126 L{960 + i * 60} 514" stroke="#cfe0f0" stroke-opacity=".18" stroke-width="3"/>'
            for i in range(8)
        ),
        '<rect x="150" y="470" width="620" height="28" rx="4" fill="#3a2a1e" stroke="#120d0a" stroke-width="4"/>',
        '<rect x="190" y="498" width="22" height="150" fill="#2b1f16"/><rect x="700" y="498" width="22" height="150" fill="#2b1f16"/>',
        '<rect x="300" y="410" width="150" height="60" rx="4" fill="#232833" stroke="#0a0c10" stroke-width="3"/>'
        + "".join(
            f'<circle cx="{320 + i * 22}" cy="440" r="6" fill="#8a8f96"/>' for i in range(6)
        ),
        '<rect x="520" y="420" width="120" height="50" fill="#d8cfc0" opacity=".22" transform="rotate(-6 580 445)"/>',
        '<ellipse cx="840" cy="440" rx="120" ry="60" fill="url(#lamp)" opacity=".5"/>',
        '<path d="M820 470 L820 430 Q850 410 880 430 L880 470 Z" fill="#c9a45c"/>',
        '<rect x="60" y="200" width="60" height="330" fill="#241a14"/>',
        '<path d="M60 260 L120 240 M60 300 L120 280" stroke="#120d0a" stroke-width="6"/>',
    ]
    return "".join(out)


ROOMS = {"study": _study, "hall": _hall, "lighthouse": _lighthouse, "warehouse": _warehouse, "office": _office}


def render_scene(*, scene: str, time_of_day: str, title: str = "", act_idx: int = 1, seed: int = 0) -> str:
    p = TIMES.get(time_of_day or "night", TIMES["night"])
    room = ROOMS.get(scene or "study", _study)
    rain = time_of_day == "rain" or (time_of_day == "night" and seed % 3 == 0)
    rain_svg = ""
    if rain:
        rain_svg = "".join(
            f'<path d="M{60 + i * 90} 120 L{20 + i * 90} 520" stroke="#cfe0f0" stroke-opacity=".12" stroke-width="2"/>' for i in range(18)
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" height="100%" preserveAspectRatio="xMidYMid slice">
{_defs(p)}
{_frame(p)}
{room(p, seed)}
{rain_svg}
{_dust(p, seed + act_idx)}
<rect width="{W}" height="{H}" fill="url(#vig)"/>
</svg>'''