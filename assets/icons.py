"""Hand-made line icons (inline SVG) used across the interface instead of emoji.

Each icon is drawn on a 24 x 24 grid with round line caps, so they all share one style.
`icon(name, color, size)` returns an <img> element that can be placed inside HTML.
"""

import base64

_PATHS = {
    "radar": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="M12 12 L18.5 5.5"/>'
             '<circle cx="15.5" cy="9" r="1.2" fill="currentColor" stroke="none"/>',
    "grid": '<rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/>'
            '<rect x="3.5" y="13.5" width="7" height="7" rx="2"/><rect x="13.5" y="13.5" width="7" height="7" rx="2"/>',
    "upload": '<path d="M12 15V4"/><path d="M7.5 8.5 12 4l4.5 4.5"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17"/><path d="M8 3v4"/>'
                '<path d="M16 3v4"/><circle cx="8.5" cy="14.5" r="1" fill="currentColor" stroke="none"/>'
                '<circle cx="12" cy="14.5" r="1" fill="currentColor" stroke="none"/>',
    "chart": '<path d="M4 20V10"/><path d="M10 20V4"/><path d="M16 20v-7"/><path d="M21 20H3"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.4M12 18.8v2.4M4.2 7.5l2.1 1.2M17.7 15.3l2.1 1.2'
                'M4.2 16.5l2.1-1.2M17.7 8.7l2.1-1.2"/><circle cx="12" cy="12" r="7"/>',
    "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
    "file-pdf": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>'
                '<path d="M8.5 16.5v-4h1.4a1.2 1.2 0 0 1 0 2.4H8.5"/><path d="M13 12.5v4h.8a2 2 0 0 0 0-4z"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 '
            '6.5 23H20v-5"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1" fill="currentColor" stroke="none"/>'
            '<circle cx="4.5" cy="12" r="1" fill="currentColor" stroke="none"/>'
            '<circle cx="4.5" cy="18" r="1" fill="currentColor" stroke="none"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "alert": '<path d="M12 3.5 21 19.5H3z"/><path d="M12 10v4"/><circle cx="12" cy="16.8" r=".9" fill="currentColor" '
             'stroke="none"/>',
    "check": '<circle cx="12" cy="12" r="8.5"/><path d="m8.3 12.3 2.4 2.4 5-5"/>',
    "x-circle": '<circle cx="12" cy="12" r="8.5"/><path d="m9 9 6 6M15 9l-6 6"/>',
    "flame": '<path d="M12 21c-3.9 0-6.5-2.6-6.5-6.1 0-3.4 2.8-5.4 3.6-8.4 1.9 1.2 2.6 3 2.6 4.6 1-.8 1.6-2.1 '
             '1.7-3.4 2.4 1.7 5.1 4.3 5.1 7.4 0 3.4-2.6 5.9-6.5 5.9z"/>',
    "target": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1" '
              'fill="currentColor" stroke="none"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "exam": '<rect x="5" y="3.5" width="14" height="17" rx="2"/><path d="M9 8h6M9 12h6M9 16h3"/>',
    "download": '<path d="M12 4v11"/><path d="M7.5 10.5 12 15l4.5-4.5"/><path d="M4 17v1a2 2 0 0 0 2 2h12a2 2 0 0 0 '
                '2-2v-1"/>',
    "sparkle": '<path d="M12 3.5 13.8 10.2 20.5 12 13.8 13.8 12 20.5 10.2 13.8 3.5 12 10.2 10.2z"/>',
    "edit": '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
    "shield": '<path d="M12 3 19.5 6v6c0 4.4-3.2 7.6-7.5 9-4.3-1.4-7.5-4.6-7.5-9V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5"/><circle cx="12" cy="8" r=".9" fill="currentColor" '
            'stroke="none"/>',
    "users": '<circle cx="9" cy="9" r="3.2"/><path d="M3.5 19c.6-3.1 2.8-5 5.5-5s4.9 1.9 5.5 5"/><circle cx="17" '
             'cy="8.5" r="2.5"/><path d="M16 14c2.4 0 4.1 1.6 4.6 4.3"/>',
    "trend": '<path d="M3.5 17 9 11.5l3.5 3.5 8-8"/><path d="M15 7h5.5v5.5"/>',
    "inbox": '<path d="M3.5 13.5 6 5h12l2.5 8.5v5a1.5 1.5 0 0 1-1.5 1.5H5a1.5 1.5 0 0 1-1.5-1.5z"/>'
             '<path d="M3.5 13.5H9l1 2h4l1-2h5.5"/>',
}


def svg_image(svg: str, width: str = "100%", height: str = "auto", alt: str = "") -> str:
    """Embed an SVG drawing as an <img> data URI.

    Streamlit sanitises raw <svg> tags in HTML, but images are allowed, so every drawing
    is shown through an <img> element.
    """
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (f'<img src="data:image/svg+xml;base64,{encoded}" alt="{alt}" '
            f'style="width:{width};height:{height};display:block;flex-shrink:0">')


def icon(name: str, color: str = "#0F172A", size: int = 20, stroke_width: float = 1.8) -> str:
    """Return a line icon as an <img> element."""
    paths = _PATHS.get(name, _PATHS["info"]).replace("currentColor", color)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
           f'fill="none" stroke="{color}" stroke-width="{stroke_width}" stroke-linecap="round" '
           f'stroke-linejoin="round">{paths}</svg>')
    return svg_image(svg, f"{size}px", f"{size}px").replace("display:block", "display:inline-block;vertical-align:middle")
