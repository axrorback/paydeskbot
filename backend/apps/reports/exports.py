"""Hisobotni Excel va PDF ga chiqarish. Ikkalasi ham ReportService natijasidan o'qiydi."""

import io
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.cell import Cell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.core.money import format_uzs

FONT, FONT_BOLD = "DejaVuSans", "DejaVuSans-Bold"
_FONT_DIR = Path(__file__).parent / "fonts"
_ACCENT = "1F5FBF"

SUMMARY_LABELS = {
    "gross_income": "Umumiy tushum",
    "approved_expenses": "Tasdiqlangan xarajatlar",
    "net_profit": "Sof foyda",
    "admin_commission": "Administrator komissiyasi",
    "artist_total": "San'atkorlar ulushi",
    "producer_total": "Produserlar ulushi",
    "earned": "Hisoblangan ulush",
    "paid": "To'langan ulush",
    "outstanding": "To'lanmagan qoldiq",
}


@dataclass(frozen=True)
class Section:
    title: str
    headers: Sequence[str]
    rows: Sequence[Sequence[Any]]


def _day(value: date) -> str:
    return value.strftime("%d.%m.%Y")


def _sections(report: dict[str, Any]) -> list[Section]:
    sections = [
        Section(
            "Umumiy",
            ["Ko'rsatkich", "Summa (UZS)"],
            [[label, report["summary"][key]] for key, label in SUMMARY_LABELS.items() if key in report["summary"]],
        ),
        Section(
            "Davrlar",
            ["Davr boshi", "Tushum", "Xarajat", "Sof foyda"],
            [
                [_day(row["period"]), row["income"], row["expenses"], row["net"]]
                for row in report["series"]
                if row["income"] or row["expenses"]
            ],
        ),
    ]
    people = [("San'atkorlar", "San'atkor", "by_artist"), ("Produserlar", "Produser", "by_producer")]
    for title, header, key in people:
        if key in report:
            sections.append(
                Section(
                    title,
                    [header, "Xizmatlar", "Tushum", "Xarajat", "Sof foyda"],
                    [[r["name"], r["services"], r["income"], r["expenses"], r["net"]] for r in report[key]],
                )
            )
    return [
        *sections,
        Section(
            "Xizmat turlari",
            ["Turi", "Xizmatlar", "Tushum"],
            [[r["name"], r["services"], r["income"]] for r in report["by_type"]],
        ),
        Section(
            "Xarajatlar",
            ["Kategoriya", "Soni", "Summa"],
            [[r["name"], r["count"], r["amount"]] for r in report["by_category"]],
        ),
        Section(
            "Xizmatlar statistikasi",
            ["Holat", "Soni"],
            [[r["name"], r["count"]] for r in report["services"]["by_status"]],
        ),
        Section(
            "To'lanmagan mablag'lar",
            ["Kimga", "Xizmat", "Ulush", "To'langan", "Qoldiq"],
            [[r["recipient"], r["service"], r["amount"], r["paid"], r["remaining"]] for r in report["unpaid"]],
        ),
    ]


def _period(report: dict[str, Any]) -> str:
    return f"{_day(report['date_from'])} - {_day(report['date_to'])}"


# --- Excel -------------------------------------------------------------------------------


def _write(cell: Cell, value: Any) -> None:
    """Matn har doim matn bo'lib yoziladi: "=" bilan boshlangan nom formulaga aylanmaydi."""
    cell.value = value
    if isinstance(value, str):
        cell.data_type = "s"
    elif isinstance(value, Decimal):
        cell.number_format = "#,##0"


def render_xlsx(report: dict[str, Any], subtitle: str) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for section in _sections(report):
        sheet = book.create_sheet(section.title.replace("'", "ʻ")[:31])
        _write(sheet.cell(1, 1), f"PayDeskBot: {section.title}")
        sheet.cell(1, 1).font = Font(bold=True, size=14)
        _write(sheet.cell(2, 1), f"{_period(report)}, {subtitle}")
        for column, header in enumerate(section.headers, 1):
            cell = sheet.cell(4, column)
            _write(cell, header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=_ACCENT)
            cell.alignment = Alignment(vertical="center")
        for line, row in enumerate(section.rows, 5):
            for column, value in enumerate(row, 1):
                _write(sheet.cell(line, column), value)
        for column in range(1, len(section.headers) + 1):
            texts = [str(section.headers[column - 1]), *(str(row[column - 1]) for row in section.rows)]
            sheet.column_dimensions[get_column_letter(column)].width = min(max(map(len, texts)) + 4, 48)
        sheet.freeze_panes = "A5"
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


# --- PDF ---------------------------------------------------------------------------------


def _register_fonts() -> None:
    if FONT not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(FONT, _FONT_DIR / "DejaVuSans.ttf"))
        pdfmetrics.registerFont(TTFont(FONT_BOLD, _FONT_DIR / "DejaVuSans-Bold.ttf"))


def _pdf_table(section: Section, width: float) -> Table:
    text = ParagraphStyle("cell", fontName=FONT, fontSize=8, leading=10.5)
    number = ParagraphStyle("number", parent=text, alignment=TA_RIGHT)
    head = ParagraphStyle("head", parent=text, fontName=FONT_BOLD, textColor=colors.white)
    head_number = ParagraphStyle("head_number", parent=head, alignment=TA_RIGHT)

    numeric = [not isinstance(value, str) for value in section.rows[0]]

    def cell(value: Any) -> Paragraph:
        if isinstance(value, Decimal):
            return Paragraph(format_uzs(value).removesuffix(" UZS").replace(" ", "\u00a0"), number)
        return Paragraph(escape(str(value)), number if isinstance(value, int) else text)

    header = [
        Paragraph(escape(title), head_number if is_number else head)
        for title, is_number in zip(section.headers, numeric, strict=True)
    ]
    weights = [1.0 if is_number else 1.7 for is_number in numeric]
    table = Table(
        [header, *([cell(value) for value in row] for row in section.rows)],
        colWidths=[width * weight / sum(weights) for weight in weights],
        repeatRows=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(f"#{_ACCENT}")),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor("#D9DEE5")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def render_pdf(report: dict[str, Any], subtitle: str) -> bytes:
    _register_fonts()
    title = ParagraphStyle("title", fontName=FONT_BOLD, fontSize=16, leading=20)
    heading = ParagraphStyle("heading", fontName=FONT_BOLD, fontSize=11, leading=14, spaceBefore=12, spaceAfter=5)
    muted = ParagraphStyle("muted", fontName=FONT, fontSize=9, leading=12, textColor=colors.HexColor("#5B6470"))

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title="PayDeskBot hisoboti",
        author="PayDeskBot",
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    story = [
        Paragraph("PayDeskBot hisoboti", title),
        Paragraph(escape(f"{_period(report)}, {subtitle}"), muted),
        Spacer(1, 4 * mm),
    ]
    for section in _sections(report):
        story.append(Paragraph(escape(section.title), heading))
        if section.rows:
            story.append(_pdf_table(section, document.width))
        else:
            story.append(Paragraph("Bu davrda ma'lumot yo'q", muted))

    def footer(canvas, doc) -> None:
        canvas.setFont(FONT, 8)
        canvas.setFillColor(colors.HexColor("#5B6470"))
        canvas.drawRightString(A4[0] - 16 * mm, 9 * mm, f"{doc.page}-bet")

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
