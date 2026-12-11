"""Deterministic anime-style character portrait (SVG, bust)."""
from __future__ import annotations

from html import escape


from .attributes import SKIN, Look, parse_look

W, H = 420, 560
LINE = "#241c16"
CX, CY, RX, RY = 210, 200, 64, 74
EYE_COLORS = ["#6b4a2f", "#4a5a6b", "#5a4a3f", "#4f5f52", "#5b5170", "#6b5a2f"]


def _hair_back(look: Look) -> str:
    hair = look.hair_color
    if look.hair_style == "bald":
        return ""
    parts = [
        f'<path d="M136 214 C136 132 168 98 210 98 C252 98 284 132 284 214 '
        f'C284 258 272 288 252 300 L168 300 C148 288 136 258 136 214 Z" fill="{hair}"/>'
    ]
    style = look.hair_style
    if style in ("short", "buzz"):
        parts[0] = (
            f'<path d="M146 210 C146 140 176 108 210 108 C244 108 274 140 274 210 '
            f'C274 234 266 252 254 260 L166 260 C154 252 146 234 146 210 Z" fill="{hair}"/>'
        )
    if style == "long":
        parts.append(f'<path d="M140 240 C130 330 136 410 146 456 L184 456 C172 386 170 310 176 244 Z" fill="{hair}"/>')
        parts.append(f'<path d="M280 240 C290 330 284 410 274 456 L236 456 C248 386 250 310 244 244 Z" fill="{hair}"/>')
    elif style == "ponytail":
        parts.append(f'<path d="M280 170 C332 180 344 232 326 292 C316 328 298 344 284 340 C304 302 310 262 294 226 Z" fill="{hair}"/>')
        parts.append(f'<circle cx="284" cy="172" r="12" fill="{hair}"/>')
    elif style == "bun":
        parts.append(f'<circle cx="210" cy="114" r="28" fill="{hair}"/>')
    elif style == "braid":
        parts.append(f'<path d="M282 218 C306 274 298 338 286 388 L268 384 C282 338 286 280 268 228 Z" fill="{hair}"/>')
        for i in range(3):
            parts.append(f'<circle cx="284" cy="{292 + i * 28}" r="11" fill="{hair}"/>')
    elif style == "curly":
        for cx, cy, r in ((140, 200, 26), (128, 246, 22), (280, 200, 26), (292, 246, 22), (210, 118, 32)):
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{hair}"/>')
    elif style == "buzz":
        parts[0] = (
            f'<path d="M142 210 C142 136 172 104 210 104 C248 104 278 136 278 210 '
            f'C278 250 268 276 250 288 L170 288 C152 276 142 250 142 210 Z" fill="{hair}"/>'
        )
    return "".join(parts)


def _hair_front(look: Look) -> str:
    hair = look.hair_color
    if look.hair_style == "bald":
        return ""
    if look.age == "elder":
        return (
            f'<path d="M148 196 C154 140 180 118 210 118 C240 118 268 140 272 196 '
            f'C258 168 240 156 210 160 C180 164 162 174 148 196 Z" fill="{hair}"/>'
            f'<path d="M170 158 C182 150 196 146 208 146" stroke="#e2ddd2" stroke-width="3" fill="none" opacity=".55"/>'
        )
    if look.hair_style in ("long", "ponytail", "braid"):
        return (
            f'<path d="M144 196 C150 132 178 104 210 104 C242 104 270 132 276 196 '
            f'C262 164 240 148 210 152 C180 156 158 168 144 196 Z" fill="{hair}"/>'
            f'<path d="M144 196 C138 246 140 300 146 342 L166 338 C158 296 158 246 164 200 Z" fill="{hair}"/>'
            f'<path d="M276 196 C282 246 280 300 274 342 L254 338 C262 296 262 246 256 200 Z" fill="{hair}"/>'
        )
    if look.hair_style == "curly":
        return (
            f'<path d="M146 198 C152 136 178 108 210 108 C242 108 268 136 274 198 '
            f'C258 166 238 152 210 156 C182 160 160 170 146 198 Z" fill="{hair}"/>'
            f'<circle cx="156" cy="172" r="20" fill="{hair}"/><circle cx="264" cy="172" r="20" fill="{hair}"/>'
        )
    return (
        f'<path d="M148 194 C154 134 180 106 210 106 C240 106 266 134 272 194 '
        f'C258 162 236 148 210 152 C184 156 162 166 148 194 Z" fill="{hair}"/>'
        f'<path d="M150 196 C146 224 148 248 154 262 L166 258 C160 236 158 214 162 198 Z" fill="{hair}"/>'
        f'<path d="M270 196 C274 224 272 248 266 262 L254 258 C260 236 262 214 258 198 Z" fill="{hair}"/>'
    )


