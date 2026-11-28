#!/usr/bin/env python3
"""Build the static, animated header + footer SVGs for the profile README.

Run manually after editing the text below:  python3 scripts/build_header.py
Output: assets/header.svg, assets/footer.svg  (pure SVG + CSS/SMIL, no JS,
so it animates inside GitHub's <img> sandbox).
"""
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"

BG, GRID, BORDER = "#0B0F19", "#1A2233", "#243049"
TEXT, MUTED = "#E6EAF2", "#8B98B0"
VIOLET, CYAN, PINK, GREEN = "#8B5CF6", "#22D3EE", "#F472B6", "#34D399"

NAME = "Ho Nhan"
TAGLINE = "aka Peter  ·  Software Engineer"
TYPING = [
    "backend → Spring Boot · Kafka · event sourcing",
    "frontend → Next.js · React · TypeScript",
    "mobile → Kotlin",
    "design → UI/UX & visual craft",
]
CYCLE = 4.0 * len(TYPING)  # seconds for a full loop of all lines

# ── architecture diagram (right side): PeNet's real architecture ───────────
# Source: github.com/NhanHoPeter217/penet-social-network README "Architecture"
# Next.js frontend -> Spring Boot backend (4 modules) -> Redis / PostgreSQL / Kafka
NH = 30
FRONT = ("next.js", 660, 175, 104)                # label, x, center y, width
BACK = (808, 80, 208, 194)                        # x, y, w, h of the Spring Boot box
MODULES = {"auth": 130, "content": 168, "relationship": 206, "interaction": 244}
MX, MW = 824, 176
INFRA = {"redis": (110, PINK), "postgres": (175, CYAN), "kafka": (240, GREEN)}
IX, IW = 1060, 100
EDGES = [  # (module, infra)
    ("auth", "redis"),
    ("content", "postgres"),
    ("relationship", "postgres"),
    ("interaction", "postgres"),
    ("content", "kafka"),
    ("interaction", "kafka"),
]


def curve(x1, y1, x2, y2):
    mx = (x1 + x2) / 2
    return f"M{x1},{y1} C{mx},{y1} {mx},{y2} {x2},{y2}"


def typing_lines():
    out, x, y = [], 60, 246
    n = len(TYPING)
    for i, line in enumerate(TYPING):
        line = " ".join(line.split())  # SVG collapses runs of spaces
        w = round(len(line) * 10.9) + 8  # base width: line 0 stays readable if animation is off
        s, e = i / n, (i + 1) / n
        span = e - s
        t_type, t_hold = s + span * 0.45, s + span * 0.9
        key, vals = [0.0], [0]
        for k, v in ((s, 0), (t_type, w), (t_hold, w), (e, 0)):
            if k > key[-1]:
                key.append(round(k, 4))
                vals.append(v)
            else:
                vals[-1] = v
        if key[-1] < 1:
            key.append(1.0)
            vals.append(0)
        kt = ";".join(str(k) for k in key)
        wv = ";".join(str(v) for v in vals)
        cx = ";".join(str(x + v) for v in vals)
        # discrete: each interval [k_j, k_j+1) shows value j → cursor visible for the line's whole window
        op = ";".join("1" if s <= k < e else "0" for k in key)
        out.append(f"""
    <clipPath id="clip{i}"><rect x="{x}" y="{y - 22}" height="30" width="{w if i == 0 else 0}">
      <animate attributeName="width" values="{wv}" keyTimes="{kt}" dur="{CYCLE}s" repeatCount="indefinite"/>
    </rect></clipPath>
    <text x="{x}" y="{y}" clip-path="url(#clip{i})" font-family="{MONO}" font-size="18" fill="{TEXT}"><tspan fill="{CYAN}">{escape(line.split('→')[0].rstrip())}</tspan><tspan fill="{MUTED}"> → </tspan>{escape(line.split('→')[1].strip())}</text>
    <rect x="{x}" y="{y - 17}" width="10" height="21" rx="1.5" fill="{VIOLET}" opacity="0">
      <animate attributeName="x" values="{cx}" keyTimes="{kt}" dur="{CYCLE}s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="{op}" keyTimes="{kt}" dur="{CYCLE}s" repeatCount="indefinite" calcMode="discrete"/>
    </rect>""")
    return "".join(out)


def node(x, y, w, label, accent):
    return (
        f'<g><rect x="{x}" y="{y - NH / 2}" width="{w}" height="{NH}" rx="8" '
        f'fill="#111827" stroke="{accent}" stroke-opacity="0.75"/>'
        f'<circle cx="{x + 12}" cy="{y}" r="3" fill="{accent}"/>'
        f'<text x="{x + 22}" y="{y + 4.5}" font-family="{MONO}" font-size="12.5" fill="{TEXT}">{label}</text></g>'
    )


def wire(i, d, color):
    dur = 2.2 + (i % 3) * 0.5
    return (
        f'<path id="e{i}" d="{d}" fill="none" stroke="{color}" stroke-opacity="0.28" stroke-width="1.5"/>'
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.5" class="flow" style="animation-duration:{dur}s"/>'
        f'<circle r="3.2" fill="{color}"><animateMotion dur="{dur}s" begin="-{i * 0.35}s" repeatCount="indefinite">'
        f'<mpath href="#e{i}"/></animateMotion></circle>'
    )


