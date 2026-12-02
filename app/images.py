"""
Generates a simple, consistent SVG illustration for each product from its category and colour.
The sample catalogue is synthetic, so this avoids shipping or hot-linking third-party photos.
Products can still set a real `image_url`, which the front end prefers when present.
"""
from __future__ import annotations

from html import escape

COLOUR_HEX = {
    "Black": "#24242a", "White": "#f7f7f4", "Navy": "#1f2f57", "Beige": "#d9c7a7", "Red": "#c0392b",
    "Maroon": "#7b1f2d", "Olive": "#6b7a3a", "Mustard": "#d4a72c", "Pink": "#e48aa7", "Sky Blue": "#8fc3e8",
    "Grey": "#8d929b", "Emerald": "#1f8a6a", "Lavender": "#b8a6d9", "Brown": "#7a5236", "Gold": "#caa24a",
}


def _shade(hex_colour: str, factor: float) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    r, g, b = (max(0, min(255, int(c * factor))) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def _tint(hex_colour: str) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"#{(r + 3 * 245) // 4:02x}{(g + 3 * 242) // 4:02x}{(b + 3 * 236) // 4:02x}"


def _shape(category: str, fill: str, line: str) -> str:
    s = f'fill="{fill}" stroke="{line}" stroke-width="3" stroke-linejoin="round"'
    detail = f'fill="none" stroke="{line}" stroke-width="2.5" stroke-linecap="round"'
    if category in ("Shirt", "T-Shirt", "Top", "Hoodie"):
        body = f'<path {s} d="M70 55 L45 70 L25 110 L45 120 L58 95 L58 200 L142 200 L142 95 L155 120 L175 110 L155 70 L130 55 Q100 75 70 55 Z"/>'
        if category == "Shirt":
            body += f'<path {detail} d="M100 70 L100 195 M88 60 L100 75 L112 60"/>'
        if category == "Hoodie":
            body += f'<path {s} d="M70 55 Q100 20 130 55 Q100 80 70 55 Z"/><path {detail} d="M92 80 L92 110 M108 80 L108 110"/>'
        return body
    if category == "Kurta":
        return (f'<path {s} d="M72 45 L48 60 L30 115 L48 122 L60 92 L56 215 L144 215 L140 92 L152 122 L170 115 L152 60 L128 45 Q100 62 72 45 Z"/>'
                f'<path {detail} d="M100 55 L100 110 M60 190 L140 190"/>')
    if category in ("Blazer", "Jacket"):
        return (f'<path {s} d="M68 45 L40 62 L28 175 L50 178 L60 100 L58 205 L142 205 L140 100 L150 178 L172 175 L160 62 L132 45 L100 120 Z"/>'
                f'<path {detail} d="M68 45 L88 110 L100 120 M132 45 L112 110 L100 120 M100 120 L100 205"/>'
                + ('<circle cx="100" cy="150" r="3" fill="#00000055"/><circle cx="100" cy="172" r="3" fill="#00000055"/>' if category == "Blazer" else f'<path {detail} d="M72 150 L90 150 M110 150 L128 150"/>'))
    if category in ("Trousers", "Jeans", "Track Pants"):
        out = f'<path {s} d="M62 40 L138 40 L150 215 L110 215 L100 90 L90 215 L50 215 Z"/><path {detail} d="M62 55 L138 55"/>'
        if category == "Jeans":
            out += f'<path {detail} d="M70 62 Q80 80 92 64 M130 62 Q120 80 108 64"/>'
        if category == "Track Pants":
            out += f'<path fill="none" stroke="#ffffffaa" stroke-width="4" d="M60 70 L52 210 M140 70 L148 210"/>'
        return out
    if category == "Palazzo":
        return f'<path {s} d="M66 40 L134 40 L170 215 L108 215 L100 95 L92 215 L30 215 Z"/><path {detail} d="M66 55 L134 55"/>'
    if category == "Skirt":
        return f'<path {s} d="M70 55 L130 55 L165 200 L35 200 Z"/><path {detail} d="M70 70 L130 70 M80 75 L65 195 M120 75 L135 195"/>'
    if category in ("Dress", "Maxi Dress", "Saree"):
        hem = 225 if category != "Dress" else 200
        out = f'<path {s} d="M78 35 L72 95 L35 {hem} L165 {hem} L128 95 L122 35 Q100 50 78 35 Z"/><path {detail} d="M73 95 L127 95"/>'
        if category == "Saree":
            out += f'<path fill="{line}" opacity="0.35" d="M122 35 L80 120 L60 {hem} L85 {hem} L100 125 L128 60 Z"/>'
        return out
    if category in ("Loafers", "Sneakers", "Heels", "Sandals", "Juttis"):
        if category == "Heels":
            return f'<path {s} d="M30 150 Q60 110 110 120 L170 135 Q178 150 165 160 L60 160 Z"/><path {s} d="M150 158 L158 200 L168 200 L165 158 Z"/>'
        if category == "Sandals":
            return (f'<path {s} d="M25 170 Q25 150 60 150 L170 150 Q185 160 170 172 L40 178 Z"/>'
                    f'<path fill="none" stroke="{line}" stroke-width="7" stroke-linecap="round" d="M70 150 Q90 115 115 150 M120 150 Q140 125 155 150"/>')
        out = f'<path {s} d="M25 160 Q30 120 75 118 L110 120 Q130 140 175 145 Q185 160 175 172 L35 172 Q24 170 25 160 Z"/>'
        out += f'<path {detail} d="M35 160 L175 160"/>'
        if category == "Sneakers":
            out += f'<path {detail} d="M80 125 L95 145 M92 123 L107 143 M104 122 L119 140"/>'
        if category == "Juttis":
            out += f'<path {detail} d="M60 135 Q80 125 100 135 Q80 145 60 135"/>'
        return out
    if category == "Watch":
        return (f'<rect {s} x="80" y="20" width="40" height="70" rx="8"/><rect {s} x="80" y="150" width="40" height="70" rx="8"/>'
                f'<circle {s} cx="100" cy="120" r="42"/><circle cx="100" cy="120" r="32" fill="#ffffff" stroke="{line}" stroke-width="2"/>'
                f'<path {detail} d="M100 120 L100 98 M100 120 L116 128"/>')
    if category in ("Handbag", "Clutch", "Tote Bag"):
        if category == "Clutch":
            return f'<rect {s} x="35" y="90" width="130" height="80" rx="10"/><path {s} d="M35 100 L100 140 L165 100 L165 95 Q165 90 160 90 L40 90 Q35 90 35 95 Z"/>'
        top = 90 if category == "Handbag" else 80
        return (f'<path fill="none" stroke="{line}" stroke-width="7" d="M70 {top} Q70 40 100 40 Q130 40 130 {top}"/>'
                f'<path {s} d="M45 {top} L155 {top} L165 205 L35 205 Z"/>'
                + (f'<path {detail} d="M45 {top + 25} L155 {top + 25}"/>' if category == "Handbag" else ""))
    if category == "Scarf":
        return (f'<path {s} d="M60 30 Q100 50 140 30 L130 120 Q150 170 125 220 L105 220 Q120 170 100 125 Q80 170 95 220 L75 220 Q50 170 70 120 Z"/>'
                f'<path {detail} d="M78 220 L78 232 M86 220 L86 232 M110 220 L110 232 M118 220 L118 232"/>')
    if category == "Earrings":
        return (f'<path {detail} d="M70 40 Q60 55 70 70 M130 40 Q120 55 130 70"/>'
                f'<path {s} d="M70 70 Q45 120 70 160 Q95 120 70 70 Z"/><path {s} d="M130 70 Q105 120 130 160 Q155 120 130 70 Z"/>'
                f'<circle cx="70" cy="175" r="9" {s}/><circle cx="130" cy="175" r="9" {s}/>')
    if category == "Cap":
        return f'<path {s} d="M45 150 Q45 70 110 70 Q160 75 160 150 Z"/><path {s} d="M150 140 Q195 145 190 160 L120 160 Z"/><circle cx="105" cy="72" r="6" fill="{line}"/>'
    return f'<rect {s} x="50" y="50" width="100" height="140" rx="12"/>'


def product_svg(category: str, colour: str, label: str | None = None) -> str:
    fill = COLOUR_HEX.get(colour, "#9aa0a6")
    line = "#9a9a92" if colour == "White" else _shade(fill, 0.62)
    bg = "#efede7" if colour in ("White", "Beige") else _tint(fill)
    title = f"<title>{escape(label)}</title>" if label else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 240" role="img">{title}'
        f'<rect width="200" height="240" fill="{bg}"/>'
        f'<ellipse cx="100" cy="226" rx="70" ry="6" fill="#00000012"/>'
        f'{_shape(category, fill, line)}</svg>'
    )