def _body(look: Look) -> str:
    m, s, a = look.outfit_main, look.outfit_shade, look.accent
    out = [
        f'<path d="M64 560 L118 386 Q138 352 170 352 L250 352 Q282 352 302 386 L356 560 Z" fill="{m}" stroke="{LINE}" stroke-width="4"/>',
        f'<path d="M64 560 L118 386 Q138 352 170 352 L170 560 Z" fill="{s}" opacity=".5"/>',
    ]
    o = look.outfit
    if o == "labcoat":
        out += [
            f'<path d="M172 360 L210 438 L248 360" fill="none" stroke="{LINE}" stroke-width="3"/>',
            '<path d="M192 372 L210 430 L228 372" fill="#ffffff" opacity=".45"/>',
            f'<rect x="154" y="440" width="42" height="30" rx="4" fill="none" stroke="{s}" stroke-width="3"/>',
            f'<path d="M262 366 C286 402 292 440 286 474" fill="none" stroke="{a}" stroke-width="6"/>',
            f'<circle cx="286" cy="478" r="9" fill="{a}"/>',
        ]
    elif o == "apron":
        out += [
            f'<path d="M160 356 L210 440 L260 356" fill="none" stroke="{a}" stroke-width="6"/>',
            f'<path d="M176 400 L244 400 L256 560 L164 560 Z" fill="{a}" opacity=".9"/>',
            f'<path d="M188 356 L188 386 M232 356 L232 386" stroke="{a}" stroke-width="5"/>',
        ]
    elif o == "suit":
        out += [
            '<path d="M172 356 L210 440 L248 356" fill="#efe9da"/>',
            f'<path d="M210 396 L210 560" stroke="{s}" stroke-width="4"/>',
            f'<path d="M210 410 L198 444 L210 482 L222 444 Z" fill="{a}"/>',
            f'<path d="M172 356 L190 398 L174 426 L156 374 Z" fill="{s}"/>',
            f'<path d="M248 356 L230 398 L246 426 L264 374 Z" fill="{s}"/>',
        ]
    elif o == "trench":
        out += [
            f'<path d="M164 358 L210 438 L256 358" fill="none" stroke="{LINE}" stroke-width="4"/>',
            f'<path d="M158 446 L262 446" stroke="{a}" stroke-width="8"/>',
            f'<rect x="200" y="438" width="20" height="16" rx="3" fill="{a}"/>',
            f'<path d="M182 364 L182 560 M238 364 L238 560" stroke="{s}" stroke-width="3" opacity=".7"/>',
        ]
    elif o == "changshan":
        out += [
            f'<path d="M188 356 L210 380 L232 356 L232 378 L210 400 L188 378 Z" fill="{s}"/>',
            f'<circle cx="210" cy="418" r="5" fill="{a}"/><circle cx="210" cy="454" r="5" fill="{a}"/>',
        ]
    elif o == "vest":
        out += [
            f'<path d="M182 358 L210 404 L238 358 L238 560 L182 560 Z" fill="{s}"/>',
            f'<path d="M195 358 L210 376 L225 358 L225 372 L210 388 L195 372 Z" fill="{a}"/>',
            f'<circle cx="210" cy="498" r="4" fill="{a}"/>',
        ]
    elif o == "gown":
        out += [
            f'<path d="M166 358 C188 388 232 388 254 358" fill="none" stroke="{a}" stroke-width="4"/>',
            f'<circle cx="210" cy="408" r="6" fill="{a}"/>',
        ]
    elif o == "uniform":
        out += [
            f'<path d="M168 358 L210 430 L252 358" fill="{s}"/>',
            f'<rect x="156" y="370" width="24" height="12" fill="{a}"/>',
            f'<rect x="240" y="370" width="24" height="12" fill="{a}"/>',
            f'<circle cx="188" cy="440" r="8" fill="{a}"/>',
        ]
    return "".join(out)


