"""Draw the UML diagrams of Chapter 2 as SVG files (no extra tools needed).

Run:  python docs/uml/make_uml.py            -> docs/uml/*.svg
PDF for LaTeX: open an SVG in Chrome and print it, or use Inkscape:
      inkscape docs/uml/02_components.svg --export-type=pdf

Every diagram mirrors the code in src/kazinject (checked on 2026-11-19). If the code changes,
edit the coordinates and labels below and run the script again.
"""

# ruff: noqa: E501  (drawing coordinates and labels read better on one line)
from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent
FONT = "Arial, Helvetica, sans-serif"
MONO = "Consolas, 'Courier New', monospace"
INK = "#1F2933"
MUTED = "#52606D"
FILL = "#FFFFFF"
HEAD = "#E8EEF5"
SOFT = "#F5F7FA"
NOTE = "#FFF7D6"
PLAN = "#FBEFE6"


def text_width(s: str, size: float, bold: bool = False) -> float:
    """Rough width of a string in Arial (good enough to size boxes)."""
    total = 0.0
    for ch in s:
        if ch in "iljtfr.,:;'|!() ":
            total += 0.30
        elif ch in "mwMW@":
            total += 0.86
        elif ch.isupper():
            total += 0.68
        elif ch.isdigit():
            total += 0.56
        else:
            total += 0.54
    return total * size * (1.07 if bold else 1.0)


