#!/usr/bin/env python3
"""Build the animated SVG cards used by the GitHub profile README.

The cards are generated, not hand-drawn: this script fetches a few public
GitHub statistics and the latest commits, renders every card for the dark and
the light theme and writes them to an output directory. The workflow in
`.github/workflows/profile.yml` runs it on a schedule and publishes the
result to the `output` branch, which is where the README points its images.

    GITHUB_TOKEN=... python3 scripts/build_profile.py --out dist
    python3 scripts/build_profile.py --out dist --offline   # built-in snapshot

Only the standard library is used, so the workflow needs no setup step. Every
illustration is drawn with characters. The ASCII portrait is made once from a
photo by `scripts/make_portrait.py` and pasted in below.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #

USER = os.environ.get("GITHUB_USER", "youssefkaroud")
STUDIO = "youssefkaroud/yo"  # the pixel studio whose lamp and radio the hero's status line mirrors
STATIONS = (
    ("104.8", "tunis lo-fi chill"),
    ("88.4", "sidi bou said synth"),
    ("96.2", "midnight code beats"),
    ("101.5", "medina jazz & rain"),
)
NAME = "Youssef Karoud"
TAGLINE = "software engineer · biomedical foundation"
STATUS = "finishing a software engineering degree · open to roles"
MOTTO = "Precision, care and reliability."
EMAIL = ""  # set an address to add an "email" row to the contact card

WHOAMI = [
    ("name", "Youssef Karoud"),
    ("role", "software engineer"),
    ("foundation", "biomedical engineering"),
    ("location", "Ariana, Tunisia"),
    ("focus", "backend · machine learning · devices"),
    ("status", "open to software engineering roles"),
]

NOW = [
    "finishing my degree in software",
    "building AlphaEvolve Studio",
    "open to software engineering roles",
]

STACK = [
    ("languages", "teal", ["Python", "Java", "JavaScript", "SQL"]),
    ("data", "violet", ["scikit-learn", "pandas", "statsmodels", "Jupyter"]),
    ("backend", "blue", ["REST APIs", "SQLite", "Docker"]),
    ("ci", "amber", ["GitHub Actions", "Linux", "Git", "pytest"]),
    ("cloud", "rose", ["AWS CloudFormation", "Cloud Foundations"]),
    ("devices", "green", ["ESP32", "PlatformIO", "MQTT", "I2C"]),
]

# 10-fold cross-validation RMSE of the regression track (lower is better).
CORONARY = [
    ("linear", 0.8808, "teal"),
    ("KRR", 0.9206, "muted"),
    ("N-W", 1.0488, "muted"),
    ("KRR*", 0.8745, "dim"),
]

MODULES = [
    ("M1", "sonar · actuators"),
    ("M2", "imu · compass"),
    ("M3", "pressure · depth"),
    ("M4", "water temperature"),
]

# Echoes on the sonar scope: bearing in degrees, distance as a fraction of the range.
BLIPS = ((42, 0.62), (151, 0.84), (268, 0.4))

# Tube radius of the ASCII torus (the ring radius is 2).
TUBE = 0.7

# --------------------------------------------------------------------------- #
# Themes
# --------------------------------------------------------------------------- #

DARK = {
    "name": "dark",
    "bg": "#0d1117",
    "bg2": "#0e1c1d",
    "bar": "#161b22",
    "line": "#21262d",
    "edge": "#30363d",
    "text": "#e6edf3",
    "muted": "#8b949e",
    "dim": "#6e7681",
    "teal": "#5eead4",
    "amber": "#fbbf24",
    "green": "#4ade80",
    "rose": "#fb7185",
    "violet": "#a78bfa",
    "blue": "#60a5fa",
    "grid": "#2dd4bf",
    "grid_op": "0.055",
    "glow": "#2dd4bf",
    "spot": "0.13",
    "scan": "#000000",
    "scan_op": "0.2",
    "chip": "#161b22",
    # Torus tones: unlit, mid and lit.
    "donut": ["#2dd4bf", "#5eead4", "#ccfbf1"],
    # The portrait is plain grey text. Its tone curve: gain, then gamma. The gain
    # pushes the skin to the densest characters, so the face reads as a lit shape.
    "portrait": "#c9d1d9",
    "portrait_tone": (2.3, 1.2),
    # The neck fades out below the chin: first row, last level, curve.
    "portrait_fade": (0.80, 0.45, 1.0),
}

LIGHT = {
    "name": "light",
    "bg": "#ffffff",
    "bg2": "#f1f8f7",
    "bar": "#f6f8fa",
    "line": "#d8dee4",
    "edge": "#d0d7de",
    "text": "#1f2328",
    "muted": "#59636e",
    "dim": "#6e7781",
    "teal": "#0f766e",
    "amber": "#b45309",
    "green": "#16a34a",
    "rose": "#e11d48",
    "violet": "#7c3aed",
    "blue": "#2563eb",
    "grid": "#0f766e",
    "grid_op": "0.06",
    "glow": "#14b8a6",
    "spot": "0.1",
    "scan": "#000000",
    "scan_op": "0.03",
    "chip": "#f6f8fa",
    "donut": ["#99f6e4", "#2dd4bf", "#0f766e"],
    # Ink on paper: the gamma thins the skin, so the hair, eyes and mouth carry the likeness.
    "portrait": "#3d444d",
    "portrait_tone": (1.0, 1.8),
    "portrait_fade": None,
}

MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

# --------------------------------------------------------------------------- #
# ASCII portrait: paste the output of scripts/make_portrait.py here
# --------------------------------------------------------------------------- #

PORTRAIT = [
    "..............................................",
    "..............................................",
    "..................667777......................",
    ".............5577667777999887.................",
    "..........5566644431223544578888..............",
    "........34543210000110201011135788............",
    ".......13310000000000000000000003465..........",
    "......3310000000000029aea9a6300001253.........",
    ".....1530000005lqljouFKLLJHCvkc7212365........",
    "....132300003jCHFGCCGKMLKNMNLHyf523145........",
    "....3101203ftDGIIHHFGIGGGHIHHHCykd50154.......",
    "...1300038kxABBABBDBBEEECEEEEEFHCj60013.......",
    "...100004mADAzyBCEGHGHJJILLHEEFHHwd00033......",
    "...100008tzAABEIJKMMJLMLMNNPOMLJHAf00022......",
    "...00001kvBvvxwAsuEHFIHEDAqga989kBz40003......",
    "...00000so300000004grwwqd4003chieasj0002......",
    "...00006xddnvuqkca9erwxsidb9eloqyyyy0002......",
    "....000exnvl6000014gwKPJna0400202lzI6002......",
    "....200lzqf56b8679etALTOBsea8chhirDJk00bp.....",
    "..kl800rBxxuoigglwBzBLSSJGEzqlnvGMMLz00ij.....",
    "..hcn00zxAHKLLLNMJBAFKSUQICJOQRSRNKHI5nwf.....",
    "..lmCj7ywBILOOPLApGLIKLNLOMntGOQQOLDFplAr.....",
    "...tthoruyFJJGwjlmqgfsstc9lpojvFHGEBACmtx.....",
    "...uuiuqqsxAzreoxyqlifffinyECqfqxquvwAEBA.....",
    "...uvCvqlnqwserwCGEzvsrsvzGLJCwgurpsuyJJC.....",
    "...uzDEsnpqsrhspwmb7ab89bb68khmlsrptvyBzA.....",
    "....yyxrpppruqmc00rAzPBPNJs83gsvwrsvwxyx......",
    "........pptqrvttsilpwBxBBxqnwxvursut..........",
    "........ooprnpstttsppqponmpuzytppqtt..........",
    ".........ponlnqsvsqrnkilnqtwxvqnmqr...........",
    ".........ppnllnqtuvxwyBCBDFBxunmnpp...........",
    ".........onnllkoruyBBEGFEDAwtpklsr............",
    "..........nmkllkoruvxxzwmnonkijrvr............",
    "..........pqmfhkjkkklnnd4eeefimpsq............",
    "..........njjia79bdcbabcbacdegkpsq............",
]

# --------------------------------------------------------------------------- #
# Offline snapshot, used by --offline and when the API cannot be reached
# --------------------------------------------------------------------------- #

# Latest commits: (sha, repository, message), newest first.
LOG = [
    ("724f179", "alphaevolve-studio", "Raise IsolationUnavailable when unshare is missing (#40)"),
    (
        "34b67b1",
        "alphaevolve-studio",
        "State the README's evidence, host prerequisites and platform scope as settled (#33)",
    ),
    (
        "ba7571b",
        "alphaevolve-studio",
        "Review fixes: checkout resolution, dry-run safety, readiness gates, credential scrubbing, idempotent solve, docs and audits (#26)",
    ),
    ("68605e1", "PROJECT_ML", "Merge pull request #6 from manoumanou680-lang/arena/9e6b28b9-project-ml"),
    ("ec5b163", "PROJECT_ML", "Fix CI runner compatibility with Python 3.11.11"),
    ("0c34192", "PROJECT_ML", "Harden prediction service and reproducible training"),
    (
        "3154f80",
        "alphaevolve-studio",
        "Windows through WSL 2, the gate stated as a rule, and two corrected commit references (#24)",
    ),
    (
        "725ea67",
        "alphaevolve-studio",
        "Record the seat benchmark, name the copyright holder, and steady a racy test (#23)",
    ),
    ("dfa28ff", "alphaevolve-studio", "Model seats, a documentation refresh, and a sharper front page (#22)"),
    (
        "de4d5fd",
        "alphaevolve-studio",
        "Pin the jail image, cover a second Docker Engine in the gate, and enforce the formatter (#21)",
    ),
    (
        "bf6880e",
        "alphaevolve-studio",
        "Improve the default search, run the adversarial matrix on Docker, and correct the operating-point table (#20)",
    ),
    ("c1a545b", "alphaevolve-studio", "Make the benchmark's clear items self-contained (#19)"),
    ("c491558", "alphaevolve-studio", "Keep every measurement report, and measure larger seat candidates (#18)"),
    (
        "9b3c708",
        "alphaevolve-studio",
        "Measure seat candidates one job each, with operating points and a quantized backend (#17)",
    ),
    ("7d235dc", "alphaevolve-studio", "Raise the search's limit to 5000 yes/no switches (#16)"),
    ("cb6a188", "alphaevolve-studio", "Add a second example for a new user: a study plan for three days (#15)"),
    ("507dcdc", "alphaevolve-studio", "Add a first example for a new user: a tree of asterisks (#14)"),
    (
        "c02c017",
        "alphaevolve-studio",
        "Installable CLI, lint and type checks, an accessibility gate, and a sharper seat benchmark (#13)",
    ),
    (
        "d9b7604",
        "alphaevolve-studio",
        "Seat groundwork: what a runner can reach, and how well candidate models read documentation (#12)",
    ),
    ("b7634ae", "alphaevolve-studio", "Compare every in-container score claim with the controller (#11)"),
    (
        "20fdd2a",
        "alphaevolve-studio",
        "Correct seven doc/code drifts, pin the diagram labels, raise the Python floor (#10)",
    ),
    ("6ff0a42", "alphaevolve-studio", "Bump version to 0.2.0 for first release"),
    ("67c2b6f", "alphaevolve-studio", "Use structured issue forms for all three templates (#9)"),
    ("164ff0a", "alphaevolve-studio", "Correct the REST bridge operation count from 17 to 18 (#8)"),
]

# Contribution grid: 7 weekdays x 52 weeks, level 0-4, "-" for a day that has not started.
WEEKS = [
    "0000000000000000000000000000000000000000000000000230",
    "0000000000000000000000000000000000000000000000000420",
    "0000000000000000000000000000000000000000000000000400",
    "0000000000000000000000000000000000000000000000000400",
    "0000000000000000000000000000000000000000000000000302",
    "0000000000000000000000000000000000000000100000000200",
    "000000000000000000000000000000000000000000000001010-",
]


def snapshot() -> dict:
    return {
        "repos": 4,
        "stars": 6,
        "commits": 144,
        "prs": 32,
        "issues": 0,
        "streak": 1,
        "best": 9,
        "total": 183,
        "days": [0, 2, 0, 0, 0, 0, 0, 0, 0, 7, 30, 47, 29, 20, 10, 6, 13, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 10],
        "langs": [("Jupyter Notebook", 46.2), ("Python", 38.4), ("JavaScript", 5.8), ("Java", 5.7), ("Other", 4.0)],
        "weeks": list(WEEKS),
        "log": [{"sha": sha, "repo": repo, "msg": msg} for sha, repo, msg in LOG],
        # The pixel studio (STUDIO) as last seen: lamp on, third station.
        "lamp": True,
        "radio": 2,
    }


# --------------------------------------------------------------------------- #
# Small SVG helpers
# --------------------------------------------------------------------------- #

PAD = 7  # transparent margin on the left and right of every card
PAD_B = 8  # transparent margin below every card


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def n(v: float) -> str:
    """Format a number for an SVG attribute."""
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def k(v: float) -> str:
    """Format a keyTime between 0 and 1."""
    return f"{v:.4f}"


def tw(s: str, size: float) -> float:
    """Nominal width of a monospace string (0.6 em per character)."""
    return len(s) * size * 0.6


def text(x, y, s, size=12, fill="#fff", weight=400, anchor="start") -> str:
    """A monospace text run. textLength pins the advance so every font fits."""
    a = [
        f'x="{n(x)}"',
        f'y="{n(y)}"',
        f'font-family="{MONO}"',
        'xml:space="preserve"',
        f'font-size="{n(size)}"',
        f'fill="{fill}"',
    ]
    if weight != 400:
        a.append(f'font-weight="{weight}"')
    if anchor != "start":
        a.append(f'text-anchor="{anchor}"')
    if len(s) > 1:
        a.append(f'textLength="{n(tw(s, size))}" lengthAdjust="spacing"')
    return f"<text {' '.join(a)}>{esc(s)}</text>"


def run(x, y, parts, size=11) -> str:
    """Several coloured words on one line: [(text, colour, weight), ...]."""
    out = []
    for i, (s, fill, weight) in enumerate(parts):
        out.append(text(x, y, s, size, fill, weight))
        if i < len(parts) - 1:
            x += tw(s, size) + size * 0.6
    return "".join(out)


def tag(x, y, label, t, colour, size=11) -> tuple[str, float]:
    """A bracketed label, [label], with the brackets in the category colour."""
    w = tw(label, size) + 2 * size * 0.6
    svg = (
        text(x, y, "[", size, t[colour], 700)
        + text(x + size * 0.6, y, label, size, t["text"])
        + text(x + tw(label, size) + size * 0.6, y, "]", size, t[colour], 700)
    )
    return svg, w


def spans(row, x, y, fills) -> str:
    """One line of text from [(character, kind), ...]; kind picks a colour from `fills`."""
    runs: list[list] = []
    for ch, kind in row:
        if runs and runs[-1][1] == kind:
            runs[-1][0] += ch
        else:
            runs.append([ch, kind])
    body = "".join(f'<tspan fill="{fills[kind]}">{esc(s)}</tspan>' if kind else esc(s) for s, kind in runs)
    return f'<text x="{n(x)}" y="{n(y)}" xml:space="preserve">{body}</text>'


def cursor(x, y, t, size=12, begin=0.0) -> str:
    """A block cursor that blinks once `begin` seconds have passed."""
    return (
        f'<rect x="{n(x)}" y="{n(y - size + 1)}" width="{n(size * 0.62)}" height="{n(size + 3)}" '
        f'fill="{t["teal"]}"><animate attributeName="opacity" calcMode="discrete" values="1;0;1" '
        f'keyTimes="0;0.5;1" dur="1.06s" begin="{n(begin)}s" repeatCount="indefinite"/></rect>'
    )


def note(x, y, fill) -> str:
    """A quaver, drawn rather than typed so that it shows in every font."""
    return (
        f'<g fill="{fill}"><ellipse cx="{n(x + 2.4)}" cy="{n(y - 1.7)}" rx="2.3" ry="1.7" '
        f'transform="rotate(-20 {n(x + 2.4)} {n(y - 1.7)})"/>'
        f'<path d="M{n(x + 4)} {n(y - 1.9)}V{n(y - 8.6)}q3.6 0.9 3.1 3.9q-0.8-1.7-3.1-2.2z"/></g>'
    )


def live_dot(cx, cy, t, r=3.5) -> str:
    return (
        f'<circle cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}" fill="{t["green"]}">'
        f'<animate attributeName="opacity" values="1;0.25;1" dur="1.6s" repeatCount="indefinite"/></circle>'
    )


def frame(w, h, t, bar=26) -> str:
    """Card background, title bar, scanlines and border."""
    return "".join(
        [
            f'<rect width="{w}" height="{h}" rx="14" fill="url(#bg)"/>',
            f'<rect width="{w}" height="{h}" rx="14" fill="url(#grid)"/>',
            f'<rect width="{w}" height="{h}" rx="14" fill="url(#spot)"/>',
            f'<path d="M0 14a14 14 0 0 1 14-14h{w - 28}a14 14 0 0 1 14 14v{bar - 14}h-{w}z" fill="{t["bar"]}"/>',
            f'<path d="M0 {bar}H{w}" stroke="{t["line"]}"/>',
            f'<rect width="{w}" height="{h}" rx="14" fill="url(#scan)"/>',
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="13.5" fill="none" stroke="{t["edge"]}"/>',
        ]
    )


def common_defs(t) -> str:
    return f"""<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["bg"]}"/><stop offset="1" stop-color="{t["bg2"]}"/></linearGradient>