def _face(look: Look) -> str:
    eye = EYE_COLORS[look.seed % len(EYE_COLORS)]
    big = {"elder": 0.7, "mature": 0.98, "young": 1.08}.get(look.age, 1.0) + (look.seed % 3) * 0.04
    rx, ry = 12.5 * big, 14.5 * big
    out = [
        f'<ellipse cx="{CX}" cy="{CY}" rx="{RX}" ry="{RY}" fill="{SKIN["base"]}" stroke="{LINE}" stroke-width="4"/>',
        f'<ellipse cx="{CX}" cy="{CY + 20}" rx="{RX - 14}" ry="{RY - 24}" fill="{SKIN["shade"]}" opacity=".14"/>',
    ]
    for cx in (184, 236):
        out += [
            f'<ellipse cx="{cx}" cy="210" rx="{rx}" ry="{ry}" fill="#fbf7ef" stroke="{LINE}" stroke-width="2.2"/>',
            f'<circle cx="{cx}" cy="211" r="{rx * 0.58:.1f}" fill="{eye}"/>',
            f'<circle cx="{cx}" cy="211" r="{rx * 0.26:.1f}" fill="{LINE}"/>',
            f'<circle cx="{cx - 3}" cy="206" r="2.6" fill="#ffffff"/>',
            f'<path d="M{cx - 13} 191 Q{cx} 185 {cx + 13} 191" fill="none" stroke="{LINE}" stroke-width="3.6" stroke-linecap="round"/>',
        ]
    out += [
        f'<path d="M207 228 Q210 234 213 228" fill="none" stroke="{LINE}" stroke-width="2.2" stroke-linecap="round"/>',
        f'<path d="M200 248 Q210 {251 + look.seed % 3} 220 248" fill="none" stroke="{LINE}" stroke-width="2.8" stroke-linecap="round"/>',
    ]
    if look.age != "elder":
        out += [
            '<ellipse cx="176" cy="236" rx="11" ry="4.5" fill="#d98b86" opacity=".14"/>',
            '<ellipse cx="244" cy="236" rx="11" ry="4.5" fill="#d98b86" opacity=".14"/>',
        ]
    if look.age == "elder":
        out += [
            f'<path d="M174 238 Q182 244 176 250 M246 238 Q238 244 244 250" fill="none" stroke="{SKIN["shade"]}" stroke-width="2" opacity=".7"/>',
            '<path d="M172 188 L184 186 M236 186 L248 188" stroke="#d8d2c6" stroke-width="2" opacity=".65"/>',
        ]
    return "".join(out)