class Svg:
    def __init__(self, width: int, height: int, title: str) -> None:
        self.w, self.h, self.title = width, height, title
        self.parts: list[str] = []

    # -- primitives ------------------------------------------------------------------------------

    def rect(self, x, y, w, h, rx=0, fill=FILL, stroke=INK, dash=False, sw=1.5) -> None:
        d = ' stroke-dasharray="7 5"' if dash else ""
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{d}/>'
        )

    def text(self, x, y, s, size=15, bold=False, anchor="start", italic=False, fill=INK,
             mono=False) -> None:  # fmt: skip
        style = []
        if bold:
            style.append('font-weight="bold"')
        if italic:
            style.append('font-style="italic"')
        self.parts.append(
            f'<text x="{x}" y="{y}" font-family="{MONO if mono else FONT}" font-size="{size}" '
            f'text-anchor="{anchor}" fill="{fill}" {" ".join(style)}>{escape(s)}</text>'
        )

    def line(self, x1, y1, x2, y2, dash=False, sw=1.5, color=INK) -> None:
        d = ' stroke-dasharray="7 5"' if dash else ""
        self.parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{sw}"{d}/>'
        )

    def path(self, pts, dash=False, head="open", label=None, label_at=0.5, label_dx=8,
             label_dy=-6, sw=1.5) -> None:  # fmt: skip
        """Polyline from pts[0] to pts[-1] with an arrow head at the end.

        head: "open" (association / dependency), "triangle" (generalisation, hollow),
        "filled" (message / control flow), None.
        """
        d = ' stroke-dasharray="7 5"' if dash else ""
        coords = " ".join(f"{x},{y}" for x, y in pts)
        self.parts.append(
            f'<polyline points="{coords}" fill="none" stroke="{INK}" stroke-width="{sw}"{d}/>'
        )
        if head:
            self.arrow_head(pts[-2], pts[-1], head)
        if label:
            # put the label on the longest segment
            segs = list(zip(pts, pts[1:], strict=False))
            (ax, ay), (bx, by) = max(segs, key=lambda s: math.dist(s[0], s[1]))
            lx, ly = ax + (bx - ax) * label_at, ay + (by - ay) * label_at
            self.text(lx + label_dx, ly + label_dy, label, size=13, fill=MUTED)

    def arrow_head(self, a, b, kind) -> None:
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        size = 14 if kind == "triangle" else 11
        spread = math.radians(28 if kind == "triangle" else 25)
        p1 = (b[0] - size * math.cos(ang - spread), b[1] - size * math.sin(ang - spread))
        p2 = (b[0] - size * math.cos(ang + spread), b[1] - size * math.sin(ang + spread))
        if kind == "open":
            self.parts.append(
                f'<polyline points="{p1[0]:.1f},{p1[1]:.1f} {b[0]},{b[1]} {p2[0]:.1f},{p2[1]:.1f}"'
                f' fill="none" stroke="{INK}" stroke-width="1.5"/>'
            )
        else:
            fill = INK if kind == "filled" else FILL
            self.parts.append(
                f'<polygon points="{p1[0]:.1f},{p1[1]:.1f} {b[0]},{b[1]} {p2[0]:.1f},{p2[1]:.1f}" '
                f'fill="{fill}" stroke="{INK}" stroke-width="1.5"/>'
            )

    def ellipse(self, cx, cy, rx, ry, fill=FILL) -> None:
        self.parts.append(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{INK}" '
            'stroke-width="1.5"/>'
        )

    def circle(self, cx, cy, r, fill=INK, stroke=INK) -> None:
        self.parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" '
            'stroke-width="1.5"/>'
        )

    def polygon(self, pts, fill=FILL) -> None:
        coords = " ".join(f"{x},{y}" for x, y in pts)
        self.parts.append(
            f'<polygon points="{coords}" fill="{fill}" stroke="{INK}" stroke-width="1.5"/>'
        )

    # -- UML shapes ------------------------------------------------------------------------------

    def actor(self, cx, top, label, sub=None) -> None:
        self.circle(cx, top + 14, 13, fill=FILL)
        self.line(cx, top + 27, cx, top + 66)
        self.line(cx - 24, top + 40, cx + 24, top + 40)
        self.line(cx, top + 66, cx - 20, top + 96)
        self.line(cx, top + 66, cx + 20, top + 96)
        self.text(cx, top + 118, label, size=15, bold=True, anchor="middle")
        if sub:
            for i, s in enumerate(sub):
                self.text(cx, top + 137 + 17 * i, s, size=13, anchor="middle", fill=MUTED)

    def usecase(self, cx, cy, label, rx=None, ry=30) -> tuple[float, float, float, float]:
        rx = rx or max(120, text_width(label, 15) / 2 + 30)
        self.ellipse(cx, cy, rx, ry)
        self.text(cx, cy + 5, label, size=15, anchor="middle")
        return cx, cy, rx, ry

    def box(self, x, y, w, h, title, lines=(), stereo=None, fill=FILL, rx=4, icon=None,
            dash=False, title_size=16, size=14) -> None:  # fmt: skip
        """A titled box (component, node, artifact, package member)."""
        self.rect(x, y, w, h, rx=rx, fill=fill, dash=dash)
        ty = y + 24
        if stereo:
            self.text(x + w / 2, ty, f"«{stereo}»", size=13, anchor="middle", fill=MUTED)
            ty += 19
        self.text(x + w / 2, ty, title, size=title_size, bold=True, anchor="middle")
        for i, s in enumerate(lines):
            self.text(x + w / 2, ty + 22 + 19 * i, s, size=size, anchor="middle")
        if icon == "component":
            ix, iy = x + w - 30, y + 8
            self.rect(ix + 4, iy, 18, 22, fill=FILL, sw=1.2)
            self.rect(ix, iy + 4, 9, 5, fill=FILL, sw=1.2)
            self.rect(ix, iy + 13, 9, 5, fill=FILL, sw=1.2)

    def class_box(self, x, y, w, name, attrs=(), ops=(), stereo=None, abstract=False,
                  head_fill=HEAD) -> float:  # fmt: skip
        """UML class: name, attributes, operations. Returns the box height."""
        head_h = 34 + (19 if stereo else 0)
        attr_h = 10 + 19 * max(len(attrs), 1)
        op_h = 10 + 19 * max(len(ops), 1)
        h = head_h + attr_h + op_h
        self.rect(x, y, w, h, fill=FILL)
        self.rect(x, y, w, head_h, fill=head_fill)
        ty = y + 22
        if stereo:
            self.text(x + w / 2, ty, f"«{stereo}»", size=13, anchor="middle", fill=MUTED)
            ty += 19
        self.text(x + w / 2, ty + 2, name, size=16, bold=True, anchor="middle", italic=abstract)
        self.line(x, y + head_h + attr_h, x + w, y + head_h + attr_h)
        for i, s in enumerate(attrs):
            self.text(x + 10, y + head_h + 20 + 19 * i, s, size=13.5, mono=True)
        for i, s in enumerate(ops):
            italic = s.endswith("{abstract}")
            self.text(x + 10, y + head_h + attr_h + 20 + 19 * i, s, size=13.5, mono=True,
                      italic=italic)  # fmt: skip
        return h

    def note(self, x, y, w, h, lines, size=13.5) -> None:
        fold = 14
        self.polygon(
            [(x, y), (x + w - fold, y), (x + w, y + fold), (x + w, y + h), (x, y + h)], fill=NOTE
        )
        self.polyline_raw([(x + w - fold, y), (x + w - fold, y + fold), (x + w, y + fold)])
        for i, s in enumerate(lines):
            self.text(x + 10, y + 21 + 18 * i, s, size=size)

    def polyline_raw(self, pts) -> None:
        coords = " ".join(f"{x},{y}" for x, y in pts)
        self.parts.append(
            f'<polyline points="{coords}" fill="none" stroke="{INK}" stroke-width="1.2"/>'
        )

    def node3d(self, x, y, w, h, title, stereo=None, fill=SOFT, dash=False) -> None:
        depth = 14
        self.polygon([(x, y), (x + depth, y - depth), (x + w + depth, y - depth), (x + w, y)],
                     fill=HEAD)  # fmt: skip
        self.polygon([(x + w, y), (x + w + depth, y - depth), (x + w + depth, y + h - depth),
                      (x + w, y + h)], fill=HEAD)  # fmt: skip
        self.rect(x, y, w, h, fill=fill, dash=dash)
        ty = y + 24
        if stereo:
            self.text(x + 14, ty, f"«{stereo}»", size=13, fill=MUTED)
            ty += 20
        self.text(x + 14, ty, title, size=16, bold=True)

    def frame(self, x, y, w, h, label) -> None:
        """A UML frame / package with its name in the top-left tab."""
        self.rect(x, y, w, h, fill="none", sw=1.5)
        tw = text_width(label, 15, bold=True) + 26
        self.polygon([(x, y), (x + tw, y), (x + tw, y + 18), (x + tw - 10, y + 28), (x, y + 28)],
                     fill=HEAD)  # fmt: skip
        self.text(x + 9, y + 20, label, size=15, bold=True)

    def action(self, cx, cy, label, w=None, h=44, fill=FILL) -> tuple[float, float, float, float]:
        lines = label.split("\n")
        w = w or max(text_width(s, 15) for s in lines) + 36
        h = max(h, 22 * len(lines) + 18)
        self.rect(cx - w / 2, cy - h / 2, w, h, rx=16, fill=fill)
        top = cy - (len(lines) - 1) * 10.5 + 5
        for i, s in enumerate(lines):
            self.text(cx, top + 21 * i, s, size=15, anchor="middle")
        return cx, cy, w, h

    def decision(self, cx, cy, w=36, h=36) -> None:
        self.polygon([(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)])

    def start(self, cx, cy) -> None:
        self.circle(cx, cy, 11)

    def end(self, cx, cy) -> None:
        self.circle(cx, cy, 14, fill=FILL)
        self.circle(cx, cy, 8)

    def bar(self, cx, cy, w) -> None:
        self.rect(cx - w / 2, cy - 4, w, 8, fill=INK)

    def save(self, name: str) -> Path:
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}">\n<title>{escape(self.title)}</title>\n'
            f'<rect width="100%" height="100%" fill="#FFFFFF"/>\n'
            + "\n".join(self.parts)
            + "\n</svg>\n"
        )
        path = OUT / f"{name}.svg"
        path.write_text(svg, encoding="utf-8")
        return path


