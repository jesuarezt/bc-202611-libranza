"""Versión editable .pptx del deck (para Google Slides o PowerPoint), con el mismo diseño del PDF.

Textos editables, gráficos como PNG en alta resolución con la consulta citada debajo y el guion
del presentador en las notas de cada slide. Medidas en px del lienzo 1280×720 del HTML.
"""

from math import ceil
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Pt

from bc_libranza import deck
from bc_libranza.charts import BRAND
from bc_libranza.config import ROOT

LOGO_PNG = ROOT / "assets" / "brand" / "kala_wordmark.png"
LOGO_WHITE_PNG = ROOT / "assets" / "brand" / "kala_wordmark_blanco.png"
FONT = "Poppins"
W, H, MARGIN = 1280, 720, 56
CONTENT_W = W - 2 * MARGIN


def _px(value: float) -> Emu:
    return Emu(int(value * 9525))


def _pt(px: float) -> Pt:
    return Pt(px * 0.75)


def _rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color.lstrip("#"))


NAVY, PRIMARY, LIGHT = _rgb(BRAND["navy"]), _rgb(BRAND["primary"]), _rgb(BRAND["light"])
GREY, WHITE = _rgb(BRAND["neutral"]), _rgb("#FFFFFF")


def _text(
    slide,
    x,
    y,
    w,
    h,
    text,
    size,
    *,
    bold=False,
    color=NAVY,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    spacing=1.15,
):
    box = slide.shapes.add_textbox(_px(x), _px(y), _px(w), _px(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    lines = text if isinstance(text, list) else [text]
    for i, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = spacing
        run = paragraph.add_run()
        run.text = line
        run.font.name, run.font.size, run.font.bold = FONT, _pt(size), bold
        run.font.color.rgb = color
    return box


def _box(slide, x, y, w, h, fill, *, line=None, rounded=True):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
        _px(x),
        _px(y),
        _px(w),
        _px(h),
    )
    if rounded:
        shape.adjustments[0] = min(0.5, 12 / min(w, h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
    shape.shadow.inherit = False
    return shape


def _lines(text: str, chars_per_line: int) -> int:
    return max(1, ceil(len(text) / chars_per_line))


def _head(slide, title: str, chapter: str) -> float:
    """Logo, línea de capítulo, título y barra de acento; devuelve la y del contenido."""
    slide.shapes.add_picture(str(LOGO_PNG), _px(W - MARGIN - 60), _px(36), height=_px(22))
    y = 40
    if chapter:
        _text(slide, MARGIN, y, 900, 16, chapter.upper(), 12, bold=True, color=PRIMARY)
        y += 22
    n = _lines(title, 74)
    _text(slide, MARGIN, y, 1040, 32 * n, title, 25, bold=True)
    y += 32 * n + 10
    _box(slide, MARGIN, y, 48, 4, PRIMARY, rounded=False)
    return y + 20


def _footer(slide, number: int) -> None:
    _text(slide, MARGIN, H - 30, 500, 14, deck.FOOTER, 10.5, color=GREY)
    _text(
        slide,
        W - MARGIN - 100,
        H - 30,
        100,
        14,
        str(number),
        10.5,
        color=GREY,
        align=PP_ALIGN.RIGHT,
    )


def _figure(slide, fig: deck.Figure, x, y, w, h) -> None:
    slide.shapes.add_picture(str(fig.png), _px(x), _px(y), _px(w), _px(h))
    _text(slide, x, y + h + 2, w, 12, fig.caption, 10, color=GREY)


def _cards(slide, texts: list[str], y: float, size=13.5, height=58) -> None:
    gap = 16
    width = (CONTENT_W - gap * (len(texts) - 1)) / len(texts)
    for i, text in enumerate(texts):
        x = MARGIN + i * (width + gap)
        _box(slide, x, y, width, height, LIGHT)
        _text(slide, x + 14, y + 10, width - 28, height - 20, text, size, anchor=MSO_ANCHOR.MIDDLE)


def _bullet_box(slide, x, y, w, title, items, fill, title_color, size=13) -> float:
    lines = sum(_lines(i, 60) for i in items)
    h = 34 + lines * 18 + len(items) * 4
    _box(slide, x, y, w, h, fill)
    _text(slide, x + 14, y + 10, w - 28, 16, title.upper(), 12, bold=True, color=title_color)
    _text(slide, x + 14, y + 30, w - 28, h - 36, [f"• {i}" for i in items], size, spacing=1.05)
    return y + h + 10


def _render(prs, slide_data: deck.Slide, number: int) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    match slide_data:
        case deck.TitleSlide():
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = NAVY
            slide.shapes.add_picture(str(LOGO_WHITE_PNG), _px(80), _px(170), height=_px(48))
            n = _lines(slide_data.title, 40)
            _text(slide, 80, 270, 900, 56 * n, slide_data.title, 44, bold=True, color=WHITE)
            _box(slide, 80, 270 + 56 * n + 14, 48, 4, LIGHT, rounded=False)
            _text(slide, 80, 270 + 56 * n + 36, 900, 60, slide_data.subtitle, 17, color=LIGHT)
            return
        case deck.SectionSlide():
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = LIGHT
            _text(slide, 80, 300, 900, 50, slide_data.title, 36, bold=True)
            _text(slide, 80, 360, 900, 40, slide_data.subtitle, 18)
            return
        case deck.AgendaSlide():
            y = _head(slide, slide_data.title, "") + 14
            for i, (question, answer) in enumerate(slide_data.items, start=1):
                _box(slide, MARGIN, y, CONTENT_W, 112, WHITE, line=_rgb("#E6ECF2"))
                _box(slide, MARGIN, y, 6, 112, PRIMARY, rounded=False)
                _text(
                    slide,
                    MARGIN + 30,
                    y,
                    80,
                    112,
                    f"{i:02d}",
                    42,
                    bold=True,
                    color=PRIMARY,
                    anchor=MSO_ANCHOR.MIDDLE,
                )
                _text(slide, MARGIN + 130, y + 24, CONTENT_W - 160, 32, question, 23, bold=True)
                _text(slide, MARGIN + 130, y + 62, CONTENT_W - 160, 30, answer, 16)
                y += 130
        case deck.KpiSlide():
            top = _head(slide, slide_data.title, slide_data.chapter) + 20
            gap, n = 22, len(slide_data.kpis)
            width = (CONTENT_W - gap * (n - 1)) / n
            for i, kpi in enumerate(slide_data.kpis):
                x = MARGIN + i * (width + gap)
                _box(slide, x, top, width, 128, LIGHT)
                _text(
                    slide, x + 24, top + 22, width - 48, 46, kpi.value, 36, bold=True, color=PRIMARY
                )
                _text(slide, x + 24, top + 74, width - 48, 44, kpi.label, 14)
            y = top + 152
            if slide_data.takeaway:
                _text(slide, MARGIN, y, CONTENT_W, 30, slide_data.takeaway, 18, bold=True)
                y += 50
            if slide_data.points:
                _text(
                    slide,
                    MARGIN,
                    y,
                    600,
                    16,
                    slide_data.points_title.upper(),
                    13,
                    bold=True,
                    color=PRIMARY,
                )
                _cards(slide, slide_data.points, y + 24, size=14, height=50)
        case deck.ChartsSlide():
            top = _head(slide, slide_data.title, slide_data.chapter)
            if len(slide_data.figures) == 1:
                _figure(slide, slide_data.figures[0], MARGIN, top, CONTENT_W, 415)
                bottom = top + 415 + 16
            else:
                for i, fig in enumerate(slide_data.figures):
                    _figure(slide, fig, MARGIN + i * (570 + 28), top, 570, 370)
                bottom = top + 370 + 16
            if slide_data.insights:
                _cards(slide, slide_data.insights, bottom + 8)
        case deck.ProposalSlide():
            top = _head(slide, slide_data.title, slide_data.chapter)
            if len(slide_data.figures) == 1:
                _figure(slide, slide_data.figures[0], MARGIN, top, 690, 490)
            else:
                for i, fig in enumerate(slide_data.figures):
                    _figure(slide, fig, MARGIN, top + i * 252, 690, 234)
            x, w, y = MARGIN + 690 + 26, CONTENT_W - 690 - 26, top
            if slide_data.impact:
                _box(slide, x, y, w, 70, NAVY)
                _text(
                    slide,
                    x + 18,
                    y + 10,
                    w - 36,
                    30,
                    slide_data.impact.value,
                    24,
                    bold=True,
                    color=WHITE,
                )
                _text(slide, x + 18, y + 42, w - 36, 24, slide_data.impact.label, 12, color=LIGHT)
                y += 80
            y = _bullet_box(
                slide,
                x,
                y,
                w,
                "Por qué funciona",
                slide_data.pros,
                _rgb("#EAF4EE"),
                _rgb("#2F7A50"),
            )
            _bullet_box(
                slide,
                x,
                y,
                w,
                "Qué cuidar y cómo lo resolvemos",
                slide_data.cons,
                _rgb("#FDECEB"),
                _rgb("#B53432"),
            )
        case deck.TextSlide():
            top = _head(slide, slide_data.title, slide_data.chapter)
            _text(
                slide,
                MARGIN,
                top + 6,
                CONTENT_W,
                H - top - 70,
                [f"• {b}" for b in slide_data.bullets],
                18,
                spacing=1.4,
            )
        case deck.DecisionSlide():
            _decision(slide, slide_data, _head(slide, slide_data.title, slide_data.chapter) + 6)
        case deck.TableSlide():
            top = _head(slide, slide_data.title, slide_data.chapter)
            _table(slide, slide_data, top)
    _footer(slide, number)


def _decision(slide, data: deck.DecisionSlide, top: float) -> None:
    """Dos columnas: pedido (tarjeta azul oscuro) → pregunta (tarjeta azul claro)."""
    col_w, arrow_w, row_h, gap = (CONTENT_W - 40) / 2, 40, 86, 12
    right_x = MARGIN + col_w + arrow_w
    for x, title in ((MARGIN, data.left_title), (right_x, data.right_title)):
        _text(slide, x, top, col_w, 16, title.upper(), 13, bold=True, color=PRIMARY)
    y = top + 28
    for i, (ask, question) in enumerate(data.rows, start=1):
        _box(slide, MARGIN, y, col_w, row_h, NAVY)
        _text(
            slide,
            MARGIN + 18,
            y,
            30,
            row_h,
            str(i),
            24,
            bold=True,
            color=LIGHT,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        _text(
            slide, MARGIN + 56, y, col_w - 74, row_h, ask, 15, color=WHITE, anchor=MSO_ANCHOR.MIDDLE
        )
        _text(
            slide,
            MARGIN + col_w,
            y,
            arrow_w,
            row_h,
            "→",
            20,
            color=PRIMARY,
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        _box(slide, right_x, y, col_w, row_h, LIGHT)
        _text(slide, right_x + 18, y, col_w - 36, row_h, question, 15, anchor=MSO_ANCHOR.MIDDLE)
        y += row_h + gap


def _table(slide, data: deck.TableSlide, top: float) -> None:
    size, row_h = {"compact": (10, 20), "large": (15, 44)}.get(data.style, (12.5, 26))
    df = data.table.astype(str)
    rows, cols = df.shape[0] + 1, df.shape[1]
    shape = slide.shapes.add_table(
        rows, cols, _px(MARGIN), _px(top), _px(CONTENT_W), _px(row_h * rows)
    )
    table = shape.table
    lengths = [max(len(str(c)), *(len(v) for v in df[c])) for c in df.columns]
    total = sum(min(length, 70) for length in lengths)
    for j, length in enumerate(lengths):
        table.columns[j].width = _px(CONTENT_W * min(length, 70) / total)
    for i in range(rows):
        table.rows[i].height = _px(row_h)
        for j in range(cols):
            cell = table.cell(i, j)
            cell.text = str(df.columns[j]) if i == 0 else df.iat[i - 1, j]
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if i == 0 else WHITE
            cell.margin_top = cell.margin_bottom = _px(3)
            for paragraph in cell.text_frame.paragraphs:
                for run in paragraph.runs:
                    run.font.name, run.font.size = FONT, _pt(size)
                    run.font.bold = i == 0
                    run.font.color.rgb = WHITE if i == 0 else NAVY


def build_pptx(slides: list[deck.Slide], path: Path) -> Path:
    """Escribe el .pptx con el guion del presentador en las notas de cada slide."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = _px(W), _px(H)
    for number, slide_data in enumerate(slides, start=1):
        _render(prs, slide_data, number)
        notes = getattr(slide_data, "notes", [])
        if notes:
            prs.slides[-1].notes_slide.notes_text_frame.text = "\n".join(notes)
    path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(path)
    return path