def diagram():
    label, fx, fy, fw = FRONT
    bx, by, bw, bh = BACK
    parts = [
        # Spring Boot container
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="12" fill="#0E1424" stroke="{VIOLET}" '
        f'stroke-opacity="0.55" stroke-dasharray="4 4"/>',
        f'<text x="{bx + 16}" y="{by + 22}" font-family="{MONO}" font-size="12" fill="{VIOLET}">spring boot</text>',
        # frontend -> backend over REST
        wire(0, f"M{fx + fw},{fy} L{bx},{fy}", CYAN),
        f'<text x="{(fx + fw + bx) / 2}" y="{fy - 8}" text-anchor="middle" font-family="{MONO}" font-size="10" fill="{MUTED}">REST</text>',
    ]
    for i, (mod, infra) in enumerate(EDGES, start=1):
        iy, color = INFRA[infra]
        parts.append(wire(i, curve(MX + MW, MODULES[mod], IX, iy), color))
    parts.append(node(fx, fy, fw, label, CYAN))
    for mod, y in MODULES.items():
        parts.append(node(MX, y, MW, mod, VIOLET))
    for name, (y, color) in INFRA.items():
        parts.append(node(IX, y, IW, name, color))
    return "\n    ".join(parts)


def header():
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="340" viewBox="0 0 1200 340" role="img" aria-label="{NAME} - {TAGLINE}">
  <title>{NAME} - {TAGLINE}</title>
  <defs>
    <linearGradient id="name" x1="0" x2="1" y1="0" y2="0">
      <stop offset="0" stop-color="{VIOLET}"/><stop offset="0.55" stop-color="{CYAN}"/><stop offset="1" stop-color="{PINK}"/>
    </linearGradient>
    <radialGradient id="orbA"><stop offset="0" stop-color="{VIOLET}" stop-opacity="0.45"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>
    <radialGradient id="orbB"><stop offset="0" stop-color="{CYAN}" stop-opacity="0.30"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></radialGradient>
    <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" fill="none" stroke="{GRID}" stroke-width="1"/>
    </pattern>
    <clipPath id="card"><rect width="1200" height="340" rx="20"/></clipPath>
    <style>
      .orb {{ animation: drift 14s ease-in-out infinite alternate; }}
      .orb2 {{ animation-duration: 18s; animation-direction: alternate-reverse; }}
      @keyframes drift {{ from {{ transform: translate(0,0); }} to {{ transform: translate(60px,30px); }} }}
      .flow {{ stroke-dasharray: 6 10; animation: dash linear infinite; }}
      @keyframes dash {{ to {{ stroke-dashoffset: -64; }} }}
      .blink {{ animation: blink 1.1s steps(1) infinite; }}
      @keyframes blink {{ 50% {{ opacity: 0; }} }}
      .pulse {{ animation: pulse 2s ease-out infinite; transform-origin: 69px 296px; }}
      @keyframes pulse {{ from {{ transform: scale(1); opacity: .7; }} to {{ transform: scale(2.6); opacity: 0; }} }}
    </style>
  </defs>
  <g clip-path="url(#card)">
    <rect width="1200" height="340" fill="{BG}"/>
    <rect width="1200" height="340" fill="url(#grid)" opacity="0.55"/>
    <circle class="orb" cx="260" cy="70" r="260" fill="url(#orbA)"/>
    <circle class="orb orb2" cx="980" cy="300" r="280" fill="url(#orbB)"/>
  </g>
  <rect x="0.5" y="0.5" width="1199" height="339" rx="19.5" fill="none" stroke="{BORDER}"/>

  <g>
    <text x="60" y="76" font-family="{MONO}" font-size="16" fill="{MUTED}"><tspan fill="{GREEN}">peter@hcmc</tspan>:<tspan fill="{CYAN}">~</tspan>$ whoami <tspan class="blink" fill="{MUTED}">▋</tspan></text>
    <text x="56" y="152" font-family="{SANS}" font-size="72" font-weight="800" letter-spacing="-1.5" fill="url(#name)">{NAME}</text>
    <text x="60" y="194" font-family="{SANS}" font-size="22" fill="#C3CCDC">{escape(TAGLINE)}</text>
  </g>
  {typing_lines()}
  <circle class="pulse" cx="69" cy="296" r="5" fill="{GREEN}"/>
  <circle cx="69" cy="296" r="5" fill="{GREEN}"/>
  <text x="84" y="301" font-family="{SANS}" font-size="15" fill="{MUTED}">Ho Chi Minh City, Vietnam  ·  open to interesting problems</text>

  <text x="660" y="62" font-family="{MONO}" font-size="13" fill="{MUTED}">// PeNet - my event-sourced social network</text>
    {diagram()}
  <text x="660" y="298" font-family="{MONO}" font-size="13" fill="{MUTED}">event-sourced · context-aware · cache-friendly</text>
</svg>
"""


def footer():
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="120" viewBox="0 0 1200 120" role="img" aria-label="Thanks for stopping by">
  <title>Thanks for stopping by</title>
  <defs>
    <linearGradient id="line" x1="0" x2="1"><stop offset="0" stop-color="{VIOLET}" stop-opacity="0"/><stop offset="0.5" stop-color="{CYAN}"/><stop offset="1" stop-color="{PINK}" stop-opacity="0"/></linearGradient>
    <style>
      .scan {{ animation: scan 6s ease-in-out infinite alternate; }}
      @keyframes scan {{ from {{ transform: translateX(-380px); }} to {{ transform: translateX(380px); }} }}
    </style>
  </defs>
  <rect x="200" y="40" width="800" height="1.5" fill="{BORDER}"/>
  <rect class="scan" x="480" y="39" width="240" height="3.5" rx="2" fill="url(#line)"/>
  <text x="600" y="86" text-anchor="middle" font-family="{MONO}" font-size="16" fill="{MUTED}">thanks for stopping by  <tspan fill="{CYAN}">·</tspan>  let's connect if we could build something special.</text>
</svg>
"""


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    (OUT / "header.svg").write_text(header(), encoding="utf-8")
    (OUT / "footer.svg").write_text(footer(), encoding="utf-8")
    print("wrote assets/header.svg, assets/footer.svg")