def _accessories(look: Look) -> str:
    a = look.accent
    out = []
    if "glasses" in look.accessories:
        out += [
            f'<rect x="164" y="192" width="40" height="32" rx="8" fill="none" stroke="{a}" stroke-width="3"/>',
            f'<rect x="216" y="192" width="40" height="32" rx="8" fill="none" stroke="{a}" stroke-width="3"/>',
            f'<path d="M204 206 L216 206" stroke="{a}" stroke-width="3"/>',
            f'<path d="M164 204 L150 200 M256 204 L270 200" stroke="{a}" stroke-width="3"/>',
        ]
    if "monocle" in look.accessories:
        out += [
            f'<circle cx="236" cy="208" r="21" fill="none" stroke="{a}" stroke-width="3"/>',
            f'<path d="M252 224 C264 258 256 288 244 308" fill="none" stroke="{a}" stroke-width="2"/>',
        ]
    if "hat" in look.accessories:
        out += [
            f'<ellipse cx="210" cy="128" rx="92" ry="17" fill="{look.outfit_shade}" stroke="{LINE}" stroke-width="3"/>',
            f'<path d="M164 128 C166 84 186 66 210 66 C234 66 254 84 256 128 Z" fill="{look.outfit_main}" stroke="{LINE}" stroke-width="3"/>',
            f'<path d="M164 116 L256 116" stroke="{a}" stroke-width="5"/>',
        ]
    if "pipe" in look.accessories:
        out += [
            '<path d="M222 250 Q264 256 274 236" fill="none" stroke="#5b3a28" stroke-width="6" stroke-linecap="round"/>',
            f'<path d="M274 236 L286 224 L296 234 L284 246 Z" fill="#5b3a28" stroke="{LINE}" stroke-width="2"/>',
        ]
    if "scarf" in look.accessories:
        out += [f'<path d="M168 322 Q210 352 252 322 L252 344 Q210 374 168 344 Z" fill="{a}" opacity=".9"/>']
    if "watch" in look.accessories:
        out += [
            f'<path d="M276 440 C266 470 254 486 242 492" fill="none" stroke="{a}" stroke-width="2"/>',
            f'<circle cx="240" cy="494" r="6" fill="none" stroke="{a}" stroke-width="2"/>',
        ]
    if "scar" in look.accessories:
        out += ['<path d="M166 216 L180 240" stroke="#a4564e" stroke-width="3" opacity=".8"/>']
    if "beard" in look.accessories:
        out += ['<path d="M174 240 C182 286 204 300 210 300 C216 300 238 286 246 240 C232 272 216 280 210 280 C204 280 188 272 174 240 Z" fill="#cfcabd" opacity=".85"/>']
    return "".join(out)


def render_portrait(*, name: str, role: str, persona: str, appearance: str, seed_text: str, view: str = "full") -> str:
    look = parse_look(name, role, persona, appearance, seed_text)
    pal = look.palette
    safe_name = escape(name or "未知")
    safe_role = escape((role or "当事人")[:16])
    if view == "head":
        viewbox = "108 92 204 196"
    elif view == "card":
        viewbox = "56 64 308 386"
    elif view == "figure":
        viewbox = "0 40 420 520"
    else:
        viewbox = "0 0 420 560"
    backdrop = "" if view == "figure" else (
        '<rect x="0" y="0" width="420" height="560" fill="url(#bg)"/>'
        '<circle cx="210" cy="210" r="180" fill="url(#glow)"/>'
        '<path d="M0 470 L420 400 L420 560 L0 560 Z" fill="#000" opacity=".14"/>'
    )
    nameplate = "" if view == "figure" else (
        '<rect x="0" y="500" width="420" height="60" fill="#0e0b09" opacity=".78"/>'
        f'<rect x="0" y="500" width="6" height="60" fill="{pal["glow"]}"/>'
        f'<text x="26" y="530" font-family="Songti SC, Noto Serif SC, serif" font-size="24" fill="#f4e7cb">{safe_name}</text>'
        f'<text x="26" y="550" font-family="Segoe UI, PingFang SC, sans-serif" font-size="13" fill="{pal["glow"]}">{safe_role}</text>'
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" width="100%" height="100%" role="img" aria-label="{safe_name}">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{pal['bg1']}"/><stop offset="1" stop-color="{pal['bg2']}"/></linearGradient>
  <radialGradient id="glow" cx=".5" cy=".42" r=".55"><stop offset="0" stop-color="{pal['glow']}" stop-opacity=".36"/><stop offset="1" stop-color="{pal['glow']}" stop-opacity="0"/></radialGradient>
</defs>
{backdrop}
{_hair_back(look)}
{_body(look)}
<rect x="189" y="248" width="42" height="88" rx="16" fill="{SKIN['shade']}" stroke="{LINE}" stroke-width="3"/>
<path d="M170 300 L250 300 L264 360 L156 360 Z" fill="{look.outfit_shade}" stroke="{LINE}" stroke-width="3"/>
{_face(look)}
{_hair_front(look)}
{_accessories(look)}
{nameplate}
</svg>'''
