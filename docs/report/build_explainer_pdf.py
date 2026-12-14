"""Builds docs/CraftMind_explained.pdf: the whole project explained, for presenting it (CHANGELOG §57).

Needs reportlab and matplotlib, which are NOT in the project's .venv (the agent doesn't need them):
    python3 -m venv /tmp/pdfenv && /tmp/pdfenv/bin/pip install reportlab matplotlib pillow
    /tmp/pdfenv/bin/python docs/report/build_explainer_pdf.py

Every number in it comes from eval/results/analysis-final (the 40 runs, CHANGELOG §35), eval/results/
analysis-20261214-efficient (full vs efficient, §54), docs/report/report.md, or the run logs quoted in it.
Diagrams and charts are drawn here; the command-page screenshot is .impeccable/review/live-1920.png.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_CENTER  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (CondPageBreak, Image, KeepTogether, PageBreak, Paragraph,  # noqa: E402
                                Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "CraftMind_explained.pdf"
SHOT = ROOT / ".impeccable" / "review" / "live-1920.png"
FIG = Path(tempfile.mkdtemp(prefix="craftmind-explainer-"))

# ---- Look: the command page's Forest & Emerald colours ---------------------------------------------------------
FOREST = "#173b2a"
EMERALD = "#2e9d6a"
MINT = "#e7f4ec"
AMBER = "#d9a441"
AMBER_BG = "#fbf3e0"
RED = "#c0504d"
SLATE = "#4b5563"
LIGHT = "#f3f4f6"
INK = "#1f2933"
BLUE = "#3b6fb6"
C = colors.HexColor

# ---- Fonts: Open Sans and Liberation Mono if present (Fedora), else the PDF built-ins ---------------------------
FONTS = {"body": "Helvetica", "bold": "Helvetica-Bold", "italic": "Helvetica-Oblique", "mono": "Courier",
         "semi": "Helvetica-Bold"}
_candidates = {
    "body": ["/usr/share/fonts/open-sans/OpenSans-Regular.ttf"],
    "bold": ["/usr/share/fonts/open-sans/OpenSans-Bold.ttf"],
    "semi": ["/usr/share/fonts/open-sans/OpenSans-Semibold.ttf"],
    "italic": ["/usr/share/fonts/open-sans/OpenSans-Italic.ttf"],
    "mono": ["/usr/share/fonts/liberation-mono-fonts/LiberationMono-Regular.ttf"],
}
for key, paths in _candidates.items():
    for p in paths:
        if Path(p).exists():
            pdfmetrics.registerFont(TTFont(f"CM-{key}", p))
            FONTS[key] = f"CM-{key}"
            break
if FONTS["body"].startswith("CM-"):
    from reportlab.pdfbase.pdfmetrics import registerFontFamily
    registerFontFamily("CM-body", normal="CM-body", bold=FONTS["bold"], italic=FONTS["italic"], boldItalic=FONTS["bold"])

# ---- Paragraph styles ------------------------------------------------------------------------------------------
S = {
    "body": ParagraphStyle("body", fontName=FONTS["body"], fontSize=10, leading=14.5, textColor=C(INK), spaceAfter=6),
    "h1": ParagraphStyle("h1", fontName=FONTS["bold"], fontSize=21, leading=26, textColor=C(FOREST), spaceBefore=4,
                         spaceAfter=10),
    "h2": ParagraphStyle("h2", fontName=FONTS["bold"], fontSize=13.5, leading=18, textColor=C(FOREST), spaceBefore=10,
                         spaceAfter=5),
    "h3": ParagraphStyle("h3", fontName=FONTS["semi"], fontSize=11, leading=15, textColor=C(EMERALD), spaceBefore=6,
                         spaceAfter=3),
    "small": ParagraphStyle("small", fontName=FONTS["body"], fontSize=8.5, leading=11.5, textColor=C(SLATE)),
    "cell": ParagraphStyle("cell", fontName=FONTS["body"], fontSize=8.8, leading=11.6, textColor=C(INK)),
    "cellb": ParagraphStyle("cellb", fontName=FONTS["bold"], fontSize=8.8, leading=11.6, textColor=C(INK)),
    "cellh": ParagraphStyle("cellh", fontName=FONTS["bold"], fontSize=8.8, leading=11.6, textColor=colors.white),
    "code": ParagraphStyle("code", fontName=FONTS["mono"], fontSize=8.2, leading=10.8, textColor=C(INK)),
    "caption": ParagraphStyle("caption", fontName=FONTS["italic"], fontSize=8.5, leading=11, textColor=C(SLATE),
                              alignment=TA_CENTER, spaceBefore=2, spaceAfter=10),
    "bullet": ParagraphStyle("bullet", fontName=FONTS["body"], fontSize=10, leading=14, textColor=C(INK),
                             leftIndent=14, bulletIndent=3, spaceAfter=3),
    "callout": ParagraphStyle("callout", fontName=FONTS["body"], fontSize=9.6, leading=13.6, textColor=C(INK)),
    "toc1": ParagraphStyle("toc1", fontName=FONTS["semi"], fontSize=10.5, leading=17, textColor=C(INK), leftIndent=4),
    "toc2": ParagraphStyle("toc2", fontName=FONTS["body"], fontSize=9.3, leading=13, textColor=C(SLATE), leftIndent=20),
}


def P(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text, S[style])


def bullets(items: list[str]) -> list[Paragraph]:
    return [Paragraph(t, S["bullet"], bulletText="•") for t in items]


def code_block(text: str, bg: str = LIGHT) -> Table:
    t = Table([[Preformatted(text, S["code"])]], colWidths=[16.4 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(bg)), ("BOX", (0, 0), (-1, -1), 0.4, C("#d1d5db")),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


def callout(title: str, text: str, kind: str = "key") -> Table:
    bg, edge = {"key": (MINT, EMERALD), "warn": (AMBER_BG, AMBER), "say": ("#eaf1fb", BLUE)}[kind]
    body = [P(f"<b>{title}</b>", "callout"), P(text, "callout")] if title else [P(text, "callout")]
    t = Table([[body]], colWidths=[16.4 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(bg)), ("LINEBEFORE", (0, 0), (0, -1), 3, C(edge)),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                           ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t


def table(rows: list[list], widths: list[float], bold_first_col: bool = False, highlight: int | None = None) -> Table:
    data = []
    for i, row in enumerate(rows):
        cells = []
        for j, v in enumerate(row):
            style = "cellh" if i == 0 else ("cellb" if (bold_first_col and j == 0) or i == highlight else "cell")
            cells.append(Paragraph(str(v), S[style]))
        data.append(cells)
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), C(FOREST)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LINEBELOW", (0, 0), (-1, -1), 0.3, C("#d1d5db")), ("TOPPADDING", (0, 0), (-1, -1), 4),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 5),
          ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    for i in range(1, len(rows)):
        if i % 2 == 0:
            st.append(("BACKGROUND", (0, i), (-1, i), C("#f7faf8")))
    if highlight is not None:
        st.append(("BACKGROUND", (0, highlight), (-1, highlight), C(MINT)))
    t.setStyle(TableStyle(st))
    return t


def tiles(items: list[tuple[str, str]]) -> Table:
    """A row of big-number tiles."""
    big = ParagraphStyle("tile", fontName=FONTS["bold"], fontSize=20, leading=25, textColor=C(EMERALD))
    cells = [[Paragraph(num, big), Paragraph(label, S["small"])] for num, label in items]
    w = 16.4 / len(items)
    t = Table([cells], colWidths=[w * cm] * len(items))
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(MINT)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LINEAFTER", (0, 0), (-2, -1), 2, colors.white), ("TOPPADDING", (0, 0), (-1, -1), 8),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    return t


def figure(path: Path, width_cm: float, caption: str) -> KeepTogether:
    from PIL import Image as PILImage
    w, h = PILImage.open(path).size
    img = Image(str(path), width=width_cm * cm, height=width_cm * cm * h / w)
    return KeepTogether([img, P(caption, "caption")])


# ---- Diagrams (matplotlib) --------------------------------------------------------------------------------------
def box(ax, x, y, w, h, text, fc=MINT, ec=EMERALD, fs=9, bold=False, tc=INK, lw=1.4, r=0.06):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.02,rounding_size={r}", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, a, b, color=SLATE, style="-|>", lw=1.4, rad=0.0, ls="-"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=13, color=color, lw=lw,
                                 connectionstyle=f"arc3,rad={rad}", linestyle=ls))


def new_ax(w, h):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def save(fig, name) -> Path:
    p = FIG / f"{name}.png"
    fig.savefig(p, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return p


def fig_architecture() -> Path:
    fig, ax = new_ax(11, 6.4)
    # Agent side
    ax.add_patch(FancyBboxPatch((0.2, 0.3), 4.6, 5.8, boxstyle="round,pad=0.02,rounding_size=0.12", fc="#f7faf8",
                                ec=FOREST, lw=1.8))
    ax.text(2.5, 5.8, "AGENT  (Python 3)", ha="center", fontsize=11, fontweight="bold", color=FOREST)
    ax.text(2.5, 5.5, "agent/  - the 'brain': decides what to do", ha="center", fontsize=8, color=SLATE)
    comps = [("Curriculum\nnext task", 4.4), ("Planner\nsteps from recipes", 3.55), ("Code writer\nprompt + LLM", 2.7),
             ("Static checks", 1.95), ("Verifier\nfrom inventory", 1.2)]
    for text, y in comps:
        box(ax, 0.5, y, 2.3, 0.7, text, fs=8.5)
    box(ax, 3.05, 2.7, 1.5, 1.55, "Skill\nlibrary\n(memory)", fc=AMBER_BG, ec=AMBER, fs=8.5)
    box(ax, 3.05, 1.2, 1.5, 1.25, "Self-\ncorrection\n(retry with\nfeedback)", fc=AMBER_BG, ec=AMBER, fs=8)
    box(ax, 0.5, 0.45, 4.05, 0.55, "Logger: every prompt, program, result", fc=LIGHT, ec="#9ca3af", fs=8)
    # LLM
    box(ax, 5.25, 4.75, 1.9, 1.3, "Ollama\nqwen3:4b-instruct\n(local LLM, GPU)", fc="#eaf1fb", ec=BLUE, fs=8.5,
        bold=False)
    arrow(ax, (4.8, 5.4), (5.25, 5.4), color=BLUE, style="<|-|>", lw=1.8)
    ax.text(5.05, 4.45, "prompts and replies:\ncurriculum, planner,\ncode writer", fontsize=7.2, color=BLUE,
            ha="left", va="top")
    # Bridge
    arrow(ax, (4.8, 2.3), (7.25, 2.3), color=FOREST, style="<|-|>", lw=2)
    ax.text(6.02, 2.55, "HTTP bridge", fontsize=8.5, color=FOREST, ha="center", fontweight="bold")
    ax.text(6.02, 1.75, "/observe  /execute\n/rest  /body  /status", fontsize=7.3, color=SLATE, ha="center",
            family="monospace")
    # Bot side
    ax.add_patch(FancyBboxPatch((7.25, 0.3), 3.55, 4.3, boxstyle="round,pad=0.02,rounding_size=0.12", fc="#fdf8ee",
                                ec=AMBER, lw=1.8, linestyle="--"))
    ax.text(9.02, 4.3, "Docker sandbox (read-only, no caps)", ha="center", fontsize=8, color="#8a6d1d")
    ax.text(9.02, 3.95, "BOT  (Node.js + Mineflayer)", ha="center", fontsize=10.5, fontweight="bold", color=FOREST)
    for text, y in [("Perception (sees like a player)", 3.25), ("9 primitives (tools)", 2.55),
                    ("vm: runs generated JS", 1.85), ("Reactive body (reflexes)", 1.15)]:
        box(ax, 7.5, y, 3.05, 0.55, text, fs=8.3, fc="white", ec=AMBER)
    ax.text(9.02, 0.55, "the 'body': acts in the world", ha="center", fontsize=7.8, color=SLATE)
    # Minecraft server
    box(ax, 7.6, 5.0, 2.9, 1.05, "Minecraft server 1.21.1\n(Java, survival, easy)", fc=LIGHT, ec=SLATE, fs=8.5)
    arrow(ax, (9.05, 4.6), (9.05, 5.0), color=SLATE, style="<|-|>", lw=1.6)
    ax.text(9.2, 4.72, "game protocol", fontsize=7, color=SLATE)
    return save(fig, "architecture")


def fig_loop() -> Path:
    fig, ax = new_ax(11, 5.2)
    xs = [0.2, 2.35, 4.5, 6.65, 8.8]
    labels = ["1. Observe\nstate from bot", "2. Curriculum\npicks a task", "3. Planner\nsplits into steps",
              "4. Write code\nfor one step", "5. Static checks\nbefore running"]
    for x, t in zip(xs, labels):
        box(ax, x, 3.45, 1.95, 1.05, t, fs=8.6)
    for a, b in zip(xs, xs[1:]):
        arrow(ax, (a + 1.95, 3.97), (b, 3.97))
    xs2 = [8.8, 6.65, 4.5]
    labels2 = ["6. Bot runs it\n(20 s, sandbox)", "7. Verify from\nthe inventory", "8a. Success:\nsave skill, next step"]
    fcs = [MINT, MINT, "#dff3e6"]
    for x, t, fc in zip(xs2, labels2, fcs):
        box(ax, x, 1.4, 1.95, 1.05, t, fs=8.6, fc=fc)
    arrow(ax, (9.77, 3.45), (9.77, 2.45))
    arrow(ax, (8.8, 1.92), (8.6, 1.92))
    arrow(ax, (6.65, 1.92), (6.45, 1.92))
    box(ax, 6.65, 0.05, 1.95, 0.95, "8b. Failure:\nerror + state back\nto the model", fc=AMBER_BG, ec=AMBER, fs=8.2)
    arrow(ax, (7.62, 1.4), (7.62, 1.0), color=AMBER)
    arrow(ax, (8.6, 0.5), (7.75, 3.45), color=AMBER, rad=0.35, lw=1.6)
    ax.text(9.55, 0.65, "self-correction\n(up to 4 tries per step)", fontsize=7.8, color="#8a6d1d")
    box(ax, 2.35, 1.4, 1.95, 1.05, "Task done?\nverify target\nin inventory", fc=LIGHT, ec=SLATE, fs=8.4)
    arrow(ax, (4.5, 1.92), (4.3, 1.92))
    arrow(ax, (2.35, 1.92), (1.2, 3.45), rad=-0.25)
    ax.text(0.2, 2.35, "next task", fontsize=8, color=SLATE)
    ax.text(2.4, 0.9, "a step that keeps failing → replan from the\ncurrent state (up to 2 times per task)",
            fontsize=7.6, color=SLATE)
    ax.text(5.5, 4.85, "Every program counts against a budget of 150 attempts per run", ha="center", fontsize=8.5,
            color=FOREST, fontweight="bold")
    return save(fig, "loop")


def fig_body() -> Path:
    fig, ax = new_ax(11, 3.6)
    box(ax, 0.2, 2.0, 5.1, 1.35, "DELIBERATIVE LAYER  (the LLM)\nthinks in seconds: 6-12 s to write a program\n"
        "decides WHAT to do: tasks, steps, code", fc="#eaf1fb", ec=BLUE, fs=8.8)
    box(ax, 5.7, 2.0, 5.1, 1.35, "REACTIVE LAYER  (extension A, bot/src/body.js)\nalways on, reacts every game tick\n"
        "keeps the bot ALIVE: fight, flee, eat, swim, dig in", fc=MINT, ec=EMERALD, fs=8.8)
    items = ["fights hostile mobs\nwith best weapon", "sprints away from\ncreepers / when weak",
             "eats when hurt\nor hungry", "swims to land\nwhen out of air", "digs in to hide\nat night / weak",
             "EMERGENCY STOP\n(lava, creeper < 7,\n3+ mobs) -> re-run"]
    w = 10.6 / len(items)
    for i, t in enumerate(items):
        box(ax, 0.2 + i * w + 0.05, 0.15, w - 0.12, 1.25, t, fs=7.6, fc="white" if i < 5 else AMBER_BG,
            ec=EMERALD if i < 5 else AMBER)
    arrow(ax, (5.3, 2.67), (5.7, 2.67), style="<|-|>", color=FOREST)
    arrow(ax, (8.25, 2.0), (8.25, 1.42), color=EMERALD)
    return save(fig, "body")


def fig_tech_tree() -> Path:
    fig, ax = new_ax(11, 2.6)
    chain = [("logs", "#8b6b3e"), ("planks", "#b8935a"), ("crafting\ntable", "#9c6b30"), ("wooden\npickaxe", "#b8935a"),
             ("cobble-\nstone", "#7d7d7d"), ("stone\npickaxe", "#7d7d7d"), ("furnace", "#5f5f5f"),
             ("raw iron\n+ coal", "#c7a58a"), ("iron\ningot", "#cfcfcf"), ("iron\npickaxe", "#cfcfcf"),
             ("diamond", "#4fd1c5")]
    w = 10.7 / len(chain)
    for i, (t, col) in enumerate(chain):
        x = 0.15 + i * w
        box(ax, x, 0.9, w - 0.22, 1.1, t, fc=col, ec=FOREST, fs=7.6, tc="white" if i in (0, 2, 4, 5, 6) else INK,
            bold=True)
        if i:
            arrow(ax, (x - 0.22, 1.45), (x, 1.45), color=FOREST, lw=1.2)
    for i, (label, a, b) in enumerate([("wood age", 0, 3), ("stone age", 4, 6), ("iron age", 7, 9), ("goal", 10, 10)]):
        ax.plot([0.15 + a * w, 0.15 + (b + 1) * w - 0.22], [0.65, 0.65], color=EMERALD, lw=2.2)
        ax.text(0.15 + (a + b + 1) * w / 2 - 0.11, 0.3, label, ha="center", fontsize=8.3, color=FOREST)
    return save(fig, "techtree")


def fig_timeline() -> Path:
    fig, ax = new_ax(11, 2.5)
    phases = [("Nov 16-22", "Day-1 decisions, server,\nbot + bridge, sandbox,\nagent, no-x-ray"),
              ("Nov 23-Dec 3", "reactive body, runner,\nmetrics, extensions A+B,\nfixes from live tests"),
              ("Dec 6-8", "40 runs: 8 configs\nx 5 seeds, stats,\nreport draft"),
              ("Dec 11-14", "efficient mode (PR #1),\nfull vs efficient,\ncommand page")]
    w = 10.6 / len(phases)
    ax.plot([0.2, 10.8], [1.7, 1.7], color=FOREST, lw=2.5)
    for i, (d, t) in enumerate(phases):
        x = 0.2 + i * w + w / 2
        ax.plot(x, 1.7, "o", ms=11, color=EMERALD, mec=FOREST)
        ax.text(x, 2.05, d, ha="center", fontsize=9, fontweight="bold", color=FOREST)
        ax.text(x, 1.25, t, ha="center", va="top", fontsize=7.8, color=INK)
    return save(fig, "timeline")


# ---- Charts (numbers from the analysis folders) ----------------------------------------------------------------
CONFIGS = ["full", "baseline", "no_curriculum", "no_self_correction", "no_skill_library", "ext_no_body",
           "ext_no_body_20s", "ext_no_planner"]
TASKS = [15.4, 10.4, 9.8, 15.0, 14.2, 12.6, 14.4, 6.4]
SUCCESS = [56, 28, 53, 31, 57, 43, 45, 26]
DEATHS = [1.4, 0.8, 1.6, 1.4, 1.6, 3.2, 4.0, 4.2]
SEEDS = ["12345", "67890", "24680", "13579\n(desert)", "97531\n(desert)"]
PER_SEED = [[23, 22, 20, 0, 12], [15, 14, 12, 5, 6], [17, 22, 7, 1, 2], [16, 25, 14, 13, 7], [20, 26, 17, 1, 7],
            [19, 19, 23, 1, 1], [16, 20, 18, 1, 17], [17, 4, 5, 2, 4]]


def style_axes(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#9ca3af")
    ax.spines["bottom"].set_color("#9ca3af")
    ax.tick_params(colors=SLATE, labelsize=8.5)


def chart_ablation() -> Path:
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.9), dpi=200, sharey=True)
    y = list(range(len(CONFIGS)))[::-1]
    for ax, vals, title, fmt in [(axes[0], TASKS, "Tasks succeeded (mean of 5 seeds)", "{:.1f}"),
                                 (axes[1], SUCCESS, "Success rate (%)", "{:.0f}%"),
                                 (axes[2], DEATHS, "Deaths per run (lower is better)", "{:.1f}")]:
        cols = [EMERALD if c == "full" else (RED if c == "ext_no_planner" else "#9cc7b0") for c in CONFIGS]
        ax.barh(y, vals, color=cols, height=0.65)
        for yi, v in zip(y, vals):
            ax.text(v + max(vals) * 0.02, yi, fmt.format(v), va="center", fontsize=8, color=INK)
        ax.set_title(title, fontsize=9.5, color=FOREST, loc="left")
        ax.set_xlim(0, max(vals) * 1.22)
        style_axes(ax)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(CONFIGS, fontsize=8.8)
    fig.tight_layout()
    return save(fig, "ablation")


def chart_heatmap() -> Path:
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=200)
    im = ax.imshow(PER_SEED, cmap="Greens", aspect="auto", vmin=0, vmax=27)
    ax.set_xticks(range(5))
    ax.set_xticklabels(SEEDS, fontsize=8.5)
    ax.set_yticks(range(len(CONFIGS)))
    ax.set_yticklabels(CONFIGS, fontsize=8.8)
    for i, row in enumerate(PER_SEED):
        for j, v in enumerate(row):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=9, color="white" if v > 15 else INK)
    ax.axvline(2.5, color=AMBER, lw=2.5)
    ax.set_title("Tasks succeeded per world seed: the two desert worlds (right of the line) sink every config",
                 fontsize=9.5, color=FOREST, loc="left")
    fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02).ax.tick_params(labelsize=7.5)
    ax.tick_params(colors=SLATE)
    fig.tight_layout()
    return save(fig, "heatmap")


def chart_efficient() -> Path:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.7), dpi=200, gridspec_kw={"width_ratios": [2.3, 1]})
    full = [16, 23, 22, 1, 5]
    eff = [34, 32, 31, 35, 14]
    x = range(5)
    a1.bar([i - 0.2 for i in x], full, width=0.38, color="#9cc7b0", label="full (LLM writes every program)")
    a1.bar([i + 0.2 for i in x], eff, width=0.38, color=EMERALD, label="efficient (templates, LLM only when stuck)")
    for i in x:
        a1.text(i - 0.2, full[i] + 0.6, str(full[i]), ha="center", fontsize=8)
        a1.text(i + 0.2, eff[i] + 0.6, str(eff[i]), ha="center", fontsize=8, fontweight="bold")
    a1.set_xticks(list(x))
    a1.set_xticklabels(SEEDS, fontsize=8.5)
    a1.set_title("Tasks succeeded per seed (same code, same model)", fontsize=9.5, color=FOREST, loc="left")
    a1.legend(fontsize=7.8, frameon=False, loc="upper right")
    a1.set_ylim(0, 44)
    style_axes(a1)
    a2.bar(["full", "efficient"], [216.6, 4.8], color=["#9cc7b0", EMERALD], width=0.55)
    a2.text(0, 222, "216.6", ha="center", fontsize=9)
    a2.text(1, 11, "4.8", ha="center", fontsize=9, fontweight="bold")
    a2.set_title("LLM calls per run", fontsize=9.5, color=FOREST, loc="left")
    a2.set_ylim(0, 250)
    style_axes(a2)
    fig.tight_layout()
    return save(fig, "efficient")


def chart_skill() -> Path:
    fig, ax = plt.subplots(figsize=(8, 2.4), dpi=200)
    labels = ["Skill shown in the prompt", "Saved skill is 1 primitive call", "Programs that CALL a skill"]
    vals = [61, 81, 0]
    ax.barh(labels[::-1], vals[::-1], color=[RED, "#9cc7b0", "#9cc7b0"], height=0.55)
    for i, v in enumerate(vals[::-1]):
        ax.text(v + 1.5, i, f"{v}%", va="center", fontsize=9, fontweight="bold" if v == 0 else "normal")
    ax.set_xlim(0, 100)
    style_axes(ax)
    ax.set_title("Why the skill library had no effect (all 40 runs, eval/skill_usage.py)", fontsize=9.5,
                 color=FOREST, loc="left")
    fig.tight_layout()
    return save(fig, "skills")


# ---- Page furniture --------------------------------------------------------------------------------------------
class Doc(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name in ("h1", "h2"):
            text = flowable.getPlainText()
            level = 0 if flowable.style.name == "h1" else 1
            key = f"h{id(flowable)}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=level > 0)
            self.notify("TOCEntry", (level, text, self.page, key))


def on_page(canvas, doc):
    canvas.saveState()
    if doc.page > 1:
        canvas.setFillColor(C(EMERALD))
        canvas.rect(0, A4[1] - 0.35 * cm, A4[0], 0.35 * cm, fill=1, stroke=0)
        canvas.setFont(FONTS["body"], 8)
        canvas.setFillColor(C(SLATE))
        canvas.drawString(2 * cm, 1.1 * cm, "CraftMind: the project explained")
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"{doc.page}")
    canvas.restoreState()


def cover(story):
    story.append(Spacer(1, 3.2 * cm))
    story.append(P(f'<font color="{EMERALD}" size="12"><b>AGENTIC AI  ·  CLASS PROJECT</b></font>', "body"))
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph('<font size="40" color="%s"><b>CraftMind</b></font>' % FOREST,
                           ParagraphStyle("t", fontName=FONTS["bold"], leading=46)))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph("An LLM agent that teaches itself Minecraft on a laptop: what it is, how every part "
                           "works, what we measured, and how to present it",
                           ParagraphStyle("st", fontName=FONTS["body"], fontSize=15, leading=21, textColor=C(SLATE))))
    story.append(Spacer(1, 1.0 * cm))
    story.append(tiles([("4B", "parameter model, running locally (qwen3:4b-instruct)"),
                        ("40", "experiment runs: 8 configs × 5 worlds"),
                        ("3/5", "worlds reach an iron pickaxe from nothing"),
                        ("45×", "fewer LLM calls in efficient mode")]))
    story.append(Spacer(1, 1.0 * cm))
    story.append(figure(fig_tech_tree(), 16.4, "The goal: climb Minecraft's tech tree from an empty inventory, "
                                               "with no human help."))
    story.append(Spacer(1, 1.6 * cm))
    story.append(P("Team of 3 · 4 weeks · Minecraft Java 1.21.1 · built from the repository as of "
                   "14 December 2026", "small"))
    story.append(PageBreak())


# ---- The content ---------------------------------------------------------------------------------------------------
def build():
    story = []
    cover(story)

    toc = TableOfContents()
    toc.levelStyles = [S["toc1"], S["toc2"]]
    story += [Paragraph("Contents", ParagraphStyle("contents", parent=S["h1"])), toc, PageBreak()]

    # 1 ------------------------------------------------------------------------------------------------------------
    story.append(P("1. The project in one page", "h1"))
    story.append(P("<b>CraftMind is an autonomous agent that plays Minecraft by writing its own programs.</b> "
                   "A language model looks at what the bot can see and has, decides what to get next, breaks that "
                   "into steps, and writes a small JavaScript program for each step. The bot runs the program in the "
                   "real game, and the agent checks the result from the bot's inventory, not from the model's "
                   "opinion. When a program fails, the error goes back to the model, which writes a fixed version. "
                   "Starting from an empty inventory in a new world, it collects wood, makes tools, mines stone, "
                   "smelts iron and, in the best runs, finds diamonds."))
    story.append(P("It follows the design of <b>Voyager</b> (Wang et al., 2023), the best-known Minecraft LLM agent, "
                   "with one big difference: Voyager used GPT-4, a huge hosted model. CraftMind runs on a "
                   "<b>4-billion-parameter model on a laptop with a 4 GB GPU</b>. A model that small makes many more "
                   "mistakes, so the project is really about the question:"))
    story.append(callout("The research question",
                         "When the model is small, which parts of the agent around it make the difference? We built "
                         "the agent, added two parts of our own aimed at a small model's weaknesses, and measured "
                         "the value of each part by switching it off (an <b>ablation study</b>)."))
    story.append(Spacer(1, 6))
    story.append(P("What we found", "h2"))
    story += bullets([
        "<b>Planning in code beats planning in the model.</b> Our recipe-checked planner (extension B) is the most "
        "important part. Without it the agent never makes an iron pickaxe and dies 3 times as often.",
        "<b>Self-correction roughly doubles the success rate</b> (56% vs 31%): feeding errors back works, even "
        "for a small model.",
        "<b>The skill library adds nothing here</b>, and we can explain why: with a good planner each skill is "
        "a single line, and the model never calls them.",
        "<b>The world matters more than any part of the agent:</b> starting in a desert drops tasks from 21.7 to 6.0.",
        "<b>Asking the model less is better.</b> In 'efficient' mode the program for each step comes from a "
        "template and the model is only asked when the bot is stuck: <b>29.2 tasks vs 13.4</b>, diamonds on "
        "2 of 5 worlds, and <b>4.8 LLM calls per run instead of 217</b>.",
        "With 5 worlds per configuration, none of these differences is statistically significant at p &lt; 0.05. "
        "They are consistent directions, and we say so.",
    ])
    story.append(P("Why this is an agentic AI project", "h2"))
    story.append(P("A chatbot answers once. An agent works in a loop: it <b>perceives</b> an environment, "
                   "<b>decides</b> on a goal, <b>plans</b>, <b>acts</b> through tools, <b>observes the outcome</b>, "
                   "<b>reflects</b> on failure and <b>remembers</b> what worked, over hundreds of steps with no human "
                   "in the loop. CraftMind has every one of those parts as a separate, switchable module, which is "
                   "what made it possible to measure them. Section 2 maps each agentic concept to its module."))
    story.append(PageBreak())

    # 2 ------------------------------------------------------------------------------------------------------------
    story.append(P("2. Agentic AI concepts, and where they live in CraftMind", "h1"))
    story.append(P("The vocabulary of agentic AI maps directly onto the code. This table is a good slide on its "
                   "own: it shows that the project is a complete agent, not a prompt."))
    story.append(table([
        ["Agentic concept", "What it means", "In CraftMind", "Where"],
        ["Environment", "The world the agent acts in and gets feedback from",
         "A real Minecraft 1.21.1 server, survival mode: hunger, night, hostile mobs, death", "server/, configs/game.yaml"],
        ["Perception", "Turning raw state into something the model can reason about",
         "An observation: position, health, food, inventory, blocks and mobs <i>it has actually seen</i>",
         "bot/src/perception.js, observe.js"],
        ["Goal setting / autonomy", "Choosing its own next objective",
         "Automatic curriculum: the LLM picks the next 'obtain N item' task from the tech tree",
         "agent/curriculum/"],
        ["Planning / task decomposition", "Breaking a goal into executable sub-goals",
         "Planner: LLM proposes steps, code checks and repairs them with real recipes (extension B)",
         "agent/planner/"],
        ["Tool use / actions", "Calling functions that change the world",
         "9 high-level primitives (mineBlock, craftItem, smeltItem ...) called from generated JavaScript",
         "bot/src/primitives/"],
        ["Code as action", "The model writes a program instead of one action at a time",
         "Each step is a short JS program; Voyager's key idea", "agent/codegen/"],
        ["Guardrails", "Checks before an action is allowed to run",
         "Static checks reject invented APIs, wrong names, bad search directions; sandbox isolates execution",
         "agent/codegen/checks.py, sandbox/"],
        ["Grounded verification", "Judging success from the world, not the model's claim",
         "Verifier compares the inventory before and after", "agent/verifier/"],
        ["Reflection / self-correction", "Using feedback from failure to try again",
         "Error, log, inventory change and recent history go back to the model, up to 4 tries per step",
         "agent/main.py, codegen/prompts.py"],
        ["Memory (long-term)", "Keeping what worked for later",
         "Skill library of verified programs, retrieved into later prompts", "agent/skills/"],
        ["Memory (world)", "Remembering the environment",
         "The bot remembers seen blocks, crafting tables and furnaces", "bot/src/perception.js"],
        ["Hybrid / layered control", "Fast reactive layer under a slow deliberative one",
         "Reactive body (extension A): reflexes run in the bot while the LLM thinks", "bot/src/body.js"],
        ["Human in the loop (optional)", "A person directing the agent",
         "Command page: type 'make an iron pickaxe', watch it on a live map", "ui/"],
        ["Evaluation", "Measuring the agent, not just demoing it",
         "Experiment runner, 40 runs, ablations, exact significance tests", "eval/"],
    ], [3.0, 3.9, 6.3, 3.2], bold_first_col=True))
    story.append(Spacer(1, 8))
    story.append(callout("How to say it in one sentence",
                         "\"CraftMind is a perceive-plan-act-verify-reflect loop, where the LLM is one part among "
                         "many, and we measured how much each of the other parts is worth.\"", "say"))
    story.append(PageBreak())

    # 3 ------------------------------------------------------------------------------------------------------------
    story.append(P("3. Background", "h1"))
    story.append(P("3.1 Why Minecraft?", "h2"))
    story.append(P("Minecraft is a standard testbed for open-ended agents. It has no fixed goal or end, it is "
                   "partially observable (you only see what is around you), it is dangerous (night, monsters, lava, "
                   "drowning, hunger), and progress needs long chains of dependent steps. To make an iron pickaxe "
                   "you must first get wood, make planks, a crafting table, a wooden pickaxe, mine stone, make a stone "
                   "pickaxe, build a furnace, find and mine iron ore and coal, smelt, and finally craft. Every step "
                   "has a recipe, so success can be checked exactly. That is the <b>tech tree</b> on the cover."))
    story.append(P("3.2 The ideas we build on", "h2"))
    story.append(table([
        ["Work", "Key idea", "What CraftMind takes from it"],
        ["<b>Voyager</b> (Wang et al., 2023)",
         "GPT-4 writes JavaScript for the Mineflayer bot. Automatic curriculum, iterative prompting with execution "
         "feedback and self-verification, and a skill library of verified programs.",
         "The overall design: code as action, curriculum, self-correction, skill library. Voyager also found that "
         "GPT-3.5 did far worse than GPT-4, which is what makes a 4B model an interesting test."],
        ["<b>ReAct</b> (Yao et al., 2023)", "Interleave reasoning and acting; observe after each action.",
         "Our self-correction prompt plays the role of ReAct's observations, but per program, not per action."],
        ["<b>Reflexion</b> (Shinn et al., 2023)", "After a failure, reflect in words and keep the reflection for "
                                                  "the next try.",
         "A short version: the model sees why it failed and retries, with a short context (a 4B model loses track "
         "in long ones)."],
        ["<b>GITM, DEPS</b> (2023)", "LLM planners grounded in structured game knowledge.",
         "Extension B grounds the plan in Minecraft's real recipe data."],
    ], [3.4, 6.2, 6.8]))
    story.append(P("3.3 What is different here", "h2"))
    story += bullets([
        "<b>A small local model</b> instead of a frontier API: no cost per call, no data leaving the laptop, but "
        "far less reliable code. Reliability has to come from the code around the model.",
        "<b>Fair perception: no x-ray.</b> The server sends the bot full chunk data, including ores buried in rock. "
        "Voyager-style bots can use that to 'see' through stone. CraftMind only knows a block once a ray from the "
        "bot's eyes reaches it (section 5.1).",
        "<b>Two new components</b>, each with its own ablation: the reactive body (A) and the recipe-checked "
        "planner (B).",
        "<b>A controlled study:</b> 8 configurations on the same 5 worlds with the same budget, frozen code, "
        "and exact statistical tests.",
    ])
    story.append(P("3.4 How the project developed", "h2"))
    story.append(figure(fig_timeline(), 16.4, "Four weeks, from Day-1 decisions to the final results and the "
                                              "command page. Every change is in CHANGELOG.md with its reason "
                                              "and its effect."))
    story.append(PageBreak())

    # 4 ------------------------------------------------------------------------------------------------------------
    story.append(P("4. Architecture", "h1"))
    story.append(figure(fig_architecture(), 16.4, "The four processes. The agent (brain) and the bot (body) only "
                                                  "talk over a small HTTP interface; the LLM runs locally in "
                                                  "Ollama; generated code only ever runs inside the bot's sandbox."))
    story.append(P("4.1 The four processes", "h2"))
    story.append(table([
        ["Process", "Language / tool", "Job"],
        ["<b>Minecraft server</b>", "Java 21, Mojang's official 1.21.1 server",
         "The environment. Survival, easy difficulty, a fixed world seed per run, offline mode, local only."],
        ["<b>Bot</b>", "Node.js 22, Mineflayer 4.39, mineflayer-pathfinder",
         "Joins the server as a player. Perceives, runs generated programs, hosts the primitives and the reactive "
         "body, and serves the HTTP bridge. Runs in a locked-down Docker container."],
        ["<b>Agent</b>", "Python 3",
         "The decision loop: curriculum, planner, code writer, checks, verifier, self-correction, skill library, "
         "logging."],
        ["<b>LLM server</b>", "Ollama, qwen3:4b-instruct",
         "Answers the agent's prompts. Temperature 0.2, seeded with the world seed so runs repeat, 8192-token "
         "context. About 25 tokens/s on an RTX 3050."],
    ], [3.2, 4.8, 8.4]))
    story.append(P("4.2 Why split it like this?", "h2"))
    story += bullets([
        "<b>Right tool for each job.</b> Mineflayer, the mature Minecraft bot library, is JavaScript; the ML, "
        "statistics and experiment tooling is better in Python. Voyager made the same split.",
        "<b>Safety.</b> The model writes code that gets executed. Keeping execution in a separate, read-only, "
        "capability-less container means a bad or malicious program can't touch the agent, the skill library on "
        "the host, or the user's files.",
        "<b>Speed where it matters.</b> The body reacts every game tick inside the bot process, while the LLM takes "
        "seconds. They have to be separate.",
        "<b>A clean contract.</b> docs/interface.md fixed the bridge on Day 1, so the bot and agent could be built "
        "in parallel by different people.",
    ])
    story.append(P("4.3 The bridge (HTTP on 127.0.0.1)", "h2"))
    story.append(table([
        ["Endpoint", "What it does"],
        ["GET /observe", "The observation: position, biome, health, food, time, inventory, held item, nearby seen "
                         "blocks (count + nearest), visible mobs, remembered crafting tables and furnaces."],
        ["POST /execute", "Run one generated program with a time limit. Returns success or the error (type, "
                          "message, line), the bot's log, the inventory change, body events and the new observation."],
        ["POST /rest", "The body digs in and waits until day or healed. Uses no LLM call and no attempt."],
        ["POST /body", "Turn the reactive body on or off for a run (used by the ext_no_body ablation)."],
        ["GET /health, /status", "Is the bot connected; facing, armour, air, XP and day for the command page."],
    ], [3.4, 13.0]))
    story.append(CondPageBreak(12 * cm))

    # 5 ------------------------------------------------------------------------------------------------------------
    story.append(P("5. The agent loop, step by step", "h1"))
    story.append(figure(fig_loop(), 16.4, "One task from start to finish. The amber path is self-correction."))
    story.append(P("A worked example: 'obtain 1 stone_pickaxe'", "h2"))
    story.append(P("Here is what happens, in order, when the curriculum chooses a stone pickaxe and the bot has "
                   "a few logs but nothing else:"))
    story += bullets([
        "<b>Observe:</b> the bot reports its inventory (3 oak_log), that it has seen oak_log and stone nearby, and "
        "no crafting table.",
        "<b>Plan:</b> the LLM proposes steps; code checks them against the recipes, fixes counts and inserts what is "
        "missing. Result: craft planks, craft a crafting table, place it, craft sticks, craft a wooden pickaxe, "
        "mine 3 stone, craft the stone pickaxe.",
        "<b>Write code for step 1</b> with step-specific facts in the prompt (the recipe and what the bot has). "
        "Typical output: <font face='%s'>await craftItem('oak_planks', 8)</font>." % FONTS["mono"],
        "<b>Static checks</b> pass, the bot runs the program, the <b>verifier</b> sees +8 planks: step done, "
        "program saved as a skill.",
        "A later step fails (say, no crafting table in reach): the error message goes back to the model, which "
        "writes a fix. Section 5.7 shows real examples.",
        "When every step is done the verifier checks the inventory for the stone pickaxe, and the curriculum "
        "picks the next task. All of this costs attempts from the run's <b>budget of 150</b>.",
    ])
    story.append(PageBreak())

    # 5.x components ------------------------------------------------------------------------------------------------
    story.append(P("5.1 Perception: seeing like a player (no x-ray)", "h2"))
    story.append(P("A Minecraft server sends every client the full data of nearby chunks, including ore buried deep "
                   "in rock. A bot that reads it directly can 'see' through stone. From one spot in a test world the "
                   "raw data showed <b>22 iron ore and 63 coal ore within 16 blocks, all buried</b>. That would make "
                   "the problem far easier than it is for a human, so CraftMind doesn't allow it."))
    story += bullets([
        "A block is known only once it is <b>seen</b>: exposed to air, and a ray from the bot's eyes reaches it.",
        "Seen blocks are <b>remembered</b> and updated when they change; a horizon scan (288 rays out to 96 blocks) "
        "spots distant trees in plain sight.",
        "Mobs behind walls are hidden. Raw world access is blocked inside generated code.",
        "From the same spot as above, the bot knows <b>0 of the buried ores</b>. To find iron it has to dig, as a "
        "player would.",
    ])
    story.append(P("5.2 Primitives: the agent's tools", "h2"))
    story.append(P("Generated programs don't drive the bot key by key. They call 9 high-level functions, each of which "
                   "hides a lot of mechanics, and each of which fails with a message written <i>for the model</i>, "
                   "such as \"One recipe needs: 8 cobblestone (have 7)\" or \"iron_ore is underground: dig down\"."))
    story.append(table([
        ["Primitive", "What it does for you"],
        ["mineBlock(name, n)", "Finds seen blocks, picks the right tool, digs, collects drops. For ore: digs down to "
                               "the depth where it is common and strip-mines; packs spare pickaxes and wood first."],
        ["craftItem(name, n)", "Crafts, finding or placing a crafting table when the recipe needs one."],
        ["smeltItem(input, fuel, n)", "Finds or builds a furnace, loads it, waits, collects."],
        ["placeItem(name)", "Places a block (crafting table, furnace) next to the bot."],
        ["moveTo(x, y, z)", "Walks there with the pathfinder."],
        ["equip(name)", "Holds or wears an item."],
        ["killMob(name)", "Hunts and fights a mob (for food or drops)."],
        ["eat()", "Eats the best food in the inventory."],
        ["exploreUntil(dir, s, fn)", "Explores in a direction until a condition is true (e.g. a tree is seen)."],
    ], [4.2, 12.2]))
    story.append(P("Good tools are a big part of agent design: the more the tools handle, the less the model "
                   "has to get right. With a 4B model this matters even more.", "small"))
    story.append(P("5.3 Curriculum: choosing the next goal", "h2"))
    story.append(P("Tasks are always \"obtain N item\", so success can be checked from the inventory. The LLM gets "
                   "the bot's state, what it has done and failed, and candidate tasks from the tech tree, and picks one "
                   "with a reason. Invalid or unreachable proposals are rejected, and a task is dropped after 2 "
                   "failures. <b>Survival comes first</b>: when hungry or hurt with nothing to eat the next task is "
                   "food; after losing its pickaxe, it rebuilds one. "
                   "<i>Ablation:</i> random not-yet-done tasks from the same tree."))
    story.append(PageBreak())

    story.append(P("5.4 Planner: extension B, the recipe-checked planner", "h2"))
    story.append(P("<b>The problem.</b> Voyager hands the code writer a whole task and lets it work out the steps. A 4B "
                   "model can't: it confuses recipes, skips prerequisites and loses track of counts. In early tests "
                   "<b>0 of 6</b> of its plans had the right counts."))
    story.append(P("<b>The fix.</b> The LLM proposes the steps and their order (mine, craft, smelt, place, kill); code "
                   "then works backwards from the goal using Minecraft's real recipe data, fills in the counts, "
                   "allocates what is already in the inventory, and inserts anything missing (the right pickaxe for a "
                   "block, fuel, a furnace). After repair, <b>6 of 6</b> test plans were valid. It also adds spare wood "
                   "before going underground and splits big smelts into chunks that fit in one program."))
    story.append(code_block("task: obtain 1 iron_pickaxe        (a plan as the command page shows it)\n"
                            "  craft 1 crafting_table       place 1 crafting_table\n"
                            "  craft 1 wooden_pickaxe       mine 3 stone (drops cobblestone)\n"
                            "  craft 1 furnace              mine 3 iron_ore\n"
                            "  smelt 3 raw_iron (fuel coal) craft 1 iron_pickaxe"))
    story.append(Spacer(1, 4))
    story.append(callout("The lesson for agent design",
                         "Let the model do what it is good at (deciding the order, choosing what to do) and let code "
                         "do what code is good at (exact arithmetic over recipes). This hybrid was the single most "
                         "valuable part of the system."))
    story.append(P("5.5 Code writer: the prompt", "h2"))
    story.append(P("For each step the model gets a carefully built prompt (agent/codegen/prompts.py):"))
    story += bullets([
        "a system prompt with the exact API, rules, <b>the mistakes this model is known to make</b>, and 4 worked "
        "examples (few-shot);",
        "the task, the step, the primitive to use, and <b>facts for this step</b>: the recipe and what the bot has, "
        "where an ore is common, whether a target is a mob or a block;",
        "up to 2 retrieved skills; the last 6 programs and how each ended; the current state.",
    ])
    story.append(P("<b>Model choice:</b> we compared three local models on the same task. qwen3:4b-instruct worked "
                   "once the prompt had examples (6-12 s per program). The thinking variant qwen3:4b took about "
                   "5 minutes per answer, and qwen2.5:7b didn't fit in 4 GB of GPU memory and invented APIs."))
    story.append(P("5.6 Static checks: guardrails before execution", "h2"))
    story.append(P("Before any code runs, agent/codegen/checks.py looks for: forbidden names, invented APIs, unknown "
                   "item names (with suggestions), wrong arguments, functions defined but never called or not awaited, "
                   "the wrong search direction, crafting something that must be smelted, and syntax errors with the "
                   "line. A rejected program uses an attempt and goes back to the model with the reason. A real "
                   "example from the logs (step: mine 1 sand):"))
    story.append(code_block(
        "// attempt 1 - REJECTED by the checks before running:\n"
        "//   \"exploreUntil('down') digs underground, but logs/trees, sand, gravel and animals are on\n"
        "//    the surface: explore with 'north', 'south', 'east' or 'west' instead\"\n"
        "const found = await exploreUntil('down', 15, near)\n\n"
        "// attempt 2 - after the feedback; it ran and the step succeeded:\n"
        "const near = () => bot.findBlock({ matching: mcData.blocksByName.sand.id, maxDistance: 32 })\n"
        "if (!near()) {\n"
        "  const found = await exploreUntil('north', 15, near)\n"
        "  if (!found) throw new Error('walked north but found no sand yet')\n"
        "}\n"
        "await mineBlock('sand', 1)"))
    story.append(PageBreak())

    story.append(P("5.7 Self-correction: learning from the error", "h2"))
    story.append(P("When a program fails, the model sees the error (type, message, line), the bot's log, the "
                   "inventory change and the recent programs, and writes a new one: up to 4 attempts per step. A "
                   "failed program that still made progress (moved 12+ blocks searching, or climbed toward the "
                   "surface) doesn't use one of the 4. If a step keeps failing, the planner re-plans from the current "
                   "state, up to 2 times per task. Two real repairs from the logs:"))
    story.append(code_block(
        "step: craft 1 stone_pickaxe\n"
        "error: craftItem: not enough materials for crafting_table.\n"
        "       One recipe needs: 4 dark_oak_planks (have 3).\n"
        "fixed program (succeeded):\n"
        "  await craftItem('dark_oak_planks', 1)      // <- the model added the missing planks\n"
        "  await craftItem('crafting_table', 1)\n"
        "  await placeItem('crafting_table')\n"
        "  await craftItem('stone_pickaxe', 1)\n\n"
        "step: craft 1 wooden_pickaxe\n"
        "error: ... This recipe also needs a crafting_table (the bot knows none):\n"
        "       craft one and place it with placeItem.\n"
        "fixed program (succeeded):\n"
        "  await craftItem('crafting_table', 1)\n"
        "  await placeItem('crafting_table')\n"
        "  await craftItem('wooden_pickaxe', 1)"))
    story.append(Spacer(1, 4))
    story.append(P("Notice how much work the <b>error messages</b> do: they are written to tell a small model exactly "
                   "what to change. That is a design choice, not a side effect. <i>Ablation:</i> one attempt per "
                   "step, no feedback."))
    story.append(P("5.8 Verifier: grounded success", "h2"))
    story.append(P("Success is judged from the <b>inventory</b>, never from what the program or the model claims "
                   "(agent/verifier/verifier.py). A step succeeds when the item count went up by the amount needed, "
                   "or when a placed station is nearby. A step that falls short still passes if the rest of the plan "
                   "can run with what the bot has. A death always fails the step. LLM agents that grade themselves "
                   "tend to report success too eagerly; this avoids that completely."))
    story.append(P("5.9 Skill library: long-term memory", "h2"))
    story.append(P("When a step's program is verified, it is saved as a named function (for example mineIronOre, "
                   "smeltIronIngot), keeping the newest working version. For a new step the 2 most relevant skills are "
                   "retrieved by matching the action and item (Voyager used embeddings; our step types are exact, so "
                   "plain matching works) and shown in the prompt as functions the model may call."))
    story.append(figure(chart_skill(), 13.5, "The skill library's null result explained: the planner makes steps so "
                                             "small that skills are one line, and the model always writes the line "
                                             "itself."))
    story.append(PageBreak())

    story.append(P("5.10 Reactive body: extension A", "h2"))
    story.append(P("<b>The problem.</b> In Voyager's design the bot does nothing on its own; it only acts through the "
                   "programs the LLM writes, and a program runs blind until it ends. With a small model, writing a "
                   "program takes 6-12 s and the code rarely handles danger. Early runs showed what that means: the "
                   "bot stood still at night while zombies killed it, drowned while walking through a lake, and never "
                   "ate, so it never healed."))
    story.append(figure(fig_body(), 16.4, "Two speeds of control: the LLM decides what to do; the body keeps the bot "
                                          "alive while it does it. This is the classic layered (hybrid) agent "
                                          "architecture from robotics."))
    story += bullets([
        "<b>Reflexes</b> run between and during programs. While a reflex acts, the program's walking and digging "
        "pause, then resume.",
        "<b>Emergency stops</b> (in lava, out of air, a creeper within 7 blocks, low health with a mob close, 3+ mobs, "
        "a fight over 15 s) stop the program. When the danger is gone, the agent re-runs the same code without "
        "asking the LLM, using no attempt.",
        "<b>Rest:</b> before surface work at night, or when badly hurt, the body digs in and waits.",
        "<b>Short programs:</b> because the body handles danger, programs can be 20 s instead of the game's 60 s "
        "maximum, so the agent checks in more often.",
        "Rules learned from deaths: flee in a straight sprint (path-planning is too slow against a zombie), don't "
        "dig in with a zombie close, never look at an Enderman.",
    ])
    story.append(P("<i>Ablations:</i> ext_no_body (body off, 60 s programs as in Voyager) and ext_no_body_20s (body "
                   "off, same 20 s programs), which separates the two changes.", "body"))
    story.append(P("5.11 Sandbox: running model-written code safely", "h2"))
    story.append(P("The model's code runs in a Node vm context that only exposes the bot, the game data, the "
                   "primitives and log(). The container is read-only, runs as an unprivileged user, has no Linux "
                   "capabilities, and is limited to 1 GB of memory, 2 CPUs and 256 processes. We tested it by escaping "
                   "the vm on purpose: the escaped code could not change the bot's code or the skill library, run "
                   "files, or see the host's files or keys. Known gap: network access is not isolated."))
    story.append(callout("Why this matters for agentic AI",
                         "An agent that executes generated code is running untrusted code. Treat it that way from "
                         "Day 1: isolate it, give it the least privilege, and test the isolation by attacking it.",
                         "warn"))
    story.append(PageBreak())

    # 6 efficient ---------------------------------------------------------------------------------------------------
    story.append(P("6. Efficient mode: asking the model less", "h1"))
    story.append(P("Analysing the logs showed that most of the ~218 LLM calls per run were wasted. The planner's steps "
                   "already say exactly what to do, so the program was nearly always the same one-liner "
                   "(<font face='%s'>await mineBlock('oak_log', 4)</font>), and most failures were searches that just "
                   "hadn't found the block yet. A teammate's pull request turned this into a new mode:" % FONTS["mono"]))
    story.append(table([
        ["Setting", "What it does"],
        ["use_step_templates", "The program for each mine, craft, smelt, place or kill step comes from a template "
                               "(agent/codegen/templates.py). A search that found nothing continues in an outward "
                               "spiral; partial progress asks only for what is missing; a missing ingredient ends the "
                               "step and the planner re-plans. The LLM is asked only after 2 template programs "
                               "failed for a reason it might fix."],
        ["llm_output: actions", "When asked, the model doesn't write JavaScript. It picks 1-2 actions as JSON, held to "
                                "a schema by Ollama, and names are checked against the game data. "
                                "<b>Nothing the model writes becomes code.</b>"],
        ["curriculum: tech_tree", "The next unfinished item of the tech tree, in order. The LLM picks tasks only once "
                                  "the tree is done."],
        ["planner: recipe", "The plan comes from the recipes alone, no LLM."],
    ], [4.0, 12.4]))
    story.append(P("A real JSON-actions call from the logs: the bot couldn't reach its crafting table on a hill.", "body"))
    story.append(code_block(
        "prompt (605 tokens): \"A Minecraft 1.21.1 bot is stuck on a step. Choose 1 or 2 actions ...\n"
        "  Step: craft 3 stone_pickaxe\n"
        "  What went wrong: craftItem: can't reach the crafting_table at (86, 117, -27) ...\"\n\n"
        "reply (24 tokens, 8.8 s):\n"
        "  {\"actions\": [{\"count\": 1, \"do\": \"explore\", \"name\": \"west\"}]}"))
    story.append(Spacer(1, 6))
    story.append(figure(chart_efficient(), 16.4, "full vs efficient on the same code, model and 5 worlds (CHANGELOG "
                                                 "§54). Efficient did more tasks on every world, using 45 times fewer "
                                                 "LLM calls."))
    story.append(table([
        ["", "full", "efficient"],
        ["Tasks succeeded (mean)", "13.4", "<b>29.2</b>"],
        ["Success rate", "50%", "<b>78%</b>"],
        ["Iron pickaxe", "3/5 worlds, attempt 58", "<b>4/5 worlds, attempt 46</b>"],
        ["Diamond", "0/5", "<b>2/5</b>"],
        ["Deaths per run", "<b>0.4</b>", "2.0"],
        ["LLM calls per run", "216.6", "<b>4.8</b>"],
    ], [6.0, 5.2, 5.2]))
    story.append(Spacer(1, 6))
    story.append(callout("Read it carefully",
                         "The two modes differ in several ways at once (templates, curriculum, JSON actions, no skill "
                         "library), so this shows the package works, not which part does it. Efficient did better on "
                         "all 5 worlds (paired p = 0.0625, the smallest possible with 5 pairs). It also dies more, "
                         "because it gets further and spends longer underground.", "warn"))
    story.append(callout("The agentic lesson",
                         "An agent is not 'call the LLM for everything'. Use deterministic code for the routine path "
                         "and the model for the exceptions. It is faster, cheaper and, here, more successful.", "key"))
    story.append(CondPageBreak(14 * cm))

    # 7 experiments --------------------------------------------------------------------------------------------------
    story.append(P("7. How we evaluated it", "h1"))
    story.append(P("7.1 Setup", "h2"))
    story.append(table([
        ["Setting", "Value"],
        ["Game", "Minecraft Java 1.21.1, official server, easy, survival (mobs, hunger, death)"],
        ["Worlds", "5 seeds: 12345, 67890, 24680, 13579, 97531; a fresh world, empty inventory, no memory and no "
                   "skills at the start of every run"],
        ["Budget", "150 attempts (programs) per run, the same for every configuration; 90 min wall-clock limit"],
        ["Model", "qwen3:4b-instruct via Ollama, temperature 0.2, seed = world seed"],
        ["Hardware", "One laptop: RTX 3050 4 GB, 14 GB RAM, Fedora Linux"],
        ["Scale", "40 runs (8 configs × 5 seeds), about 40 hours of machine time, 180-310 LLM calls each"],
    ], [3.0, 13.4]))
    story.append(P("7.2 The 8 configurations (the ablation study)", "h2"))
    story.append(table([
        ["Config", "Curriculum", "Self-corr.", "Skills", "Body (A)", "Planner (B)", "Program"],
        ["<b>full</b>", "LLM", "yes", "yes", "on", "LLM + recipes", "20 s"],
        ["baseline", "random", "no", "no", "on", "LLM + recipes", "20 s"],
        ["no_curriculum", "random", "yes", "yes", "on", "LLM + recipes", "20 s"],
        ["no_self_correction", "LLM", "no", "yes", "on", "LLM + recipes", "20 s"],
        ["no_skill_library", "LLM", "yes", "no", "on", "LLM + recipes", "20 s"],
        ["ext_no_body", "LLM", "yes", "yes", "<b>off</b>", "LLM + recipes", "<b>60 s</b>"],
        ["ext_no_body_20s", "LLM", "yes", "yes", "<b>off</b>", "LLM + recipes", "20 s"],
        ["ext_no_planner", "LLM", "yes", "yes", "on", "<b>none</b>", "20 s"],
    ], [3.4, 2.2, 1.9, 1.5, 1.8, 3.4, 2.2], highlight=1))
    story.append(P("Each row switches off exactly one thing relative to <b>full</b> (the baseline switches off the "
                   "three Voyager parts together). Same worlds, same budget, same code.", "small"))
    story.append(P("7.3 Metrics", "h2"))
    story += bullets([
        "<b>Tasks succeeded</b> and <b>success rate</b> (succeeded / tried).",
        "<b>Tech-tree milestones:</b> the attempt at which it first held a crafting table, stone pickaxe, furnace, "
        "iron pickaxe, diamond.",
        "<b>Unique items</b>, <b>deaths</b>, where the attempts went (rejected, timed out, interrupted), and "
        "<b>cost</b> (LLM calls, tokens, minutes).",
        "<b>Significance:</b> exact Mann-Whitney U tests against full, and a paired sign-flip permutation test "
        "with runs paired by world (eval/significance.py, no approximations).",
    ])
    story.append(P("7.4 Making it reproducible", "h2"))
    story += bullets([
        "Game version, settings and seeds are fixed in configs/game.yaml.",
        "The runner records a <b>code fingerprint</b> (a hash of agent/, bot/src/ and game.yaml) with every experiment. "
        "Configs are only compared at the same fingerprint, so a code change means re-running.",
        "Every prompt, reply, program, result and saved skill is logged (about 160 MB for the project).",
        "Every change is in CHANGELOG.md, with the reason and its effect on the results.",
    ])
    story.append(PageBreak())

    # 8 results ----------------------------------------------------------------------------------------------------
    story.append(P("8. Results", "h1"))
    story.append(figure(chart_ablation(), 16.4, "The 8 configurations, mean of 5 worlds, 150 attempts each "
                                                "(eval/results/analysis-final). Green: full. Red: no planner."))
    story.append(table([
        ["Config", "Tasks", "Success", "Unique items", "Iron pickaxe", "Deaths", "LLM calls"],
        ["<b>full</b>", "<b>15.4</b>", "<b>56%</b>", "26.0", "3/5", "1.4", "216"],
        ["baseline", "10.4", "28%", "28.8", "3/5", "0.8", "208"],
        ["no_curriculum", "9.8", "53%", "24.6", "3/5", "1.6", "179"],
        ["no_self_correction", "15.0", "31%", "32.4", "3/5", "1.4", "306"],
        ["no_skill_library", "14.2", "57%", "26.4", "3/5", "1.6", "206"],
        ["ext_no_body", "12.6", "43%", "19.2", "3/5", "3.2", "223"],
        ["ext_no_body_20s", "14.4", "45%", "22.4", "4/5", "4.0", "231"],
        ["ext_no_planner", "6.4", "26%", "16.4", "<b>0/5</b>", "4.2", "176"],
    ], [3.6, 1.8, 1.8, 2.4, 2.4, 1.8, 2.6], highlight=1))
    story.append(P("8.1 What each part is worth", "h2"))
    story.append(table([
        ["Part", "Effect when switched off", "Why"],
        ["<b>Planner (B)</b>", "Biggest loss: 6.4 tasks, no iron pickaxe on any world, 3× the deaths. Worse on "
                               "4+ worlds on every metric.",
         "A 4B model can't work out a multi-step recipe chain inside one program."],
        ["<b>Self-correction</b>", "Success rate falls from 56% to 31% (lower on 4 of 5 worlds); task count about the same.",
         "Without it a failing task is dropped, so it tries twice as many tasks and finishes fewer of them."],
        ["<b>Curriculum</b>", "9.8 tasks instead of 15.4, widest spread (1-22).",
         "Random tasks aren't harder, but many aren't useful next steps."],
        ["<b>Skill library</b>", "No effect (14.2 vs 15.4, p ≥ 0.5).",
         "Skills are one line; the model never calls them (section 5.9)."],
        ["<b>Body (A)</b>", "2.3-2.9× more deaths; fewer unique items on all 5 worlds; collapses in the desert.",
         "Without reflexes, programs time out while fighting or fleeing."],
    ], [3.0, 7.0, 6.4]))
    story.append(PageBreak())
    story.append(P("8.2 The world matters more than the agent", "h2"))
    story.append(figure(chart_heatmap(), 15.5, "Both seeds added for the 5-seed runs spawn the bot in a desert with no "
                                               "oak trees nearby."))
    story.append(P("On the 3 original worlds full completes 21.7 tasks per run; in the 2 deserts, 6.0 (and 0 on seed "
                   "13579). The failure is at the very first step: the curriculum and planner asked for <i>oak</i> "
                   "logs specifically, and neither switched to another wood. We kept the desert seeds anyway: "
                   "replacing a seed after seeing its result would be cherry-picking. Efficient mode later fixed "
                   "this (any wood counts, the bot spots trees up to 96 blocks away): 35 tasks on 13579."))
    story.append(P("8.3 How sure are we?", "h2"))
    story.append(P("Honestly: not very, in the statistical sense. <b>No difference reaches p &lt; 0.05.</b> With 5 runs "
                   "per configuration and a huge world effect, only very large effects could. The paired test's "
                   "smallest possible p with 5 pairs is 0.0625. The strongest signals: no planner has fewer unique "
                   "items on 5/5 worlds (p = 0.062) and more deaths (MW p = 0.056); efficient beats full on 5/5 worlds "
                   "(p = 0.0625). We report <b>consistent directions</b>, and the fix is more runs, not a different "
                   "test."))
    story.append(callout("If someone asks \"is it significant?\"",
                         "\"No: with 5 worlds per configuration nothing reaches p &lt; 0.05. The planner and efficient "
                         "mode win on every one of the 5 worlds, which is as strong as 5 pairs can show. More seeds is "
                         "the first item of future work.\"", "say"))
    story.append(PageBreak())

    # 9 UI ------------------------------------------------------------------------------------------------------------
    story.append(P("9. The command page: a human in the loop", "h1"))
    story.append(P("Experiments run on their own, but for a demo you want to tell the bot what to do and watch it. "
                   "The command page (ui/, a local web page) is a control centre around a live map of the real world."))
    if SHOT.exists():
        story.append(figure(SHOT, 16.4, "The command page. Left: the conversation; the request 'make an iron pickaxe "
                                        "and return to base' became a plan of 8 steps with live progress, and a "
                                        "queued walk home. Centre: the map from the world's own save files, with the "
                                        "bot, a zombie, ores, a crafting table and home. Right: health, hunger, the "
                                        "current step, position, inventory and what the bot has seen."))
    story += bullets([
        "<b>Natural-language commands:</b> \"go mine diamonds\", \"make 2 iron pickaxes\", \"gather 16 oak logs and "
        "return to base\". Simple rules first, then the LLM (held to a JSON schema); the item must exist in the game "
        "data. You confirm each task before it runs; tasks queue while the bot is busy.",
        "<b>A real map:</b> terrain read from the world's saved region files (Anvil/NBT, coloured like the in-game "
        "map), plus a prediction from the seed (cubiomes, the engine behind seed-map sites) that real chunks replace "
        "as they are saved.",
        "<b>Click to walk</b> with the bot's pathfinder; waypoints and home; 'find a village' uses the server's "
        "<font face='%s'>locate</font> command. The <i>agent</i> never uses server commands; the page does, for the "
        "human." % FONTS["mono"],
        "<b>Watch in Minecraft:</b> join the world from your own game client and watch the bot play.",
        "Runs on its own ports (25575, 3055) and folder, so it never touches the experiment worlds.",
    ])
    story.append(P("Starting it", "h2"))
    story.append(code_block("./start.sh          # Linux; on Windows double-click start.bat\n"
                            "# checks Docker, starts Ollama if needed, starts the page, opens http://127.0.0.1:8765\n"
                            "# then: Start world, type a command, Go.   Ctrl+C turns everything off."))
    story.append(PageBreak())

    # 10 tech stack ----------------------------------------------------------------------------------------------------
    story.append(P("10. Tools and technologies", "h1"))
    story.append(table([
        ["Tool", "Used for", "Why this one"],
        ["<b>Ollama</b>", "Serving the LLM locally on the GPU", "Simple local API, JSON-schema output, seeds for "
                                                               "repeatable runs; no API key or cost."],
        ["<b>qwen3:4b-instruct</b>", "The model for every decision", "Best of the 3 local models we tried that fits "
                                                                     "in 4 GB and answers in seconds."],
        ["<b>Mineflayer</b> 4.39 (Node.js)", "The bot: protocol, inventory, digging, crafting",
         "The standard Minecraft bot library; what Voyager used."],
        ["<b>mineflayer-pathfinder</b>", "Walking and route finding", "Mature A* pathfinding for Minecraft."],
        ["<b>minecraft-data</b>", "Recipes, items, blocks", "Ground truth for the planner, the checks and the verifier."],
        ["<b>Minecraft server</b> 1.21.1 (Java 21)", "The environment", "The official server; a version Mineflayer "
                                                                        "supports."],
        ["<b>Docker</b>", "Sandbox for the bot and generated code", "Read-only, no capabilities, resource limits."],
        ["<b>Python 3</b> (agent, eval)", "Agent loop, experiments, statistics", "Standard for AI tooling; no heavy "
                                                                                  "dependencies (exact tests are "
                                                                                  "written by hand, no scipy)."],
        ["<b>pytest</b>", "143 unit tests, no game needed", "Fast checks of the planner, checks, verifier, page..."],
        ["<b>matplotlib</b>, reportlab", "Charts and these PDFs", "Charts from the analysis tables."],
        ["<b>cubiomes</b> (C, vendored)", "Predicted map terrain from the seed", "Exact 1.21.1 world generation."],
        ["Plain HTML/JS + Python http.server", "The command page", "No framework; one page, standard library server."],
        ["Git + GitHub", "Version control, the teammate's PR #1", "CHANGELOG.md documents every change."],
    ], [4.2, 5.4, 6.8]))
    story.append(P("Repository map", "h2"))
    story.append(table([
        ["Folder", "Contents", "Size"],
        ["agent/", "curriculum/, planner/, codegen/ (prompts, checks, templates, actions), verifier/, skills/, llm/, "
                   "bridge.py, main.py", "~2,650 lines Python"],
        ["bot/src/", "perception, the bridge, body.js (reflexes), primitives/", "~2,950 lines JS"],
        ["eval/", "runner, metrics, analysis, significance, skill usage; results/ (tracked)", "~1,130 lines"],
        ["ui/", "command page: server.py, commands.py, terrain.py, seedmap/, index.html", "~3,480 lines"],
        ["configs/", "game.yaml (fixed) and one YAML per experiment", ""],
        ["scripts/", "start the server, bot, experiments, queues; play.py; launch.py", ""],
        ["tests/", "143 unit tests", "~1,500 lines"],
        ["docs/", "interface contract, setup guides, report draft, this document", ""],
    ], [2.4, 10.6, 3.4]))
    story.append(PageBreak())

    # 11 limitations ------------------------------------------------------------------------------------------------
    story.append(P("11. Limitations, lessons and future work", "h1"))
    story.append(P("11.1 Limitations", "h2"))
    story += bullets([
        "<b>Few runs:</b> one run per config per world, 5 worlds; nothing significant at p &lt; 0.05.",
        "<b>Unbalanced worlds:</b> 2 of 5 seeds are deserts (kept, to avoid cherry-picking).",
        "<b>The baseline keeps both extensions</b>, so it measures the Voyager parts on top of our planner and body, "
        "not a bare LLM agent.",
        "<b>One small model, one game setup:</b> a bigger model might plan recipe chains itself and change the "
        "ranking.",
        "<b>Efficient vs full</b> changes several things at once.",
        "<b>The sandbox</b> doesn't isolate the network.",
    ])
    story.append(P("11.2 Lessons for building agents", "h2"))
    story += bullets([
        "<b>Put reliability in code, not in the model.</b> Recipes, counts, checks and verification belong in "
        "deterministic code; the model chooses and adapts.",
        "<b>Verify from the world.</b> Never let the model grade itself.",
        "<b>Write error messages for the model.</b> Good feedback is what makes self-correction work.",
        "<b>Layer the control.</b> Slow reasoning needs a fast reactive layer under it.",
        "<b>Call the model only when needed.</b> Templates for the routine path, the LLM for the exceptions.",
        "<b>Measure parts, not just the whole.</b> The skill library looked essential on paper and measured zero.",
        "<b>Make the environment fair.</b> No x-ray, no server commands, fresh worlds, fixed budgets.",
    ])
    story.append(P("11.3 Future work", "h2"))
    story += bullets([
        "More runs and more seeds (with the biome recorded) to reach significance.",
        "Know when to give up on a task that is impossible in this world.",
        "Task-level skills (multi-step programs, as Voyager does) instead of per-step ones.",
        "A 7-8B model on a bigger GPU, to see if the planner's value comes from the model's size.",
        "Longer runs to reach diamonds more often; separate ablations for each part of efficient mode.",
    ])
    story.append(PageBreak())

    # 12 presenting ---------------------------------------------------------------------------------------------------
    story.append(P("12. Presenting it", "h1"))
    story.append(P("12.1 A suggested slide order (10-12 minutes)", "h2"))
    story.append(table([
        ["#", "Slide", "Use from this document"],
        ["1", "Title + the one-sentence pitch", "Cover; section 1"],
        ["2", "The problem: Voyager needs GPT-4, can a 4B laptop model do it?", "Section 1 callout, 3.2"],
        ["3", "Minecraft as an environment: the tech tree", "Cover diagram, 3.1"],
        ["4", "Agentic concepts mapped to the system", "Table in section 2"],
        ["5", "Architecture", "Diagram in section 4"],
        ["6", "The loop, with a real self-correction", "Section 5 diagram, 5.7 example"],
        ["7", "Our two extensions: planner (B) and body (A)", "5.4, 5.10 diagram"],
        ["8", "Experimental design: 8 configs × 5 worlds", "7.2 table"],
        ["9", "Results and what each part is worth", "Charts in 8, table 8.1"],
        ["10", "Efficient mode: 45× fewer calls, more tasks", "Chart in section 6"],
        ["11", "Live demo: the command page", "Section 9; start.sh"],
        ["12", "Limitations and lessons", "Section 11"],
    ], [0.8, 8.6, 7.0]))
    story.append(P("12.2 Demo checklist", "h2"))
    story += bullets([
        "Before: charger in; ./start.sh; Start world (seed 12345 is a good forest start) ten minutes early, so the "
        "first chunks are generated.",
        "Join from Minecraft (address shown on the page, version 1.21.1) to show the bot in 3D.",
        "Type \"make a stone pickaxe\": short enough to finish live (about 1-3 minutes). Show the plan, the steps "
        "ticking off, the map.",
        "Backup: the screenshot in section 9, in case the live demo misbehaves.",
    ])
    story.append(P("12.3 Questions you may be asked", "h2"))
    qa = [
        ("Why not just use GPT-4 or Claude?", "The question was what a small local model can do, which is what "
                                              "you'd run on a laptop or a robot with no internet and no cost per "
                                              "call. It also makes the parts around the model matter, so they can "
                                              "be measured."),
        ("Is the agent cheating?", "No: no x-ray (it only knows blocks it has seen), no server commands, a fresh "
                                   "world and an empty inventory every run, success checked from the inventory."),
        ("What does 'agentic' add over a script?", "A script follows fixed steps. The agent picks its own goals, "
                                                   "plans, writes new code for situations it hasn't seen, and "
                                                   "recovers from failures it wasn't programmed for."),
        ("Why did the skill library not help?", "The planner makes steps so small that a skill is one line, and the "
                                                "model writes the line itself (0% of programs call a skill). It's a "
                                                "design finding, not a bug."),
        ("Isn't efficient mode just less AI?", "It uses the LLM where it adds value: unusual failures and choosing "
                                               "tasks. That's a common pattern in production agents: deterministic "
                                               "fast path, model for exceptions."),
        ("How do you stop generated code from doing damage?", "It only runs inside a read-only Docker container with "
                                                               "no capabilities and resource limits, in a vm context "
                                                               "with just the bot API; we tested an escape."),
        ("Are the results significant?", "Not at p < 0.05 with 5 worlds; the big effects point the same way on "
                                         "every world. More seeds is the first item of future work."),
    ]
    for q, a in qa:
        story.append(KeepTogether([P(f"<b>Q: {q}</b>", "body"), P(a, "callout"), Spacer(1, 4)]))
    story.append(PageBreak())

    # 13 glossary -----------------------------------------------------------------------------------------------------
    story.append(P("13. Glossary", "h1"))
    story.append(table([
        ["Term", "Meaning"],
        ["Ablation", "Switching off one component and measuring what changes, to find what it is worth."],
        ["Attempt / budget", "One program run (or rejected by the checks). Every run gets 150."],
        ["Bridge", "The HTTP interface between the Python agent and the Node.js bot."],
        ["Curriculum", "The part that picks the next task."],
        ["Fingerprint", "A hash of the code and game settings, recorded with each experiment."],
        ["Mineflayer", "A JavaScript library that connects to a Minecraft server as a player."],
        ["Ollama", "A program that runs open LLMs locally and serves them over HTTP."],
        ["Primitive", "A high-level bot function the generated code calls (mineBlock, craftItem ...)."],
        ["Reactive body", "Extension A: always-on reflexes in the bot."],
        ["Recipe-checked planner", "Extension B: LLM step order, repaired by code with real recipes."],
        ["Seed", "The number that determines how a Minecraft world is generated."],
        ["Self-correction", "Feeding the error back to the model so it fixes its program."],
        ["Skill library", "Saved, verified programs reused in later prompts."],
        ["Step template", "A ready-made program for a step (efficient mode)."],
        ["Tech tree", "The chain of items each needing the previous ones: wood, stone, iron, diamond."],
        ["Verifier", "Checks success from the inventory."],
        ["Voyager", "The 2023 GPT-4 Minecraft agent CraftMind is modelled on."],
        ["X-ray", "Seeing blocks through rock using raw chunk data; CraftMind forbids it."],
    ], [4.0, 12.4], bold_first_col=True))
    story.append(P("References", "h2"))
    for r in ["Wang, G. et al. (2023). Voyager: An Open-Ended Embodied Agent with Large Language Models. "
              "arXiv:2305.16291.",
              "Yao, S. et al. (2023). ReAct: Synergizing Reasoning and Acting in Language Models. ICLR 2023.",
              "Shinn, N. et al. (2023). Reflexion: Language Agents with Verbal Reinforcement Learning. NeurIPS 2023.",
              "Wang, Z. et al. (2023). Describe, Explain, Plan and Select (DEPS). arXiv:2302.01560.",
              "Zhu, X. et al. (2023). Ghost in the Minecraft (GITM). arXiv:2305.17144.",
              "PrismarineJS. Mineflayer. github.com/PrismarineJS/mineflayer"]:
        story.append(P(r, "small"))
    story.append(Spacer(1, 6))
    story.append(P("More detail: README.md, docs/report/report.md (the full write-up), docs/interface.md (the bridge), "
                   "CHANGELOG.md (every change), eval/results/ (every number).", "small"))

    doc = Doc(str(OUT), pagesize=A4, leftMargin=2.3 * cm, rightMargin=2.3 * cm, topMargin=1.8 * cm,
              bottomMargin=1.8 * cm, title="CraftMind: the project explained", author="CraftMind team",
              subject="Agentic AI class project")
    doc.multiBuild(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    build()