<radialGradient id="spot" cx="0.06" cy="0" r="0.95"><stop offset="0" stop-color="{t["glow"]}" stop-opacity="{t["spot"]}"/><stop offset="1" stop-color="{t["glow"]}" stop-opacity="0"/></radialGradient>
<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="{t["grid"]}" stroke-opacity="{t["grid_op"]}"/></pattern>
<pattern id="scan" width="4" height="3" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="{t["scan"]}" fill-opacity="{t["scan_op"]}"/></pattern>
</defs>"""


def blur_filter(fid, x, y, w, h, std, merge=False) -> str:
    merge_nodes = '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>' if merge else ""
    return (
        f'<filter id="{fid}" filterUnits="userSpaceOnUse" x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}">'
        f'<feGaussianBlur stdDeviation="{n(std)}" result="b"/>{merge_nodes}</filter>'
    )


def document(w, h, title, t, body, extra_defs="") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{esc(title)}">\n'
        f"<title>{esc(title)}</title>\n{common_defs(t)}{extra_defs}\n{body}\n</svg>\n"
    )


def card_document(w, h, title, t, body, extra_defs="", side="both") -> str:
    """Wrap a card with the transparent margins that create the grid gaps.

    side is the place of the card in a two-card row: "left" or "right" keeps
    the margin on the inner edge only, so the row is exactly as wide as a
    full-width card and its outer edges line up with the hero.
    """
    left = PAD if side in ("both", "right") else 0
    right = PAD if side in ("both", "left") else 0
    inner = f'<g transform="translate({left} 0)">{body}</g>'
    return document(w + left + right, h + PAD_B, title, t, inner, extra_defs)


# --------------------------------------------------------------------------- #
# Character art
# --------------------------------------------------------------------------- #

FONT = {
    "Y": ("#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "),
    "O": (" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
    "U": ("#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
    "S": (" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "),
    "E": ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"),
    "F": ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#    "),
    "K": ("#   #", "#  # ", "# #  ", "##   ", "# #  ", "#  # ", "#   #"),
    "A": (" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"),
    "R": ("#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"),
    "D": ("#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "),
}


def ascii_name(s, x, y, size, line, t):
    """The name in 5x7 character glyphs. Returns (all rows for the glow, one entry per letter)."""
    cell = size * 0.6
    glow, letters = [], []
    for ch in s.upper():
        if ch != " ":
            glyph = FONT[ch]
            letters.append((x, glyph))
            glow += [text(x, y + r * line, row, size, t["glow"]) for r, row in enumerate(glyph)]
        x += cell * (3 if ch == " " else 6)
    return "".join(glow), letters


def frames(frames_, x, y, size, line, fills, dur) -> str:
    """Play rows of characters as an animation: one frame is visible at a time.

    A frame is a list of rows; a row is a string or a list of (character, kind)
    pairs, where kind picks a colour from `fills`.
    """
    count = len(frames_)
    out = [f'<g font-family="{MONO}" font-size="{n(size)}" xml:space="preserve" fill="{fills[0]}">']
    for i, rows in enumerate(frames_):
        body = []
        for r, row in enumerate(rows):
            if isinstance(row, str):
                row = [(ch, 0) for ch in row]
            while row and row[-1] == (" ", 0):
                row = row[:-1]
            if not row:
                continue
            body.append(spans(row, x, y + r * line + size * 0.8, fills))
        if i == 0:
            anim = (
                f'<animate attributeName="opacity" calcMode="discrete" values="1;0" '
                f'keyTimes="0;{k(1 / count)}" dur="{n(dur)}s" repeatCount="indefinite"/>'
            )
        else:
            anim = (
                f'<animate attributeName="opacity" calcMode="discrete" values="0;1;0" '
                f'keyTimes="0;{k(i / count)};{k((i + 1) / count)}" dur="{n(dur)}s" repeatCount="indefinite"/>'
            )
        out.append(f'<g opacity="{1 if i == 0 else 0}">{anim}{"".join(body)}</g>')
    out.append("</g>")
    return "".join(out)


def donut_frames(cols, rows, count, cell_w, cell_h):
    """Frames of a spinning torus, projected the way donut.c does it.

    The torus is a ring of radius 2 with a tube of radius 0.7, lit from above
    and drawn with a depth buffer. It stays tilted between 2 and 23 degrees,
    so the hole is always open, while the tilt direction turns once per loop;
    the last frame then flows into the first. The scale follows the largest
    radius the torus reaches on screen, so no frame is cut by the grid.
    """
    ramp = ".,-~:;=!*#$@"
    tube = [(math.sin(a), math.cos(a)) for a in (i * 0.1 for i in range(63))]
    ring = [(math.sin(b), math.cos(b)) for b in (i * 0.025 for i in range(251))]

    def project(sa, ca, sb, cb, sj, cj, si, ci):
        """Screen x and y, depth and light of one point of the torus."""
        r = TUBE * cj + 2
        t = r * si * ca - TUBE * sj * sa
        light = -((cj * ci * sb + t * cb) + (cj * si * sa + sj * ca))
        return r * ci * cb - t * sb, r * ci * sb + t * cb, r * si * sa + TUBE * sj * ca, light

    tilt0, tilt1 = 0.22, 0.18
    angles = []
    for i in range(count):
        phase = 2 * math.pi * i / count
        a = tilt0 + tilt1 * math.sin(phase)
        angles.append((math.sin(a), math.cos(a), math.sin(phase), math.cos(phase)))

    reach = 0.0
    for sa, ca, sb, cb in angles:
        for sj, cj in tube[::3]:
            for si, ci in ring[::8]:
                px, py, z, _ = project(sa, ca, sb, cb, sj, cj, si, ci)
                reach = max(reach, math.hypot(px, py) / (z + 5))
    scale = (min(cols * cell_w, rows * cell_h) / 2 - 2) / (reach * 1.03)

    out = []
    for sa, ca, sb, cb in angles:
        buf = [[(" ", 0)] * cols for _ in range(rows)]
        depth = [[0.0] * cols for _ in range(rows)]
        for sj, cj in tube:
            for si, ci in ring:
                px, py, z, light = project(sa, ca, sb, cb, sj, cj, si, ci)
                d = 1.0 / (z + 5.0)
                x = int(cols / 2 + d * px * scale / cell_w)
                y = int(rows / 2 + d * py * scale / cell_h)
                if 0 <= y < rows and 0 <= x < cols and d > depth[y][x]:
                    depth[y][x] = d
                    shade = min(11, int(8 * light)) if light > 0 else 0
                    buf[y][x] = (ramp[shade], shade // 4)
        out.append(buf)
    return out


def donut(t, x, y, cols=40, rows=18, size=7.2, count=60, dur=6.0) -> str:
    """The spinning ASCII torus from donut.c (Andy Sloane, 2006)."""
    return frames(donut_frames(cols, rows, count, size * 0.6, size), x, y, size, size, t["donut"], dur)


def radar_frames(cols, rows, count, cell_w, cell_h, radius, blips):
    """Frames of a sonar scope: rim, crosshair, a sweep with a fading trail and echoes."""
    cx, cy = (cols - 1) / 2, (rows - 1) / 2
    tau = 2 * math.pi

    def stroke(dx, dy):
        if abs(dx) < 0.42 * abs(dy):
            return "|"
        if abs(dy) < 0.42 * abs(dx):
            return "-"
        return "/" if dx * dy < 0 else "\\"

    out = []
    for i in range(count):
        sweep = tau * i / count
        grid = [[(" ", 0)] * cols for _ in range(rows)]
        for r in range(rows):
            for c in range(cols):
                dx, dy = (c - cx) * cell_w, (r - cy) * cell_h
                dist = math.hypot(dx, dy)
                if dist > radius + 0.5 * cell_w:
                    continue
                behind = (sweep - math.atan2(dx, -dy)) % tau
                if dist > radius - 0.5 * cell_w:
                    cell = (stroke(dx, dy), 0)
                elif behind < 0.16:
                    cell = (stroke(dx, dy), 1)
                elif behind < 1.1:
                    cell = (":" if behind < 0.55 else ".", 0)
                elif (abs(dx) < 0.5 * cell_w or abs(dy) < 0.5 * cell_h) and (c + r) % 2 == 0:
                    cell = (".", 0)
                else:
                    continue
                grid[r][c] = cell
        for bearing, frac in blips:
            ang = math.radians(bearing)
            c = round(cx + frac * radius * math.sin(ang) / cell_w)
            r = round(cy - frac * radius * math.cos(ang) / cell_h)
            behind = (sweep - ang) % tau
            grid[r][c] = ("*", 1) if behind < 0.3 else ("o", 0) if behind < 1.3 else (".", 0)
        out.append(grid)
    return out


def radar(t, x, y, cols=27, rows=16, size=6.2, count=24, dur=4.0) -> str:
    radius = (cols - 1) * size * 0.6 / 2
    return frames(
        radar_frames(cols, rows, count, size * 0.6, size, radius, BLIPS), x, y, size, size, [t["teal"], t["amber"]], dur
    )


def snake(t, s, x, y, size=11.5, line=13.5, length=9, step=0.065) -> str:
    """A text-mode snake that eats the contribution grid one week at a time.

    The head runs down a week, up the next, and so on; a cell disappears when
    the head reaches it. The snake enters from the left and leaves on the
    right, so the loop restarts on an empty grid.
    """
    grid = s["weeks"]
    cols, rows = len(grid[0]), len(grid)
    cell = 2 * size * 0.6
    glyphs = ("..", "::", "++", "**", "##")
    base = y + size * 0.8

    # Head positions: off-screen left, the grid, off-screen right.
    track = [(-3 * length + i, 0) for i in range(3 * length)]
    for c in range(cols):
        order = list(range(rows)) if c % 2 == 0 else list(range(rows - 1, -1, -1))
        track += [(c, r) for r in order]
        if c < cols - 1:
            track.append((c + 1, order[-1]))
    track += [(cols + i, track[-1][1]) for i in range(2 * length)]
    steps = len(track) - length
    dur = steps * step

    out = [f'<g font-family="{MONO}" font-size="{n(size)}" xml:space="preserve" fill="{t["dim"]}">']
    for r in range(rows):
        for c in range(cols):
            level = grid[r][c]
            if level == "-":
                continue
            eat = 2 * length + c * (rows + 1) + (r if c % 2 == 0 else rows - 1 - r)
            fill = "" if level == "0" else f' fill="{t["teal"]}"'
            out.append(
                f'<text x="{n(x + c * cell)}" y="{n(base + r * line)}"{fill} '
                f'textLength="{n(cell)}" lengthAdjust="spacing">{glyphs[int(level)]}'
                f'<animate attributeName="opacity" calcMode="discrete" values="1;0;1" '
                f'keyTimes="0;{k(eat / steps)};1" dur="{n(dur)}s" repeatCount="indefinite"/></text>'
            )
    out.append(
        f'<clipPath id="snakeclip"><rect x="{n(x)}" y="{n(y)}" width="{n(cols * cell)}" '
        f'height="{n(rows * line)}"/></clipPath><g clip-path="url(#snakeclip)">'
    )
    for j in range(length - 1, -1, -1):
        cells = track[length - j : length - j + steps]
        xs = ";".join(str(round(x + c * cell)) for c, _ in cells)
        ys = ";".join(str(round(base + r * line)) for _, r in cells)
        head = j == 0
        weight = ' font-weight="700"' if head else ""
        out.append(
            f'<text x="{round(x + cells[0][0] * cell)}" y="{round(base + cells[0][1] * line)}" '
            f'fill="{t["amber"] if head else t["teal"]}"{weight} '
            f'textLength="{n(cell)}" lengthAdjust="spacing">{"@@" if head else "oo"}'
            f'<animate attributeName="x" calcMode="discrete" values="{xs}" dur="{n(dur)}s" repeatCount="indefinite"/>'
            f'<animate attributeName="y" calcMode="discrete" values="{ys}" dur="{n(dur)}s" repeatCount="indefinite"/></text>'
        )
    out.append("</g></g>")
    return "".join(out)


RAMP = " .'`-,:~_^;!*r+/()|?lcvi][Ljzxtf1}JY{CuInIowhkZaX$mpqbduO#08QB@"
CODES = ".0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!#"


def portrait(t, x, y, cell_w=5.5, line=8.6) -> str:
    """The ASCII portrait: one text row per line, in a single grey.

    PORTRAIT holds a brightness level per cell (see scripts/make_portrait.py).
    The dark theme draws a lit face on a dark screen, so lighter cells get
    denser characters; the light theme draws ink on paper, so darker cells
    do. RAMP is ordered by measured ink coverage, from a full stop to "@".
    The characters are small, so they are drawn at 36px inside a scaled
    group: a browser that enforces a minimum font size cannot inflate the
    grid.
    """
    dark = t["name"] == "dark"
    fade = t["portrait_fade"]
    gain, gamma = t["portrait_tone"]
    scale, size = 0.25, 9.1
    top = len(RAMP) - 2
    out = [
        f'<g transform="translate({n(x)} {n(y)}) scale({scale})" font-family="{MONO}" '
        f'font-size="{n(size / scale)}" xml:space="preserve" fill="{t["portrait"]}">'
    ]
    for r, row in enumerate(PORTRAIT):
        drop = 1.0
        if dark and fade:
            start, end, power = fade
            at = r / (len(PORTRAIT) - 1)
            if at > start:
                drop = 1.0 - (1.0 - end) * ((at - start) / (1.0 - start)) ** power
        chars = []
        for ch in row:
            level = CODES.index(ch)
            if level == 0:
                chars.append(" ")
                continue
            light = (level - 1) / (len(CODES) - 2)
            if dark:
                shade = min(1.0, light * gain) ** gamma * drop
            else:
                shade = min(1.0, (1.0 - light) ** gamma * gain)
            chars.append(RAMP[1 + int(round(shade * top))])
        out.append(
            f'<text x="0" y="{n((r * line + line * 0.78) / scale)}" '
            f'textLength="{n(len(row) * cell_w / scale)}" lengthAdjust="spacing">{esc("".join(chars))}</text>'
        )
    out.append("</g>")
    return "".join(out)


def commit_log(t, s, x, y, width, rows=11, size=10):
    """A scrolling `git log --graph --oneline` made of the latest commits."""
    entries = s.get("log") or []
    if not entries:
        return text(x, y + size, "no commits found", size, t["dim"])
    # Repeat the list when it is shorter than the window, so the loop stays seamless.
    track = entries * math.ceil(rows / len(entries))
    cell, line = size * 0.6, 12
    repo_w = min(20, max(len(e["repo"]) for e in entries))
    room = int(width // cell) - (11 + repo_w)
    # The window starts below the descenders of the line above and ends above the next one.
    out = [
        f'<clipPath id="logclip"><rect x="{n(x - 2)}" y="{n(y + 1.5)}" width="{n(width + 4)}" '
        f'height="{n(rows * line + 1)}"/></clipPath>',
        f'<path d="M{n(x + cell / 2)} {n(y + 1)}V{n(y + (rows - 1) * line + 1)}" stroke="{t["amber"]}" '
        f'stroke-opacity="0.28" stroke-width="1"/>',
    ]
    lines = []
    for entry in track + track[:rows]:
        repo, msg = entry["repo"], entry["msg"]
        if len(repo) > repo_w:
            repo = repo[: repo_w - 1] + "…"
        if len(msg) > room:
            msg = msg[: room - 1].rstrip() + "…"
        lines.append(
            text(x, y + size, "*", size, t["amber"], 700)
            + text(x + 2 * cell, y + size, entry["sha"], size, t["teal"])
            + text(x + 10 * cell, y + size, repo, size, t["muted"])
            + text(x + (11 + repo_w) * cell, y + size, msg, size, t["text"])
        )
        y += line
    step, hold = 1.3, 1.0
    total = len(track) * step
    values, times = ["0 0"], ["0"]
    for i in range(len(track)):
        values.append(f"0 {n(-i * line)}")
        times.append(k((i * step + hold) / total))
        values.append(f"0 {n(-(i + 1) * line)}")
        times.append(k((i + 1) * step / total))
    out.append(
        f'<g clip-path="url(#logclip)"><g>{"".join(lines)}'
        f'<animateTransform attributeName="transform" type="translate" values="{";".join(values)}" '
        f'keyTimes="{";".join(times)}" dur="{n(total)}s" repeatCount="indefinite"/></g></g>'
    )
    return "".join(out)


# --------------------------------------------------------------------------- #
# Cards
# --------------------------------------------------------------------------- #


def hero(t, s):
    W, H, BAR = 800, 406, 30
    o = [frame(W, H, t, BAR)]

    # Tab bar, with the live counters on the right.
    o.append(f'<rect x="10" y="6" width="86" height="18" rx="4" fill="{t["teal"]}"/>')
    o.append(text(19, 19, "0:profile*", 11, t["bg"], 700))
    o.append(text(110, 19, "1:projects", 11, t["muted"]))
    o.append(text(188, 19, "2:stack", 11, t["muted"]))
    x = 500
    for label, value in (("repos", s["repos"]), ("commits", s["commits"]), ("prs", s["prs"])):
        o.append(text(x, 19, label, 10, t["dim"]))
        x += tw(label, 10) + 6
        o.append(text(x, 19, str(value), 11, t["text"], 700))
        x += tw(str(value), 11) + 16
    o.append(text(760, 19, "live", 11, t["muted"], anchor="end"))
    o.append(live_dot(772, 15, t, 4))

    # Name in character glyphs: the letters power on one by one, the glow breathes.
    size, line, y0 = 9.5, 10.9, 60
    glow, letters = ascii_name(NAME, 40, y0, size, line, t)
    o.append(
        f'<g filter="url(#soft)" opacity="0.3">{glow}'
        f'<animate attributeName="opacity" values="0.3;0.75;0.3" dur="5s" repeatCount="indefinite"/></g>'
    )
    power_on = 1.2
    for i, (px, glyph) in enumerate(letters):
        rows = "".join(text(px, y0 + r * line, row, size, t["text"]) for r, row in enumerate(glyph))
        delay = i * 0.05
        if delay:
            values = "0;0;1;0.3;1"
            times = f"0;{k(delay / power_on)};{k((delay + 0.15) / power_on)};{k((delay + 0.3) / power_on)};1"
        else:
            values, times = "0;1;0.3;1", "0;0.125;0.25;1"
        o.append(
            f'<g><animate attributeName="opacity" dur="{n(power_on)}s" values="{values}" keyTimes="{times}"/>{rows}</g>'
        )
    o.append(text(40, 150, TAGLINE, 14, t["muted"]))

    # Command and its output, typed once when the card loads.
    o.append(run(40, 176, [("$", t["teal"], 700), ("cat", t["amber"], 700), ("status.txt", t["text"], 400)], 14))
    size, y = 13, 197
    width = tw(STATUS, size)
    o.append(
        f'<clipPath id="type"><rect x="40" y="{y - size - 4}" width="{n(width)}" height="{size + 10}">'
        f'<animate attributeName="width" values="0;0;{n(width)}" keyTimes="0;0.4;1" dur="1.6s" fill="freeze"/>'
        f"</rect></clipPath>"
    )
    o.append(f'<g clip-path="url(#type)">{text(40, y, STATUS, size, t["text"])}</g>')
    o.append(
        f'<g><animateTransform attributeName="transform" type="translate" '
        f'values="-{n(width)} 0;-{n(width)} 0;0 0" keyTimes="0;0.4;1" dur="1.6s" fill="freeze"/>'
        f"{cursor(40 + width + 5, y, t, size, begin=1.6)}</g>"
    )

    # Latest commits, as a scrolling git log.
    o.append(
        run(40, 222, [("$", t["teal"], 700), ("git", t["amber"], 700), ("log --graph --oneline", t["text"], 400)], 11)
    )
    o.append(commit_log(t, s, 40, 232, 450, rows=12))

    # ASCII portrait in its own pane.
    px0, py0, pw, ph = 510, 42, 272, 334
    o.append(
        f'<rect x="{px0}" y="{py0}" width="{pw}" height="{ph}" rx="8" fill="{t["bg"]}" fill-opacity="0.55" '
        f'stroke="{t["edge"]}"/>'
    )
    o.append(text(px0 + 10, py0 + 16, "~/avatar.txt", 9, t["dim"]))
    o.append(text(px0 + pw - 10, py0 + 16, f"{len(PORTRAIT[0])}x{len(PORTRAIT)}", 9, t["dim"], anchor="end"))
    o.append(portrait(t, px0 + 8, py0 + 22))

    # Status line, borrowed from the pixel studio (STUDIO): how active the week
    # was, what its radio plays, whether its lamp is on, and when this page was built.
    o.append(f'<path d="M0 {H - 20}H{W}V{H - 14}a14 14 0 0 1-14 14H14a14 14 0 0 1-14-14z" fill="{t["bar"]}"/>')
    o.append(f'<path d="M0 {H - 20}H{W}" stroke="{t["line"]}"/>')
    y = H - 6
    o.append(live_dot(31, y - 3.5, t, 3))
    week = sum(s["days"][-7:])
    energy = "coding_flow" if week >= 20 else "active" if week >= 5 else "chilling" if week else "sleeping"
    freq, station = STATIONS[s["radio"]]
    lamp = "lamp: on" if s["lamp"] else "lamp: off"
    o.append(run(41, y, [("@" + USER, t["teal"], 700), ("//", t["dim"], 400), (energy, t["text"], 400)], 9.5))
    x = 296
    o.append(note(x, y, t["amber"]))
    x += 9.5
    for label, fill, weight in (
        (f"{freq} fm", t["amber"], 700),
        (f"[{station}]", t["muted"], 400),
        ("·", t["dim"], 400),
        (lamp, t["green"] if s["lamp"] else t["dim"], 400),
    ):
        o.append(text(x, y, label, 9.5, fill, weight))
        x += tw(label, 9.5) + 5.7
    sync, cat = "sync: " + s["stamp"], "=-.-=" if energy == "sleeping" else "=^.^="
    o.append(text(772, y, sync, 9.5, t["dim"], anchor="end"))
    o.append(text(772 - tw(sync, 9.5) - 12 - tw(cat, 9.5), y, cat, 9.5, t["amber"]))

    defs = blur_filter("soft", 0, 0, W, H, 5)
    return document(W, H + PAD_B, f"{NAME} - {TAGLINE}", t, "".join(o), defs)


def card_bar(t, w, left, right=None):
    """Title bar of a project card: index, path and an optional tag."""
    o = [text(14, 18, left[0], 11, t["amber"], 700), text(36, 18, left[1], 11, t["muted"])]
    if right:
        o.append(text(w - 14, 18, right, 11, t["dim"], anchor="end"))
    return "".join(o)


def link_hint(x, y, t):
    return text(x, y, "↗", 14, t["teal"], 700)


def alphaevolve(t, s, side="both"):
    W, H = 486, 240
    o = [frame(W, H, t), card_bar(t, W, ("01", "~/alphaevolve-studio"), "v0.2.0"), link_hint(W - 30, 48, t)]
    o.append(text(20, 60, "AlphaEvolve Studio", 19, t["text"], 700))
    for i, line in enumerate(
        (
            "Workbench to author, validate and score optimization tasks,",
            "with a provenance ledger and a closed execution gate.",
        )
    ):
        o.append(text(20, 82 + i * 17, line, 12, t["muted"]))
    o.append(donut(t, 16, 102))
    x = 196
    for i, label in enumerate(("Python", "Java", "SQLite", "Docker", "GitHub Actions")):
        if i == 4:
            x = 196
        svg, w = tag(x, 122 + (i // 4) * 24, label, t, "teal")
        o.append(svg)
        x += w + 6.6
    for i, (key, value) in enumerate((("license", "Apache-2.0"), ("release", "v0.2.0"))):
        o.append(text(196, 180 + i * 18, key, 10.5, t["dim"]))
        o.append(text(262, 180 + i * 18, value, 10.5, t["text"]))
    o.append(text(196, 226, "after donut.c (Andy Sloane, 2006)", 9, t["dim"]))
    return card_document(W, H, "AlphaEvolve Studio: workbench for optimization tasks", t, "".join(o), side=side)


def coronary(t, s, side="both"):
    W, H = 300, 240
    o = [frame(W, H, t), card_bar(t, W, ("02", "~/heart-disease-kernel-vs-logistic")), link_hint(W - 30, 48, t)]
    o.append(text(16, 56, "Coronary severity", 17, t["text"], 700))
    o.append(text(16, 76, "Kernel vs logistic regression on 920", 11.5, t["muted"]))
    o.append(text(16, 92, "patients from four centres.", 11.5, t["muted"]))
    o.append(text(16, 108, "Python · scikit-learn · statsmodels", 9.5, t["dim"]))
    o.append(text(16, 128, "10-fold CV RMSE · lower is better", 9.5, t["dim"]))
    size, cw, span = 10.5, 6.3, 20
    for i, (label, value, colour) in enumerate(CORONARY):
        y = 148 + i * 15
        filled = max(1, round((value - 0.8) / 0.25 * span))
        o.append(text(16, y, label.ljust(7), size, t["muted"]))
        o.append(text(16 + 7 * cw, y, "#" * filled, size, t[colour], 700))
        o.append(text(16 + (7 + filled) * cw, y, "-" * (span - filled), size, t["dim"]))
        o.append(text(16 + (7 + span + 1) * cw, y, f"{value:.3f}", size, t["text"], 700))
    o.append(text(16, 212, "* tuned KRR collapses back to linear", 9, t["dim"]))
    o.append(run(16, 229, [(">", t["teal"], 700), ("linear wins: p = 0.0039, 0.0020", t["text"], 400)], 10))
    return card_document(
        W, H, "Coronary severity prediction: kernel versus logistic regression", t, "".join(o), side=side
    )


def submarine(t, s, side="both"):
    W, H = 300, 240
    o = [frame(W, H, t), card_bar(t, W, ("03", "~/marina-the-submarine")), link_hint(W - 30, 48, t)]
    o.append(text(16, 56, "Submarine IoT", 17, t["text"], 700))
    o.append(text(W - 16, 55, "[ESP32 ROV]", 10, t["green"], anchor="end"))
    o.append(text(16, 78, "Four-module underwater vehicle:", 11.5, t["muted"]))
    o.append(text(16, 94, "firmware, simulation, telemetry.", 11.5, t["muted"]))
    o.append(radar(t, 12, 104))
    for i, (key, value) in enumerate(MODULES):
        y = 124 + i * 17
        o.append(text(126, y, key, 10, t["amber"], 700))
        o.append(text(148, y, value, 10, t["text"]))
    o.append(run(16, 214, [("bus", t["dim"], 400), ("I2C · SDA 21 · SCL 22", t["text"], 400)], 9.5))
    o.append(run(16, 230, [("stack", t["dim"], 400), ("ESP32 · PlatformIO · MQTT", t["text"], 400)], 9.5))
    return card_document(W, H, "Submarine IoT: four-module ESP32 underwater vehicle", t, "".join(o), side=side)


def whoami(t, s, side="both"):
    W, H = 486, 240
    o = [frame(W, H, t)]
    o.append(run(14, 18, [("$", t["teal"], 700), ("whoami", t["muted"], 400)]))
    o.append(text(W - 26, 18, "available", 11, t["muted"], anchor="end"))
    o.append(live_dot(W - 16, 14, t, 3.5))
    for i, (key, value) in enumerate(WHOAMI):
        y = 58 + i * 21
        o.append(text(20, y, key, 13, t["teal"]))
        o.append(text(124, y, value, 13, t["text"]))
    o.append(cursor(124 + tw(WHOAMI[-1][1], 13) + 6, 163, t, 13, begin=0.8))
    o.append(text(20, 187, "." * 67, 11, t["dim"]))
    o.append(run(20, 212, [(">", t["teal"], 700), (MOTTO, t["muted"], 400)], 13))
    return card_document(W, H, f"{NAME}: {WHOAMI[1][1]} with a biomedical foundation", t, "".join(o), side=side)


def stack(t, s, side="both"):
    W, H = 486, 354
    o = [frame(W, H, t)]
    o.append(run(14, 18, [("$", t["teal"], 700), ("cat", t["amber"], 700), ("stack.yml", t["muted"], 400)]))
    for i, (key, colour, labels) in enumerate(STACK):
        y = 61 + i * 38
        o.append(text(20, y, key, 11.5, t["teal"]))
        x = 108
        for label in labels:
            svg, w = tag(x, y, label, t, colour)
            o.append(svg)
            x += w + 6.6
    o.append(f'<path d="M20 280H{W - 20}" stroke="{t["line"]}"/>')
    o.append(run(20, 303, [("$", t["teal"], 700), ("ls", t["amber"], 700), ("certs/", t["muted"], 400)]))
    o.append(text(20, 328, "[ok]", 12, t["green"], 700))
    o.append(text(58, 328, "AWS Academy Graduate - Cloud Foundations", 12, t["text"]))
    o.append(text(W - 20, 328, "Dec 2026", 11, t["muted"], anchor="end"))
    return card_document(W, H, "Stack: languages, data, backend, CI, cloud and devices", t, "".join(o), side=side)


def now_contact(t, s, side="both"):
    W, H, GAP = 300, 170, 14
    o = [frame(W, H, t)]
    o.append(run(14, 18, [("$", t["teal"], 700), ("now", t["muted"], 400)]))
    for i, line in enumerate(NOW):
        y = 58 + i * 22
        o.append(text(16, y, ">", 11.5, t["teal"], 700))
        o.append(text(28, y, line, 11.5, t["text"]))
    o.append(text(16, 136, "$", 11.5, t["teal"], 700))
    o.append(cursor(28, 136, t, 11.5, begin=0.4))

    c = [frame(W, H, t)]
    c.append(run(14, 18, [("$", t["teal"], 700), ("contact", t["muted"], 400)]))
    c.append(live_dot(W - 18, 14, t, 3.5))
    rows = [("linkedin", "in/youssef-karoud"), ("github", f"@{USER}")]
    rows.append(("email", EMAIL) if EMAIL else ("location", "Ariana, Tunisia"))
    for i, (key, value) in enumerate(rows):
        y = 58 + i * 24
        c.append(text(16, y, key, 12, t["teal"]))
        c.append(text(88, y, value, 12, t["text"]))
    c.append(run(16, 144, [(">", t["teal"], 700), ("let me know what you are building", t["muted"], 400)], 11))
    body = "".join(o) + f'<g transform="translate(0 {H + GAP})">{"".join(c)}</g>'
    return card_document(W, H * 2 + GAP, "Now and contact", t, body, side=side)


def stats(t, s):
    W, H = 800, 240
    o = [frame(W, H, t)]
    o.append(run(14, 18, [("$", t["teal"], 700), ("stats", t["amber"], 700), (f"--user {USER}", t["muted"], 400)]))
    o.append(text(W - 14, 18, f"updated {s['updated']}", 11, t["dim"], anchor="end"))

    def big(x, label, value, unit, colour):
        out = [text(x, 52, label, 10, t["dim"]), text(x, 96, str(value), 38, t[colour], 700)]
        if unit:
            out.append(text(x + tw(str(value), 38) + 8, 96, unit, 14, t["muted"]))
        return "".join(out)

    def pair(x, y, key, value):
        return text(x, y, key, 10.5, t["dim"]) + text(x + tw(key, 10.5) + 8, y, str(value), 14, t["text"], 700)

    o.append(big(24, "COMMITS · LAST 12 MONTHS", s["commits"], "", "teal"))
    o.append(pair(24, 128, "repos", s["repos"]) + pair(120, 128, "stars", s["stars"]))
    o.append(big(280, "CURRENT STREAK", s["streak"], "day" if s["streak"] == 1 else "days", "amber"))
    o.append(
        pair(280, 128, "best", f"{s['best']} day" if s["best"] == 1 else f"{s['best']} days")
        + pair(390, 128, "prs", s["prs"])
    )
    o.append(f'<path d="M256 42V136M520 42V136" stroke="{t["line"]}"/>')

    # Languages as text bars.
    o.append(text(544, 52, "LANGUAGES", 10, t["dim"]))
    span, cw = 14, 6.6
    for i, (name, pct) in enumerate(s["langs"][:5]):
        y = 72 + i * 17
        filled = min(span, max(1, round(pct / 100 * span))) if pct >= 1 else 0
        o.append(text(544, y, name, 11, t["text"] if i < 4 else t["muted"]))
        o.append(text(652, y, "#" * filled, 11, t["teal"] if i < 2 else t["muted"], 700))
        o.append(text(652 + filled * cw, y, "-" * (span - filled), 11, t["dim"]))
        o.append(text(786, y, f"{pct:.1f}%", 11, t["text"] if i < 4 else t["muted"], anchor="end"))

    # Last 28 days as a text histogram: a column of hashes per day.
    o.append(f'<path d="M24 156H776" stroke="{t["line"]}"/>')
    o.append(text(24, 175, "ACTIVITY · LAST 28 DAYS", 9.5, t["dim"]))
    days = s["days"][-28:]
    top = max(max(days), 1)
    levels, size = 5, 10
    for level in range(1, levels + 1):
        row = "".join("### " if count and math.ceil(count / top * levels) >= level else "    " for count in days)
        o.append(
            f'<text x="24" y="{n(194 + (levels - level) * 9)}" font-family="{MONO}" font-size="{size}" '
            f'xml:space="preserve" fill="{t["teal"]}" textLength="{n(len(row) * size * 0.6)}" '
            f'lengthAdjust="spacing">{row}</text>'
        )
    return document(W, H + PAD_B, f"GitHub statistics for {USER}", t, "".join(o))


def snake_card(t, s):
    W = 800
    size, line = 11.5, 13.5
    cols = len(s["weeks"][0])
    grid_w, grid_h = cols * 2 * size * 0.6, len(s["weeks"]) * line
    x, y = (W - grid_w) / 2, 42
    H = round(y + grid_h + 34)
    o = [frame(W, H, t)]
    o.append(run(14, 18, [("$", t["teal"], 700), ("contributions", t["amber"], 700), ("--snake", t["muted"], 400)]))
    o.append(text(W - 14, 18, f"updated {s['updated']}", 11, t["dim"], anchor="end"))
    o.append(snake(t, s, x, y, size, line))
    ly = y + grid_h + 19
    o.append(text(x, ly, "less", 10.5, t["dim"]))
    lx = x + tw("less ", 10.5)
    for i, glyph in enumerate(("..", "::", "++", "**", "##")):
        o.append(text(lx, ly, glyph, 10.5, t["dim"] if i == 0 else t["teal"]))
        lx += tw(glyph + " ", 10.5)
    o.append(text(lx, ly, "more", 10.5, t["dim"]))
    o.append(text(x + grid_w, ly, f"{s['total']} contributions in the last year", 10.5, t["muted"], anchor="end"))
    return document(W, H + PAD_B, "Contribution graph eaten by a snake", t, "".join(o))


# Place of each card in its two-card row (see card_document).
SIDE = {
    "alphaevolve": "left",
    "coronary": "right",
    "submarine": "left",
    "whoami": "right",
    "stack": "left",
    "now-contact": "right",
}

CARDS = {
    "hero": hero,
    "alphaevolve": alphaevolve,
    "coronary": coronary,
    "submarine": submarine,
    "whoami": whoami,
    "stack": stack,
    "now-contact": now_contact,
    "stats": stats,
    "snake": snake_card,
}

# --------------------------------------------------------------------------- #
# GitHub statistics
# --------------------------------------------------------------------------- #

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      totalCount
      nodes { stargazerCount languages(first: 12, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount date } }
      }
    }
  }
}
"""

