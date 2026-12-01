"""Original SVG illustrations for Deadline Radar (logo, dashboard hero and empty states).

All drawings use the app palette so they match the charts and cards.
"""

INDIGO = "#4F46E5"
INDIGO_LIGHT = "#C7CAFF"
INDIGO_SOFT = "#EEF0FF"
NAVY = "#111A3A"
BLUE = "#2A78D6"
ORANGE = "#EB6834"
AQUA = "#1BAF7A"
AMBER = "#EDA100"
RED = "#E34948"
PINK = "#E87BA4"
SLATE = "#94A3B8"
WHITE = "#FFFFFF"

LOGO = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <rect width="64" height="64" rx="16" fill="{INDIGO}"/>
  <circle cx="32" cy="32" r="19" fill="none" stroke="{WHITE}" stroke-opacity=".35" stroke-width="2.5"/>
  <circle cx="32" cy="32" r="11" fill="none" stroke="{WHITE}" stroke-opacity=".6" stroke-width="2.5"/>
  <path d="M32 32 L46 18 A19 19 0 0 1 51 32 Z" fill="{WHITE}" fill-opacity=".28"/>
  <path d="M32 32 L46 18" stroke="{WHITE}" stroke-width="3" stroke-linecap="round"/>
  <circle cx="32" cy="32" r="3.2" fill="{WHITE}"/>
  <circle cx="42.5" cy="25" r="3.2" fill="#FFD36B"/>
  <circle cx="22" cy="40" r="2.4" fill="{WHITE}" fill-opacity=".85"/>
</svg>"""

WORDMARK = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 230 48" width="230" height="48">
  <g transform="translate(0,2) scale(0.6875)">{LOGO.split('>', 1)[1].rsplit('</svg>', 1)[0]}</g>
  <text x="56" y="24" font-family="Inter, Segoe UI, sans-serif" font-size="19" font-weight="700" fill="{WHITE}">Deadline Radar</text>
  <text x="56" y="41" font-family="Inter, Segoe UI, sans-serif" font-size="11" fill="#AEB5D6">Every outline, one calendar</text>
</svg>"""