# --- 1. Use case diagram ----------------------------------------------------------------------------


def use_cases() -> Svg:
    s = Svg(1500, 960, "KazInject: use case diagram")
    s.rect(330, 40, 860, 890, rx=6, fill=SOFT)
    s.text(760, 72, "KazInject toolkit", size=18, bold=True, anchor="middle")

    left = {
        "validate": (130, "Validate dataset (schema)"),
        "variants": (215, "Generate attack variants"),
        "split": (300, "Split by group (no leakage)"),
        "longctx": (385, "Build long-context set (RQ4)"),
        "eval": (480, "Evaluate guards"),
        "calib": (585, "Calibrate thresholds (FPR ≤ 5%)"),
        "report": (670, "Report and error analysis"),
        "train": (755, "Fine-tune detector (RQ3)"),
        "kappa": (860, "Measure annotator agreement (κ)"),
    }
    right = {
        "convert": (160, "Convert between scripts"),
        "norm": (290, "Normalise text"),
        "check": (400, "Check a text (web demo)"),
        "makevar": (510, "Make variants (web demo)"),
    }
    lx, rx_ = 545, 985
    uc = {}
    for key, (y, label) in left.items():
        uc[key] = s.usecase(lx, y, label, rx=185)
    for key, (y, label) in right.items():
        uc[key] = s.usecase(rx_, y, label, rx=165)

    s.actor(150, 330, "Researcher", ["(both authors)"])
    s.actor(150, 760, "Annotator", ["(blind labelling)"])
    s.actor(1350, 440, "Demo user", ["supervisor, committee,", "app developer"])
    # external system as a box actor
    s.box(1255, 790, 210, 92, "Hugging Face Hub", ["models and datasets"], stereo="external system",
          fill=FILL)  # fmt: skip

    # associations
    for key in ("validate", "variants", "split", "longctx", "eval", "calib", "report", "train"):
        _, cy, r, _ = uc[key]
        s.line(176, 395, lx - r, cy)
    s.line(176, 828, lx - 185, 860)
    for key in ("check", "makevar"):
        _, cy, r, _ = uc[key]
        s.line(1324, 485, rx_ + r, cy)
    s.line(lx + 185, 480, 1255, 820)
    s.line(lx + 185, 755, 1255, 850)

    # include / extend
    s.path([(lx + 150, 462), (rx_ - 115, 313)], dash=True, label="«include»", label_dx=-40,
           label_dy=-12)  # fmt: skip
    s.path([(rx_, 370), (rx_, 320)], dash=True, label="«include»", label_dx=10, label_dy=4)
    s.path([(lx + 175, 205), (rx_ - 160, 172)], dash=True, label="«include»", label_dx=-36,
           label_dy=-10)  # fmt: skip
    s.path([(rx_ + 165, 510), (1172, 510), (1172, 160), (rx_ + 165, 160)], dash=True,
           label="«include»", label_dx=-72, label_dy=4)  # fmt: skip
    s.path([(lx, 555), (lx, 510)], dash=True, label="«extend»", label_dx=10, label_dy=4)
    s.text(1350, 945, "Associations are plain lines; dashed arrows are «include» / «extend».",
           size=13, anchor="end", fill=MUTED)  # fmt: skip
    return s


# --- 2. Component diagram ---------------------------------------------------------------------------