LOG_ENTRIES = 24


def levels(counts) -> list[int]:
    """Contribution levels 0-4, by quartile of the days that have contributions."""
    active = sorted(c for c in counts if c)
    if not active:
        return [0] * len(counts)

    def quartile(p):
        pos = p * (len(active) - 1)
        lo = int(pos)
        hi = min(lo + 1, len(active) - 1)
        return active[lo] + (active[hi] - active[lo]) * (pos - lo)

    q1, q2, q3 = quartile(0.25), quartile(0.5), quartile(0.75)
    return [0 if not c else 1 + (c > q1) + (c > q2) + (c > q3) for c in counts]


def summarise(user: dict) -> dict:
    repos = user["repositories"]
    contrib = user["contributionsCollection"]
    calendar = contrib["contributionCalendar"]
    days = [d["contributionCount"] for w in calendar["weeks"] for d in w["contributionDays"]]

    # A streak survives a day that is not over yet: skip empty days at the end.
    i = len(days) - 1
    while i >= 0 and days[i] == 0:
        i -= 1
    streak = 0
    while i >= 0 and days[i] > 0:
        streak += 1
        i -= 1
    best = run = 0
    for count in days:
        run = run + 1 if count else 0
        best = max(best, run)

    sizes: dict[str, int] = {}
    for repo in repos["nodes"]:
        for edge in repo["languages"]["edges"]:
            sizes[edge["node"]["name"]] = sizes.get(edge["node"]["name"], 0) + edge["size"]
    total = sum(sizes.values()) or 1
    ranked = sorted(sizes.items(), key=lambda kv: -kv[1])
    langs = [(name, 100 * size / total) for name, size in ranked[:4]]
    langs.append(("Other", 100 - sum(pct for _, pct in langs)))

    # The contribution grid: 7 weekdays x 52 weeks, the most recent week last.
    today = dt.date.today().isoformat()
    counts: list[int] = []
    future: list[bool] = []
    for week in calendar["weeks"][-52:]:
        cells = week["contributionDays"]
        counts += [c["contributionCount"] for c in cells] + [0] * (7 - len(cells))
        future += [c["date"] > today for c in cells] + [True] * (7 - len(cells))
    counts = [0] * (52 * 7 - len(counts)) + counts
    future = [True] * (52 * 7 - len(future)) + future
    lv = levels(counts)
    grid = ["".join("-" if future[c * 7 + r] else str(lv[c * 7 + r]) for c in range(52)) for r in range(7)]

    return {
        "repos": repos["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos["nodes"]),
        "commits": contrib["totalCommitContributions"],
        "prs": contrib["totalPullRequestContributions"],
        "issues": contrib["totalIssueContributions"],
        "streak": streak,
        "best": best,
        "total": calendar["totalContributions"],
        "days": days[-28:],
        "langs": langs,
        "weeks": grid,
    }


def fetch_stats(user: str, token: str) -> dict:
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"][0]["message"])
    return summarise(payload["data"]["user"])


def fetch_log(user: str, token: str) -> list[dict]:
    """The latest commits authored by the user, newest first, without the profile repository."""
    query = urllib.parse.urlencode({"q": f"author:{user} sort:author-date-desc", "per_page": 40})
    request = urllib.request.Request(
        f"https://api.github.com/search/commits?{query}",
        headers={
            "Authorization": f"bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-cards",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    entries = []
    for item in payload["items"]:
        repo = item["repository"]["name"]
        if repo.lower() == user.lower():
            continue
        entries.append({"sha": item["sha"][:7], "repo": repo, "msg": item["commit"]["message"].split("\n")[0]})
    return entries[:LOG_ENTRIES]


def fetch_studio(token: str) -> dict:
    """The lamp and the radio station of the pixel studio (see STUDIO).

    The studio keeps its state in a public file, so the status line follows
    it. The state seen when the snapshot was written is used when the file
    cannot be read.
    """
    request = urllib.request.Request(
        f"https://api.github.com/repos/{STUDIO}/contents/assets/state.json",
        headers={
            "Authorization": f"bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-cards",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
        state = json.loads(base64.b64decode(payload["content"]))
        return {"lamp": bool(state["lampOn"]), "radio": int(state["radioIndex"]) % len(STATIONS)}
    except (urllib.error.URLError, RuntimeError, KeyError, ValueError, TypeError):
        return {"lamp": True, "radio": 2}


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the profile README cards.")
    parser.add_argument("--out", default="dist", help="output directory (default: dist)")
    parser.add_argument("--offline", action="store_true", help="use the built-in snapshot, no API call")
    args = parser.parse_args()

    stats_data = snapshot()
    if not args.offline:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            print("GITHUB_TOKEN is not set (use --offline for the snapshot)", file=sys.stderr)
            return 1
        try:
            stats_data = fetch_stats(USER, token)
            stats_data["log"] = fetch_log(USER, token)
        except (urllib.error.URLError, RuntimeError, KeyError, ValueError) as error:
            print(f"GitHub API request failed, using the snapshot: {error}", file=sys.stderr)
            stats_data = snapshot()
        stats_data.update(fetch_studio(token))
    now = dt.datetime.now(dt.UTC)
    stats_data["updated"] = now.strftime("%Y-%m-%d")
    stats_data["stamp"] = now.strftime("%Y-%m-%d %H:%M utc")

    os.makedirs(args.out, exist_ok=True)
    for theme in (DARK, LIGHT):
        for name, build in CARDS.items():
            side = SIDE.get(name)
            svg = build(theme, stats_data, side) if side else build(theme, stats_data)
            path = os.path.join(args.out, f"{name}-{theme['name']}.svg")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(svg)
            print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