HERO = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="100%" height="100%" role="img"
     aria-label="Course outlines flowing into one calendar">
  <defs>
    <linearGradient id="heroGlow" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{WHITE}" stop-opacity=".22"/>
      <stop offset="1" stop-color="{WHITE}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <circle cx="260" cy="110" r="100" fill="url(#heroGlow)"/>
  <circle cx="260" cy="110" r="74" fill="none" stroke="{WHITE}" stroke-opacity=".18" stroke-width="2"/>
  <circle cx="260" cy="110" r="48" fill="none" stroke="{WHITE}" stroke-opacity=".25" stroke-width="2"/>
  <path d="M260 110 L318 64 A74 74 0 0 1 334 110 Z" fill="{WHITE}" fill-opacity=".16"/>
  <!-- outline documents -->
  <g transform="translate(18,34) rotate(-8)">
    <rect width="78" height="98" rx="10" fill="{WHITE}"/>
    <rect x="12" y="14" width="40" height="7" rx="3.5" fill="{INDIGO_LIGHT}"/>
    <rect x="12" y="30" width="54" height="5" rx="2.5" fill="#E5E7F2"/>
    <rect x="12" y="42" width="48" height="5" rx="2.5" fill="#E5E7F2"/>
    <rect x="12" y="58" width="22" height="9" rx="4.5" fill="{ORANGE}"/>
    <rect x="38" y="58" width="22" height="9" rx="4.5" fill="{BLUE}"/>
    <rect x="12" y="74" width="54" height="5" rx="2.5" fill="#E5E7F2"/>
  </g>
  <g transform="translate(62,66) rotate(6)">
    <rect width="78" height="98" rx="10" fill="{WHITE}"/>
    <rect x="12" y="14" width="46" height="7" rx="3.5" fill="#FFD9C7"/>
    <rect x="12" y="30" width="54" height="5" rx="2.5" fill="#E5E7F2"/>
    <rect x="12" y="42" width="40" height="5" rx="2.5" fill="#E5E7F2"/>
    <rect x="12" y="56" width="54" height="22" rx="5" fill="#F3F4FA"/>
    <rect x="18" y="62" width="14" height="10" rx="3" fill="{AQUA}"/>
    <rect x="36" y="62" width="24" height="10" rx="3" fill="{RED}"/>
  </g>
  <!-- flow arrow -->
  <path d="M150 116 C 172 116, 176 100, 196 100" fill="none" stroke="{WHITE}" stroke-width="2.5"
        stroke-dasharray="4 6" stroke-linecap="round"/>
  <path d="M190 94 L198 100 L190 106" fill="none" stroke="{WHITE}" stroke-width="2.5" stroke-linecap="round"
        stroke-linejoin="round"/>
  <!-- calendar -->
  <g transform="translate(206,48)">
    <rect width="112" height="116" rx="14" fill="{WHITE}"/>
    <rect width="112" height="26" rx="14" fill="{NAVY}"/>
    <rect y="13" width="112" height="13" fill="{NAVY}"/>
    <circle cx="26" cy="8" r="0" fill="{WHITE}"/>
    <rect x="14" y="9" width="40" height="7" rx="3.5" fill="{WHITE}" fill-opacity=".85"/>
    <g fill="#EEF0F7">
      <rect x="12" y="36" width="18" height="16" rx="4"/><rect x="35" y="36" width="18" height="16" rx="4"/>
      <rect x="58" y="36" width="18" height="16" rx="4"/><rect x="81" y="36" width="18" height="16" rx="4"/>
      <rect x="12" y="58" width="18" height="16" rx="4"/><rect x="58" y="58" width="18" height="16" rx="4"/>
      <rect x="12" y="80" width="18" height="16" rx="4"/><rect x="35" y="80" width="18" height="16" rx="4"/>
      <rect x="81" y="80" width="18" height="16" rx="4"/>
    </g>
    <rect x="35" y="58" width="18" height="16" rx="4" fill="{AMBER}"/>
    <rect x="81" y="58" width="18" height="16" rx="4" fill="{RED}"/>
    <rect x="58" y="80" width="18" height="16" rx="4" fill="{BLUE}"/>
    <rect x="58" y="36" width="18" height="16" rx="4" fill="{PINK}"/>
    <circle cx="99" cy="58" r="7" fill="{RED}" stroke="{WHITE}" stroke-width="2.5"/>
    <text x="99" y="61.5" text-anchor="middle" font-family="Inter, Segoe UI, sans-serif" font-size="9"
          font-weight="700" fill="{WHITE}">3</text>
  </g>
</svg>"""


def _empty_frame(inner: str, label: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 150" width="220" height="150" role="img"
     aria-label="{label}">
  <ellipse cx="110" cy="132" rx="78" ry="9" fill="#E9EBF5"/>
  <circle cx="110" cy="70" r="58" fill="{INDIGO_SOFT}"/>
  {inner}
</svg>"""


EMPTY_UPLOAD = _empty_frame(f"""
  <g transform="translate(78,30)">
    <rect width="64" height="80" rx="9" fill="{WHITE}" stroke="{INDIGO_LIGHT}" stroke-width="2"/>
    <path d="M46 0 V16 H64" fill="none" stroke="{INDIGO_LIGHT}" stroke-width="2"/>
    <text x="32" y="54" text-anchor="middle" font-family="Inter, Segoe UI, sans-serif" font-size="13"
          font-weight="700" fill="{INDIGO}">PDF</text>
    <rect x="14" y="62" width="36" height="5" rx="2.5" fill="#E5E7F2"/>
  </g>
  <circle cx="152" cy="40" r="15" fill="{INDIGO}"/>
  <path d="M152 47 V34 M146 39.5 L152 33.5 L158 39.5" stroke="{WHITE}" stroke-width="2.6" fill="none"
        stroke-linecap="round" stroke-linejoin="round"/>""", "Upload course outlines")

EMPTY_CALENDAR = _empty_frame(f"""
  <g transform="translate(68,32)">
    <rect width="84" height="76" rx="11" fill="{WHITE}" stroke="{INDIGO_LIGHT}" stroke-width="2"/>
    <rect width="84" height="20" rx="11" fill="{INDIGO}"/><rect y="10" width="84" height="10" fill="{INDIGO}"/>
    <g fill="#EEF0F7"><rect x="10" y="30" width="14" height="12" rx="3"/><rect x="29" y="30" width="14" height="12" rx="3"/>
    <rect x="48" y="30" width="14" height="12" rx="3"/><rect x="10" y="48" width="14" height="12" rx="3"/>
    <rect x="29" y="48" width="14" height="12" rx="3"/><rect x="48" y="48" width="14" height="12" rx="3"/></g>
    <rect x="67" y="30" width="8" height="12" rx="3" fill="#EEF0F7"/>
  </g>
  <circle cx="150" cy="104" r="16" fill="{WHITE}" stroke="{INDIGO}" stroke-width="2.4"/>
  <path d="M150 96 V104 L156 108" stroke="{INDIGO}" stroke-width="2.4" fill="none" stroke-linecap="round"/>""",
                              "Calendar is empty")

EMPTY_CHART = _empty_frame(f"""
  <g transform="translate(70,40)">
    <rect width="80" height="64" rx="10" fill="{WHITE}" stroke="{INDIGO_LIGHT}" stroke-width="2"/>
    <rect x="14" y="36" width="10" height="18" rx="3" fill="{INDIGO_LIGHT}"/>
    <rect x="30" y="24" width="10" height="30" rx="3" fill="{INDIGO}"/>
    <rect x="46" y="30" width="10" height="24" rx="3" fill="{INDIGO_LIGHT}"/>
    <rect x="62" y="16" width="10" height="38" rx="3" fill="{INDIGO}"/>
  </g>""", "No data yet")