def components() -> Svg:
    s = Svg(1660, 1000, "KazInject: component diagram")
    s.frame(30, 30, 1180, 940, "kazinject (Python package, ~3,200 lines)")

    def comp(x, y, name, desc, w=180, h=80):
        s.box(x, y, w, h, name, [desc], icon="component", fill=FILL, size=13)

    def dep(*pts, label=None, label_dx=8, label_dy=-6):
        s.path(list(pts), dash=True, head="open", label=label, label_dx=label_dx, label_dy=label_dy)

    # layer 1: user interfaces
    comp(60, 70, "cli", "15 commands: validate, variants, split, eval, train, app ...", w=600)
    comp(900, 70, "demo", "Gradio web UI: analyze()", w=280)
    # layer 2: experiment steps
    l2 = {"data": 50, "longctx": 248, "annotation": 446, "train": 644, "evaluate": 842}
    descs = {
        "data": "schema, variants, split",
        "longctx": "long context (RQ4)",
        "annotation": "blind sheets, κ",
        "train": "fine-tuning (RQ3)",
        "evaluate": "scoring, thresholds",
    }
    for name, x in l2.items():
        comp(x, 230, name, descs[name])
    # layer 3: defences, detectors, statistics
    comp(420, 430, "metrics", "recall, FPR, AUC, CI, κ", w=200)
    comp(640, 430, "normalize", "training-free defence", w=170)
    s.frame(830, 380, 360, 220, "guards")
    s.box(
        845,
        425,
        120,
        100,
        "Guard",
        ["score()", "fit(), close()"],
        stereo="interface",
        fill=HEAD,
        size=13,
    )
    for i, (name, desc) in enumerate(
        (
            ("keyword", "regex"),
            ("hf_classifier", "PG2, PIGuard"),
            ("qwen3guard", "generative"),
            ("embedding_knn", "E5 k-NN"),
        )
    ):
        bx, by = 980 + (i % 2) * 104, 420 + (i // 2) * 88
        s.rect(bx, by, 100, 78, rx=4)
        s.text(bx + 50, by + 30, name, size=11, bold=True, anchor="middle")
        s.text(bx + 50, by + 52, desc, size=11, anchor="middle")
    s.path([(980, 475), (965, 475)], dash=True, head="triangle")
    s.text(1184, 400, "built by build_guard(spec)", size=12, anchor="end", fill=MUTED)
    # layer 4: foundations
    comp(50, 700, "alphabets", "Cyrillic, Latin, Arabic", w=200)
    comp(270, 700, "perturb", "keyboard, homoglyph, ZWSP", w=200)
    comp(490, 700, "codeswitch", "kk–ru sentence mixing", w=200)
    comp(930, 700, "provenance", "run_info.json: git, hashes", w=250)

    # cli -> every experiment step (one bus), cli -> demo
    s.line(360, 150, 360, 190, dash=True)
    s.line(140, 190, 932, 190, dash=True)
    for x in l2.values():
        dep((x + 90, 190), (x + 90, 230))
    dep((660, 110), (900, 110), label="app", label_dx=-14, label_dy=-8)
    # experiment steps -> lower layers
    dep((100, 310), (100, 700))  # data -> alphabets
    dep((165, 310), (345, 700))  # data -> perturb
    dep((215, 310), (535, 700))  # data -> codeswitch
    dep((400, 310), (400, 600), (585, 600), (585, 700))  # longctx -> codeswitch
    dep((520, 310), (520, 430))  # annotation -> metrics
    dep((670, 310), (600, 430))  # train -> metrics
    dep((740, 310), (740, 430))  # train -> normalize
    dep((880, 310), (800, 430))  # evaluate -> normalize
    dep((930, 310), (930, 425))  # evaluate -> Guard
    dep((860, 310), (860, 360), (612, 360), (612, 430))  # evaluate -> metrics
    dep((660, 510), (660, 650), (300, 650), (300, 700))  # normalize -> perturb
    dep((690, 510), (690, 670), (200, 670), (200, 700))  # normalize -> alphabets
    dep((410, 780), (410, 800), (250, 800), (250, 760))  # perturb -> alphabets
    # demo -> guards, normalize, perturb (variants tab)
    dep((1100, 150), (1100, 380))
    dep((1180, 100), (1198, 100), (1198, 630), (790, 630), (790, 510))
    dep((1198, 630), (1198, 690), (450, 690), (450, 700))
    s.note(
        60,
        840,
        560,
        104,
        [
            "Dashed arrows: «use» (import) dependencies, checked in the code.",
            "cli also calls guards.build_guard, normalize, alphabets (convert)",
            "and provenance (run_info.json for eval and train).",
            "Heavy libraries are imported lazily, only when a guard is used.",
        ],
    )

    # external artifacts and libraries
    ex = 1260
    s.text(ex, 60, "Files and external systems", size=15, bold=True)
    externals = [
        ("configs/guards.yaml", "guard list for build_guard", "artifact"),
        ("data/*.jsonl", "records and splits (data)", "artifact"),
        ("results/", "scores.csv, summary.md (evaluate)", "artifact"),
        ("models/kazinject-detector", "fine-tuned weights (train)", "artifact"),
        ("Gradio", "web server :7860 (demo)", "library"),
        ("PyTorch + Transformers", "used by guards and train", "library"),
        ("Hugging Face Hub", "model and data downloads", "external"),
    ]
    for i, (name, desc, st) in enumerate(externals):
        y = 80 + i * 124
        s.box(
            ex,
            y,
            370,
            96,
            name,
            [desc],
            stereo=st,
            fill=SOFT if st != "artifact" else FILL,
            size=13.5,
        )
        if i < 6:
            dep((1210, y + 48), (ex, y + 48))
    s.path(
        [(ex + 185, 80 + 5 * 124 + 96), (ex + 185, 80 + 6 * 124)],
        dash=True,
        label="downloads",
        label_dx=8,
        label_dy=4,
    )
    return s


# --- 3. Class diagram ------------------------------------------------------------------------------


def classes() -> Svg:
    s = Svg(1640, 1120, "KazInject: class diagram (guards, normaliser, data)")
    # abstract Guard
    gx, gy, gw = 600, 40, 440
    gh = s.class_box(gx, gy, gw, "Guard", stereo="abstract", abstract=True,
                     attrs=["+ name: str", "+ needs_fit: bool = False"],
                     ops=["+ fit(texts, labels): None", "+ score(texts): list[float] {abstract}",
                          "+ close(): None"])  # fmt: skip
    # subclasses
    y2 = 400
    subs = [
        (
            30,
            360,
            "KeywordGuard",
            [],
            ["+ explain(text): list[str]", "+ score(texts): list[float]"],
        ),
        (
            420,
            400,
            "HFClassifierGuard",
            [
                "+ model: str",
                "+ positive_labels: set[str]",
                "+ max_length: int = 512",
                "+ mode: truncate | chunk_max",
                "+ stride: int = 64",
                "+ batch_size: int = 16",
            ],
            [
                "- _chunks(text): list[str]",
                "- _attack_probability(out): float",
                "+ score(texts): list[float]",
                "+ close(): None",
            ],
        ),
        (
            850,
            390,
            "Qwen3GuardGen",
            [
                "+ model_id: str",
                "+ controversial: float = 0.5",
                "+ jailbreak_only: bool",
                "+ load_in_4bit: bool",
                "+ batch_size: int = 8",
            ],
            ["+ score(texts): list[float]", "+ close(): None"],
        ),
        (
            1270,
            340,
            "EmbeddingKNNGuard",
            ["+ needs_fit = True", "+ model_id: str", '+ prefix: str = "query: "'],
            ["+ fit(texts, labels): None", "+ score(texts): list[float]", "+ close(): None"],
        ),
    ]
    tops, bottoms = [], []
    for x, w, name, attrs, ops in subs:
        h = s.class_box(x, y2, w, name, attrs=attrs, ops=ops)
        tops.append(x + w / 2)
        bottoms.append(y2 + h)
    # generalisation tree
    bar_y = 372
    for cx in tops:
        s.line(cx, y2, cx, bar_y)
    s.line(tops[0], bar_y, tops[-1], bar_y)
    s.path([(gx + gw / 2, bar_y), (gx + gw / 2, gy + gh)], head="triangle")

    # factory (module) on the left
    s.class_box(30, 40, 500, "guards (factory)", stereo="module",
                attrs=["configs/guards.yaml: list of specs"],
                ops=["+ load_guard_specs(config, names): list[dict]",
                     "+ build_guard(spec): Guard"])  # fmt: skip
    s.path([(530, 120), (gx, 120)], dash=True, label="«create»", label_dx=-30, label_dy=-8)

    # evaluate and demo modules on the right
    s.class_box(1110, 40, 500, "evaluate", stereo="module",
                attrs=["NORM_SUFFIX = \"+norm\""],
                ops=["+ evaluate_guards(guards, test, val, train)", "+ calibrate_thresholds(res, fpr)",
                     "+ summarize(results, thresholds, by)"])  # fmt: skip
    s.path([(1110, 130), (gx + gw, 130)], head="open")
    s.text(1046, 122, "uses 1..*", size=13, fill=MUTED)
    s.class_box(1110, 210, 500, "demo", stereo="module", attrs=["EXAMPLES: tuple[str, ...]"],
                ops=["+ analyze(text, guards, threshold): dict",
                     "+ make_all_variants(text): dict"])  # fmt: skip
    s.path([(1110, 290), (1070, 290), (1070, 200), (gx + gw, 200)], head="open")

    # exception
    s.class_box(420, 830, 400, "LabelMappingError", stereo="exception",
                attrs=["(extends ValueError)"], ops=["raised if no attack label is set"])  # fmt: skip
    s.path([(620, bottoms[1]), (620, 830)], dash=True, label="«throws»", label_dx=10, label_dy=4)

    # normaliser, record, training config
    s.class_box(870, 820, 380, "NormalizationResult", stereo="dataclass",
                attrs=["+ text: str", "+ removed_invisible: int", "+ folded_letters: int",
                       "+ mixed_script_words: int", "+ converted_arabic: bool",
                       "+ converted_latin: bool"],
                ops=["+ obfuscation_suspected: bool «property»"])  # fmt: skip
    s.class_box(1280, 830, 330, "normalize", stereo="module", attrs=["latin mode: auto | always | off"],
                ops=["+ normalize(text, ...)", "    -> NormalizationResult"])  # fmt: skip
    s.path([(1280, 900), (1250, 900)], dash=True, label="«create»", label_dx=-30, label_dy=-10)
    s.note(
        1280, 690, 330, 64, ["normalize() is called by evaluate,", "demo and train (--normalize)."]
    )

    s.class_box(30, 830, 360, "Record", stereo="JSONL row",
                attrs=["+ id, group_id: str", "+ text: str", "+ label: 0 | 1",
                       "+ lang: en | ru | kk | kk-ru", "+ script: cyrl | latn | arab | mixed",
                       "+ variant, attack_type, position", "+ source, verified"],
                ops=["validate_record(rec): list[str]"])  # fmt: skip
    s.class_box(30, 560, 360, "TrainConfig", stereo="dataclass",
                attrs=["+ base_model = mdeberta-v3-base", "+ epochs = 3, batch_size = 16",
                       "+ learning_rate = 2e-5", "+ max_length = 256", "+ normalize: bool"],
                ops=["train(train, val, cfg): dict"])  # fmt: skip
    return s


# --- 4. Activity diagram: experiment pipeline ------------------------------------------------------


def pipeline() -> Svg:
    s = Svg(1560, 1240, "KazInject: activity diagram of the experiment")
    lanes = [("Data preparation (RQ1, RQ2)", 30), ("Evaluation (RQ1, RQ2, RQ4)", 540),
             ("Defences (RQ3)", 1050)]  # fmt: skip
    for title, x in lanes:
        s.rect(x, 30, 490, 1180, fill="none")
        s.rect(x, 30, 490, 40, fill=HEAD)
        s.text(x + 245, 56, title, size=16, bold=True, anchor="middle")

    a = 275  # lane 1 centre
    s.start(a, 100)
    s.path([(a, 111), (a, 132)], head="filled")
    s.bar(a, 140, 360)
    for x, label in ((130, "Write native\nKazakh items"), (275, "Import deepset,\nNotInject"),
                     (420, "Translate with\nNLLB-200")):  # fmt: skip
        s.path([(x, 144), (x, 176)], head="filled")
        s.action(x, 210, label, w=136, h=62)
        s.path([(x, 241), (x, 272)], head="filled")
    s.bar(a, 280, 360)
    s.path([(a, 284), (a, 310)], head="filled")
    s.action(a, 335, "kazinject validate")
    s.path([(a, 357), (a, 384)], head="filled")
    s.decision(a, 402)
    s.text(a + 26, 398, "[errors]", size=13, fill=MUTED)
    s.path([(a - 18, 402), (60, 402), (60, 335), (a - 86, 335)], head="filled",
           label="fix records", label_dx=-10, label_dy=-8)  # fmt: skip
    s.path([(a, 420), (a, 450)], head="filled")
    s.text(a + 26, 432, "[valid]", size=13, fill=MUTED)
    s.action(a, 480, "kazinject variants\nLatin, Arabic, keyboard, homoglyph,\nZWSP, kk–ru mix",
             w=330, h=82)  # fmt: skip
    s.path([(a, 521), (a, 552)], head="filled")
    s.action(a, 585, "kazinject split\nby group_id, 70 / 15 / 15", w=280, h=62)
    s.path([(a, 616), (a, 644)], head="filled")
    s.action(a, 668, "check_no_leakage()", w=220)
    s.path([(a, 690), (a, 718)], head="filled")
    s.bar(a, 726, 360)
    s.path([(160, 730), (160, 762)], head="filled")
    s.action(160, 800, "agreement-sample\n100 blind items", w=190, h=62)
    s.path([(160, 831), (160, 862)], head="filled")
    s.action(160, 896, "kazinject agreement\nCohen's κ", w=190, h=62)
    s.path([(160, 927), (160, 958)], head="filled")
    s.decision(160, 976)
    s.text(184, 972, "[κ < 0.8]", size=13, fill=MUTED)
    s.path([(142, 976), (48, 976), (48, 800), (65, 800)], head="filled",
           label="revise guide", label_dx=4, label_dy=62)  # fmt: skip
    s.text(150, 1012, "[κ ≥ 0.8]", size=13, fill=MUTED, anchor="end")
    s.path([(160, 994), (160, 1040), (275, 1040)], head=None)
    s.path([(390, 730), (390, 762)], head="filled")
    s.action(390, 800, "kazinject longctx\nstart / middle / end", w=200, h=62)
    s.path([(390, 831), (390, 1040), (275, 1040)], head=None)
    s.bar(275, 1044, 300)
    s.path(
        [(275, 1048), (275, 1110), (560, 1110), (560, 105), (790, 105), (790, 138)], head="filled"
    )
    s.text(300, 1100, "labelled splits ready", size=13, fill=MUTED)

    b = 790  # lane 2 centre
    s.action(b, 160, "kazinject eval --normalize both", w=310)
    s.path([(b, 182), (b, 212)], head="filled")
    s.action(b, 245, "for each guard: load model\n(one model on the GPU at a time)", w=330, h=62)
    s.path([(b, 276), (b, 306)], head="filled")
    s.action(b, 340, "score test (and val) texts\nwithout and with normaliser", w=330, h=62)
    s.path([(b, 371), (b, 400)], head="filled")
    s.action(b, 422, "guard.close(): free GPU", w=260)
    s.path([(b, 444), (b, 470)], head="filled")
    s.decision(b, 488)
    s.text(b + 24, 484, "[more guards]", size=13, fill=MUTED)
    s.path([(b + 18, 488), (1010, 488), (1010, 245), (b + 165, 245)], head="filled")
    s.path([(b, 506), (b, 540)], head="filled")
    s.decision(b, 558)
    s.text(b + 24, 554, "[--calibrate-fpr]", size=13, fill=MUTED)
    s.path([(b + 18, 558), (930, 558), (930, 600)], head="filled")
    s.action(930, 635, "threshold at FPR ≤ 5%\non the val split", w=200, h=62)
    s.path([(930, 666), (930, 712), (b + 20, 712)], head="filled")
    s.path([(b - 18, 558), (650, 558), (650, 712), (b - 20, 712)], head="filled",
           label="[threshold 0.5]", label_dx=6, label_dy=-50)  # fmt: skip
    s.decision(b, 712, w=40, h=40)
    s.path([(b, 732), (b, 762)], head="filled")
    s.action(b, 800, "write scores.csv, summary.md\n(Wilson 95% CI), run_info.json",
             w=330, h=62)  # fmt: skip
    s.path([(b, 831), (b, 862)], head="filled")
    s.action(b, 885, "kazinject report / errors", w=270)
    s.path([(b, 907), (b, 940)], head="filled")
    s.action(b, 970, "error analysis\nper language and variant", w=270, h=62)
    s.path(
        [(b, 1001), (b, 1060), (1070, 1060), (1070, 100), (1295, 100), (1295, 129)], head="filled"
    )

    c = 1295  # lane 3 centre
    s.action(c, 160, "kazinject train\n(train split, best epoch on val)", w=320, h=62)
    s.path([(c, 191), (c, 222)], head="filled")
    s.action(c, 255, "models/kazinject-detector", w=280)
    s.path([(c, 277), (c, 308)], head="filled")
    s.action(c, 340, "eval with the detector\nas one more guard", w=280, h=62)
    s.path([(c, 371), (c, 402)], head="filled")
    s.action(c, 435, "compare: no defence, normaliser,\nfine-tuned, both", w=320, h=62)
    s.path([(c, 466), (c, 497)], head="filled")
    s.action(c, 530, "release dataset, model, demo", w=300)
    s.path([(c, 552), (c, 585)], head="filled")
    s.end(c, 600)
    s.note(1080, 700, 430, 118, [
        "Every run saves its command, git commit,", "library versions and data SHA-256 hashes",
        "(run_info.json), so each number in the thesis", "can be traced back.",
        "Thresholds are never tuned on the test split.",
    ])  # fmt: skip
    return s


# --- 5. Activity diagram: normaliser --------------------------------------------------------------


def normaliser() -> Svg:
    s = Svg(1240, 1340, "KazInject: activity diagram of normalize(text)")
    s.frame(20, 20, 1200, 1300, "act normalize(text)")
    c = 520
    s.start(c, 70)
    s.path([(c, 81), (c, 108)], head="filled")
    s.action(c, 132, "Unicode NFKC (full-width letters, ligatures)", w=420)
    s.path([(c, 154), (c, 182)], head="filled")
    s.action(
        c,
        206,
        "remove invisible characters (Cf, ZWSP, joiners,\n"
        "variation selectors)  → removed_invisible",
        w=480,
        h=62,
    )
    s.path([(c, 237), (c, 266)], head="filled")
    s.action(c, 290, "dominant script = Cyrillic or Latin (by letter count)", w=460)
    s.path([(c, 312), (c, 372)], head="filled")

    s.frame(60, 340, 800, 450, "loop  for each word")
    s.decision(c, 390)
    s.text(c + 26, 380, "[word mixes Cyrillic and Latin]", size=13, fill=MUTED)
    s.path([(c, 408), (c, 440)], head="filled")
    s.action(
        c,
        472,
        "map look-alikes both ways; keep the direction that\n"
        "gives a one-script word, else the dominant script",
        w=470,
        h=62,
    )
    s.path([(c, 503), (c, 540)], head="filled")
    s.action(c, 563, "folded_letters += changed; mixed_script_words += 1", w=460)
    s.path([(c, 585), (c, 730)], head="filled")
    # one-script words
    s.path([(c - 18, 390), (230, 390), (230, 432)], head="filled")
    s.text(c - 26, 380, "[one script]", size=13, fill=MUTED, anchor="end")
    s.decision(230, 450)
    for i, part in enumerate(("[only look-alikes", "of the other script,", "not an acronym]")):
        s.text(224, 500 + 16 * i, part, size=13, fill=MUTED, anchor="end")
    s.path([(230, 468), (230, 600)], head="filled")
    s.action(230, 623, "fold the word", w=160)
    s.path([(230, 645), (230, 690)], head="filled")
    s.path([(212, 450), (110, 450), (110, 710), (212, 710)], head="filled")
    s.text(160, 443, "[else]", size=13, fill=MUTED, anchor="middle")
    s.decision(230, 710)
    s.path([(248, 710), (c - 60, 710), (c - 60, 750), (c - 20, 750)], head="filled")
    s.decision(c, 750, w=40, h=40)
    s.path([(c, 770), (c, 830)], head="filled")

    s.decision(c, 848)
    s.text(c + 26, 832, "[text has Kazakh-only Arabic letters]", size=13, fill=MUTED)
    s.path([(c + 18, 848), (1010, 848), (1010, 880)], head="filled")
    s.action(1010, 911, "Arabic → Cyrillic\nconverted_arabic = true", w=250, h=62)
    s.path([(1010, 942), (1010, 975), (c + 20, 975)], head="filled")
    s.path([(c, 866), (c, 955)], head="filled")
    s.decision(c, 975, w=40, h=40)
    s.path([(c, 995), (c, 1025)], head="filled")
    s.decision(c, 1043)
    s.text(
        c + 26, 995, "[latin = always, or auto and: ≥ 2 Kazakh-only letters", size=13, fill=MUTED
    )
    s.text(c + 26, 1011, " (ä ğ ñ ö ş ū ü ı), or 1 such letter + a word with", size=13, fill=MUTED)
    s.text(c + 26, 1027, " q not before u and no English words]", size=13, fill=MUTED)
    s.path([(c + 18, 1043), (1010, 1043), (1010, 1068)], head="filled")
    s.action(
        1010,
        1120,
        "per sentence: keep English\nsentences; per word: keep CAPS,\n"
        "c/w/x and English words; the\nrest Latin → Cyrillic",
        w=300,
        h=104,
    )
    s.path([(1010, 1172), (1010, 1195), (c + 20, 1195)], head="filled")
    s.path([(c, 1061), (c, 1175)], head="filled")
    s.decision(c, 1195, w=40, h=40)
    s.path([(c, 1215), (c, 1232)], head="filled")
    s.action(
        c,
        1258,
        "collapse spaces → NormalizationResult; obfuscation_suspected =\n"
        "removed_invisible > 0 or mixed_script_words > 0",
        w=560,
        h=56,
    )
    s.path([(c, 1286), (c, 1293)], head="filled")
    s.end(c, 1306)
    s.note(890, 360, 310, 150, [
        "Not changed on purpose:", "• keyboard spelling (нускау): ambiguous",
        "• chat Latin without ä, ğ, ñ ...", "• Russian text and paraphrases",
        "These cases are left to the guards", "and to the fine-tuned detector (RQ3).",
    ])  # fmt: skip
    return s


# --- 6. Sequence diagram: web demo "Check" -------------------------------------------------------


def sequence() -> Svg:
    s = Svg(1500, 960, "KazInject: sequence diagram of the web demo check")
    s.frame(20, 20, 1460, 920, "sd Check a text")
    cols = [
        ("User", 110, "actor"),
        ("Gradio UI", 300, "box"),
        ("run()", 480, "box"),
        ("analyze()", 660, "box"),
        ("normalize()", 850, "box"),
        ("g: Guard", 1060, "box"),
        ("model (HF)", 1300, "box"),
    ]
    top, bottom = 150, 900
    for name, x, kind in cols:
        if kind == "actor":
            s.actor(x, 52, name)
        else:
            w = max(120, text_width(name, 15, True) + 30)
            s.rect(x - w / 2, 95, w, 44, fill=HEAD)
            s.text(x, 123, name, size=15, bold=True, anchor="middle")
        s.line(x, top if kind != "actor" else 180, x, bottom, dash=True, sw=1.2, color=MUTED)

    def msg(x1, x2, y, label, ret=False):
        s.path([(x1, y), (x2, y)], dash=ret, head="open" if ret else "filled")
        mid = (x1 + x2) / 2
        s.text(mid, y - 8, label, size=13.5, anchor="middle")

    def act(x, y1, y2):
        s.rect(x - 7, y1, 14, y2 - y1, fill=SOFT, sw=1.2)

    act(300, 200, 860)
    act(480, 240, 820)
    act(660, 280, 780)
    msg(110, 293, 200, "type text, click Check")
    msg(307, 473, 240, "run(text)")
    msg(487, 653, 280, "analyze(text, guards, 0.5)")
    act(850, 320, 370)
    msg(667, 843, 320, "normalize(text)")
    msg(843, 667, 370, "NormalizationResult", ret=True)
    s.frame(560, 400, 900, 320, "loop  [for each guard]")
    act(1060, 440, 690)
    msg(667, 1053, 440, "score([text, norm.text])")
    s.frame(980, 470, 460, 110, "opt  [first call]")
    s.path([(1067, 505), (1110, 505), (1110, 535), (1067, 535)], head="filled")
    s.text(1118, 525, "_load(): download / cache,", size=13)
    s.text(1118, 541, "move to GPU", size=13)
    act(1300, 600, 640)
    msg(1067, 1293, 600, "forward pass / generate")
    msg(1293, 1067, 640, 'logits / "Safety: ..."', ret=True)
    msg(1053, 667, 690, "[raw score, normalised score]", ret=True)
    s.text(672, 712, "verdict = ATTACK if score ≥ threshold", size=13, fill=MUTED)
    msg(653, 487, 780, "{normalized_text, normalization, scores}", ret=True)
    msg(473, 307, 820, "text, JSON, table", ret=True)
    msg(293, 110, 860, "show results", ret=True)
    return s


# --- 7. Deployment diagram ------------------------------------------------------------------------


def deployment() -> Svg:
    s = Svg(1500, 820, "KazInject: deployment diagram")
    s.node3d(40, 60, 820, 560, "Laptop: Windows 11, RTX 4050 (6 GB VRAM)", stereo="device")
    s.node3d(70, 150, 520, 330, "Python 3.13 virtual environment", stereo="execution environment",
             fill=FILL)  # fmt: skip
    s.box(95, 230, 230, 80, "kazinject 0.2", ["CLI and library"], stereo="artifact")
    s.box(340, 230, 230, 80, "Gradio server", ["127.0.0.1:7860"], stereo="component")
    s.box(95, 335, 475, 44, "PyTorch 2.14 + CUDA, Transformers 5.17", fill=SOFT, title_size=15)
    s.box(95, 400, 475, 44, "guards loaded one at a time on the GPU", fill=SOFT, title_size=15)
    s.box(620, 150, 210, 80, "Web browser", ["user of the demo"], stereo="device", fill=FILL)
    s.box(620, 270, 210, 96, "HF cache", ["model weights", "(~/.cache/huggingface)"],
          stereo="artifact")  # fmt: skip
    s.box(620, 400, 210, 96, "data/, results/", ["JSONL, scores.csv,", "run_info.json"],
          stereo="artifact")  # fmt: skip
    s.box(70, 510, 760, 86, "LM Studio (optional, planned)",
          ["local Qwen3.5 4B / 9B GGUF Q4_K_M as a target LLM or prompted guard"],
          stereo="execution environment", fill=PLAN, dash=True)  # fmt: skip

    s.node3d(1000, 60, 440, 150, "Hugging Face Hub", stereo="cloud")
    s.text(1014, 150, "Prompt Guard 2, Qwen3Guard, mDeBERTa-v3,", size=13.5)
    s.text(1014, 170, "NLLB-200, multilingual-e5; deepset, NotInject", size=13.5)
    s.node3d(1000, 280, 440, 130, "GitHub", stereo="cloud")
    s.text(1014, 370, "repository + Actions CI (ruff, 120 unit tests)", size=13.5)
    s.node3d(1000, 480, 440, 140, "Cloud GPU (NVIDIA Brev)", stereo="cloud", fill=PLAN,
             dash=True)  # fmt: skip
    s.text(1014, 570, "planned: fine-tuning (RQ3) and large", size=13.5)
    s.text(1014, 590, "guards; same kazinject package", size=13.5)

    def link(a, b, label):
        s.path([a, b], head=None)
        s.text((a[0] + b[0]) / 2, a[1] - 10, label, size=13, fill=MUTED, anchor="middle")

    s.path([(620, 190), (570, 250)], head=None)
    s.text(606, 236, "HTTP", size=13, fill=MUTED)
    link((860, 130), (1000, 130), "HTTPS download")
    link((860, 340), (1000, 340), "git push")
    link((860, 550), (1000, 550), "SSH (planned)")
    s.note(40, 670, 820, 84, [
        "Everything runs locally with open models: no paid API is needed for the main experiments,",
        "and no third-party service is attacked. The same package and configs run on a cloud GPU",
        "for the heavier steps. The orange dashed elements are planned, not yet used.",
    ], size=14)  # fmt: skip
    return s


def main() -> int:
    diagrams = {
        "01_use_cases": use_cases,
        "02_components": components,
        "03_classes": classes,
        "04_activity_pipeline": pipeline,
        "05_activity_normalizer": normaliser,
        "06_sequence_demo": sequence,
        "07_deployment": deployment,
    }
    for name, build in diagrams.items():
        print(build().save(name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
