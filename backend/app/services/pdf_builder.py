"""Academic PDF exporter matching the Word layout (WeasyPrint -> LibreOffice -> ReportLab)."""

from __future__ import annotations

import contextlib
import html
import io
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.config import Settings, get_settings
from app.models.schemas import ComparisonTable, CuratedImage, JobRecord

logger = logging.getLogger(__name__)

COLOR_TEAL = colors.HexColor("#0F766E")
COLOR_NAVY = colors.HexColor("#0F4C5C")
COLOR_DARK = colors.HexColor("#0F172A")
COLOR_MUTED = colors.HexColor("#475569")
COLOR_BORDER = colors.HexColor("#CBD5E1")
COLOR_ZEBRA = colors.HexColor("#F8FAFC")
COLOR_SOFT_TEAL = colors.HexColor("#F0FDFA")


_UNICODE_PUNCT_MAP = str.maketrans(
    {
        "\u2010": "-",  # HYPHEN
        "\u2011": "-",  # NON-BREAKING HYPHEN (causes black box in Type-1 WinAnsi fonts)
        "\u2012": "-",  # FIGURE DASH
        "\u2212": "-",  # MINUS SIGN
        "\ufe63": "-",  # SMALL HYPHEN-MINUS
        "\uff0d": "-",  # FULLWIDTH HYPHEN-MINUS
        "\u202f": " ",  # NARROW NO-BREAK SPACE
        "\u00a0": " ",  # NO-BREAK SPACE
        "\u2009": " ",  # THIN SPACE
        "\u2007": " ",  # FIGURE SPACE
        "\u200b": "",   # ZERO WIDTH SPACE
        "\u200c": "",   # ZERO WIDTH NON-JOINER
        "\u200d": "",   # ZERO WIDTH JOINER
        "\ufeff": "",   # BOM
    }
)


def normalize_academic_unicode(text: str) -> str:
    """Normalize exotic tokenizer hyphens/spaces while preserving scientific Greek/math symbols."""
    return str(text).translate(_UNICODE_PUNCT_MAP)


def _esc(text: str) -> str:
    return html.escape(normalize_academic_unicode(str(text)), quote=True)


_registered_serif_pair: Optional[tuple[str, str]] = None


def _ensure_unicode_serif_font() -> tuple[str, str]:
    """Register system TrueType Times New Roman (or Liberation/DejaVu Serif) for full Unicode PDF support."""
    global _registered_serif_pair
    if _registered_serif_pair is not None:
        return _registered_serif_pair

    font_sets = [
        # Windows TrueType Times New Roman
        (
            Path(r"C:\Windows\Fonts\times.ttf"),
            Path(r"C:\Windows\Fonts\timesbd.ttf"),
            Path(r"C:\Windows\Fonts\timesi.ttf"),
            Path(r"C:\Windows\Fonts\timesbi.ttf"),
        ),
        # Linux Liberation Serif (metric-compatible with Times New Roman)
        (
            Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf"),
        ),
        # Linux DejaVu Serif
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf"),
        ),
        # macOS Times New Roman
        (
            Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf"),
            Path("/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf"),
            Path("/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf"),
            Path("/System/Library/Fonts/Supplemental/Times New Roman Bold Italic.ttf"),
        ),
    ]

    for reg, bold, ital, bital in font_sets:
        if reg.is_file() and bold.is_file():
            try:
                pdfmetrics.registerFont(TTFont("VetTimes", str(reg)))
                pdfmetrics.registerFont(TTFont("VetTimes-Bold", str(bold)))
                pdfmetrics.registerFont(TTFont("VetTimes-Italic", str(ital if ital.is_file() else reg)))
                pdfmetrics.registerFont(
                    TTFont("VetTimes-BoldItalic", str(bital if bital.is_file() else bold))
                )
                pdfmetrics.registerFontFamily(
                    "VetTimes",
                    normal="VetTimes",
                    bold="VetTimes-Bold",
                    italic="VetTimes-Italic",
                    boldItalic="VetTimes-BoldItalic",
                )
                _registered_serif_pair = ("VetTimes", "VetTimes-Bold")
                return _registered_serif_pair
            except Exception as exc:
                logger.warning("Failed to register TTF font family %s: %s", reg, exc)

    _registered_serif_pair = ("Times-Roman", "Times-Bold")
    return _registered_serif_pair


_weasyprint_checked = False
_weasyprint_module = None


def _try_load_weasyprint(quiet: bool = True):
    global _weasyprint_checked, _weasyprint_module
    if _weasyprint_checked:
        return _weasyprint_module
    _weasyprint_checked = True
    try:
        if quiet:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                import weasyprint  # type: ignore
        else:
            import weasyprint  # type: ignore
        _weasyprint_module = weasyprint
    except (ImportError, OSError, Exception):
        _weasyprint_module = None
    return _weasyprint_module


class PDFBuilder:
    """Renders print-ready academic veterinary PDF matching Word layout."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    def _resolve_logo_path(self, logo_id: Optional[str]) -> Optional[Path]:
        if not logo_id:
            return None
        safe_name = Path(logo_id).name
        direct = self.settings.logos_dir / safe_name
        if direct.is_file():
            return direct
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            p = self.settings.logos_dir / f"{safe_name}{ext}"
            if p.is_file():
                return p
        return None

    def render_assignment_html(self, job: JobRecord, logo_path: Optional[Path] = None) -> str:
        """Build semantic HTML/CSS mirror of the Word layout for WeasyPrint."""
        cover = job.request.cover
        line_height = str(job.request.formatting.line_spacing)
        logo_html = ""
        if logo_path and logo_path.is_file():
            logo_uri = logo_path.resolve().as_uri()
            logo_html = f'<div class="logo-wrap"><img src="{_esc(logo_uri)}" class="cover-logo" alt="University Logo" /></div>'

        meta_rows = [
            ("Student Name", cover.student_name),
            ("Academic Year / Grade", cover.academic_year),
            ("Program / Section", cover.section_program),
        ]
        if cover.supervisor_name.strip():
            meta_rows.append(("Supervisor", cover.supervisor_name.strip()))
        meta_rows.append(("Department", cover.department_name or cover.faculty_name))
        meta_rows.append(("Submission Date", cover.submission_date))

        meta_table_html = (
            '<table class="meta-table '
            + ("meta-boxed" if cover.template == "modern_bordered" else "meta-clean")
            + '">'
            + "".join(
                f"<tr><th>{_esc(k)}</th><td>{_esc(v)}</td></tr>" for k, v in meta_rows
            )
            + "</table>"
        )

        species_text = ", ".join(job.request.species)
        if cover.template == "classic_formal":
            cover_inner = f"""
            <div class="cover cover-classic">
              <div class="uni">{_esc(cover.university_name.upper())}</div>
              <div class="fac">{_esc(cover.faculty_name)}</div>
              <div class="dept">{_esc(cover.department_name)}</div>
              {logo_html}
              <div class="classic-banner">VETERINARY ACADEMIC RESEARCH ASSIGNMENT</div>
              <h1 class="cover-title">{_esc(job.request.title)}</h1>
              <div class="species-line">Target Scope: {_esc(species_text)}</div>
              {meta_table_html}
            </div>
            """
        elif cover.template == "modern_bordered":
            cover_inner = f"""
            <div class="cover cover-modern">
              <div class="modern-banner">
                <div class="uni">{_esc(cover.university_name.upper())}</div>
                <div class="fac">{_esc(cover.faculty_name)}</div>
                <div class="dept">{_esc(cover.department_name)}</div>
              </div>
              {logo_html}
              <div class="modern-tag">FACULTY OF VETERINARY MEDICINE | ACADEMIC PAPER</div>
              <h1 class="cover-title modern-title">{_esc(job.request.title)}</h1>
              <div class="species-line">Veterinary Focus: {_esc(species_text)}</div>
              {meta_table_html}
            </div>
            """
        else:
            cover_inner = f"""
            <div class="cover cover-minimal">
              <div class="minimal-top">
                <div class="uni">{_esc(cover.university_name)}</div>
                <div class="fac">{_esc(cover.faculty_name)}{' — ' + _esc(cover.department_name) if cover.department_name else ''}</div>
              </div>
              {logo_html}
              <h1 class="cover-title minimal-title">{_esc(job.request.title)}</h1>
              <div class="species-line minimal-species">Species Coverage: {_esc(species_text)}</div>
              {meta_table_html}
            </div>
            """

        tables_by_section: dict[str, list[ComparisonTable]] = {}
        for tbl in job.tables:
            tables_by_section.setdefault(tbl.placement_section_id, []).append(tbl)

        images_by_section: dict[str, list[CuratedImage]] = {}
        if job.checkpoint and job.checkpoint.images:
            for img in sorted(job.checkpoint.images, key=lambda x: x.figure_number):
                if img.included:
                    images_by_section.setdefault(img.section_id, []).append(img)

        separate = job.request.formatting.separate_intro_principles_pages
        body_chunks: list[str] = ['<div class="page-break"></div>']
        at_top = True

        for idx, sec in enumerate(job.sections):
            is_intro = sec.is_intro or sec.title.strip().lower().startswith("introduction")
            is_principles = sec.is_principles or "principles" in sec.title.strip().lower()
            if separate and (is_intro or is_principles) and not at_top:
                body_chunks.append('<div class="page-break"></div>')
                at_top = True

            body_chunks.append(f'<section class="doc-section">')
            body_chunks.append(f"<h1>{_esc(sec.title)}</h1>")
            at_top = False

            for p in sec.paragraphs:
                body_chunks.append(f"<p>{_esc(p)}</p>")

            for sub in sec.subsections:
                body_chunks.append(f"<h2>{_esc(sub.heading)}</h2>")
                for sp in sub.paragraphs:
                    body_chunks.append(f"<p>{_esc(sp)}</p>")

            for tbl in tables_by_section.get(sec.id, []):
                body_chunks.append(self._render_table_html(tbl))

            for img in images_by_section.get(sec.id, []):
                if img.selected.local_path and Path(img.selected.local_path).is_file():
                    img_uri = Path(img.selected.local_path).resolve().as_uri()
                    body_chunks.append(
                        f'<figure class="sci-figure">'
                        f'<img src="{_esc(img_uri)}" alt="{_esc(img.caption)}" />'
                        f'<figcaption><strong>Figure {img.figure_number}:</strong> '
                        f'<em>{_esc(img.caption)}</em> '
                        f'<span class="fig-src">(Source: {_esc(img.selected.attribution)})</span></figcaption>'
                        f"</figure>"
                    )

            body_chunks.append("</section>")
            has_more = (idx < len(job.sections) - 1) or bool(job.formatted_references)
            if separate and (is_intro or is_principles) and has_more:
                body_chunks.append('<div class="page-break"></div>')
                at_top = True

        if job.formatted_references:
            if not at_top:
                body_chunks.append('<div class="page-break"></div>')
            body_chunks.append('<section class="references-section"><h1>References</h1>')
            for ref in job.formatted_references:
                body_chunks.append(f'<p class="ref-item">{_esc(ref)}</p>')
            body_chunks.append("</section>")

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{_esc(job.request.title)}</title>
<style>
  @page {{
    size: A4;
    margin: 1in;
    @bottom-center {{
      content: "Page " counter(page);
      font-family: "Times New Roman", Times, serif;
      font-size: 10.5pt;
      color: #475569;
    }}
  }}
  @page :first {{
    @bottom-center {{
      content: none;
    }}
  }}
  body {{
    font-family: "Times New Roman", Times, serif;
    font-size: 12pt;
    line-height: {line_height};
    color: #000000;
    margin: 0;
  }}
  .page-break {{ page-break-before: always; break-before: page; }}
  .cover-classic {{ border: 4px double #0F4C5C; padding: 36px 28px; text-align: center; min-height: 880px; }}
  .cover-classic .uni {{ font-size: 16pt; font-weight: bold; color: #0F4C5C; }}
  .cover-classic .fac {{ font-size: 14pt; font-weight: bold; margin-top: 4px; }}
  .cover-classic .dept {{ font-size: 12pt; font-style: italic; color: #475569; margin-top: 4px; }}
  .classic-banner {{ margin-top: 32px; padding-top: 10px; border-top: 1px solid #0F4C5C; font-size: 11pt; font-weight: bold; color: #0F766E; }}
  .cover-title {{ font-size: 19pt; font-weight: bold; color: #0F172A; line-height: 1.25; margin: 16px 0; }}
  .species-line {{ font-size: 11pt; font-style: italic; color: #475569; margin-bottom: 32px; }}
  .modern-banner {{ background: #0F766E; color: #ffffff; padding: 18px 20px; margin-bottom: 18px; }}
  .modern-banner .uni {{ font-size: 14pt; font-weight: bold; }}
  .modern-banner .fac {{ font-size: 12pt; font-weight: bold; color: #CCFBF1; }}
  .modern-banner .dept {{ font-size: 10.5pt; color: #E2E8F0; }}
  .modern-tag {{ font-size: 10pt; font-weight: bold; color: #0F766E; margin-top: 24px; }}
  .modern-title {{ border-left: 4px solid #0F766E; padding-left: 14px; text-align: left; }}
  .minimal-top {{ border-top: 1.5px solid #0F172A; padding-top: 12px; }}
  .minimal-top .uni {{ font-size: 13pt; font-weight: bold; }}
  .minimal-top .fac {{ font-size: 11pt; color: #475569; }}
  .minimal-species {{ border-bottom: 1px solid #CBD5E1; padding-bottom: 14px; }}
  .logo-wrap {{ margin: 14px 0; }}
  .cover-logo {{ max-height: 95px; width: auto; }}
  .meta-table {{ width: 100%; border-collapse: collapse; margin-top: 24px; font-size: 11pt; text-align: left; }}
  .meta-table th, .meta-table td {{ padding: 8px 10px; border-bottom: 1px solid #CBD5E1; }}
  .meta-table th {{ width: 38%; color: #0F4C5C; font-weight: bold; }}
  .meta-boxed th, .meta-boxed td {{ border: 1px solid #CBD5E1; }}
  .meta-boxed th {{ background: #F0FDFA; }}
  h1 {{ font-size: 16pt; font-weight: bold; color: #0F4C5C; border-bottom: 1px solid #CBD5E1; padding-bottom: 4px; margin: 14px 0 8px 0; break-after: avoid; }}
  h2 {{ font-size: 14pt; font-weight: bold; color: #0F766E; margin: 10px 0 6px 0; break-after: avoid; }}
  p {{ text-align: justify; margin: 0 0 8px 0; }}
  .table-caption {{ font-size: 11pt; font-weight: bold; color: #0F4C5C; margin: 12px 0 4px 0; break-after: avoid; }}
  table.data-table {{ width: 100%; border-collapse: collapse; margin-bottom: 6px; font-size: 9.5pt; }}
  table.data-table thead {{ display: table-header-group; }}
  table.data-table th {{ background: #0F766E; color: #ffffff; padding: 7px 8px; border: 1px solid #CBD5E1; text-align: left; }}
  table.data-table td {{ padding: 6px 8px; border: 1px solid #CBD5E1; vertical-align: top; }}
  table.data-table tr:nth-child(even) td {{ background: #F8FAFC; }}
  .table-footnote {{ font-size: 9pt; font-style: italic; color: #475569; margin-bottom: 10px; }}
  figure.sci-figure {{ break-inside: avoid; page-break-inside: avoid; text-align: center; margin: 14px auto; }}
  figure.sci-figure img {{ max-width: 90%; max-height: 3.7in; width: auto; height: auto; }}
  figure.sci-figure figcaption {{ font-size: 10pt; margin-top: 6px; line-height: 1.25; }}
  .fig-src {{ font-size: 9pt; color: #475569; }}
  .ref-item {{ text-align: left; font-size: 11.5pt; padding-left: 0.45in; text-indent: -0.45in; line-height: 1.15; margin-bottom: 6px; }}
</style>
</head>
<body>
{cover_inner}
{''.join(body_chunks)}
</body>
</html>"""

    @staticmethod
    def _render_table_html(table: ComparisonTable) -> str:
        headers_html = "".join(f"<th>{_esc(h)}</th>" for h in table.headers)
        rows_html = "".join(
            "<tr>" + "".join(f"<td>{_esc(cell)}</td>" for cell in row) + "</tr>"
            for row in table.rows
        )
        foot = f'<div class="table-footnote">{_esc(table.footnote)}</div>' if table.footnote else ""
        return (
            f'<div class="table-caption">Table: {_esc(table.title)}</div>'
            f'<table class="data-table"><thead><tr>{headers_html}</tr></thead>'
            f"<tbody>{rows_html}</tbody></table>{foot}"
        )

    def build_pdf(
        self,
        job: JobRecord,
        output_pdf_path: Path,
        docx_path: Optional[Path] = None,
    ) -> str:
        """Export PDF via WeasyPrint, LibreOffice headless, or pure-Python ReportLab fallback."""
        output_pdf_path.parent.mkdir(parents=True, exist_ok=True)
        logo_path = self._resolve_logo_path(job.request.cover.logo_id)
        engine = self.settings.PDF_ENGINE

        # Tier 1: WeasyPrint (HTML/CSS -> PDF)
        if engine in {"auto", "weasyprint"}:
            try:
                weasyprint = _try_load_weasyprint(quiet=(engine == "auto"))
                if weasyprint is None:
                    raise ImportError("WeasyPrint GTK3 native dependencies are unavailable on this host.")

                html_doc = self.render_assignment_html(job, logo_path=logo_path)
                weasyprint.HTML(string=html_doc, base_url=str(output_pdf_path.parent)).write_pdf(
                    str(output_pdf_path)
                )
                return "weasyprint"
            except (ImportError, OSError, Exception) as exc:
                if engine == "weasyprint":
                    logger.warning("Explicit WeasyPrint engine failed (%s); falling back.", exc)
                else:
                    logger.info("WeasyPrint unavailable on this host (%s); trying next PDF engine.", exc)

        # Tier 2: LibreOffice headless conversion from .docx
        if engine in {"auto", "libreoffice"} and docx_path and docx_path.is_file():
            soffice = self._find_libreoffice()
            if soffice:
                try:
                    subprocess.run(
                        [
                            soffice,
                            "--headless",
                            "--convert-to",
                            "pdf",
                            "--outdir",
                            str(output_pdf_path.parent),
                            str(docx_path),
                        ],
                        check=True,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        timeout=60,
                    )
                    converted = output_pdf_path.parent / f"{docx_path.stem}.pdf"
                    if converted.is_file():
                        if converted != output_pdf_path:
                            converted.replace(output_pdf_path)
                        return "libreoffice"
                except Exception as exc:
                    logger.warning("LibreOffice headless PDF export failed: %s", exc)

        # Tier 3: ReportLab pure-Python academic PDF builder (guaranteed cross-platform)
        self._build_with_reportlab(job, output_pdf_path, logo_path=logo_path)
        return "reportlab"

    @staticmethod
    def _find_libreoffice() -> Optional[str]:
        found = shutil.which("soffice") or shutil.which("libreoffice")
        if found:
            return found
        win_candidate = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")
        return str(win_candidate) if win_candidate.is_file() else None

    def _build_with_reportlab(
        self, job: JobRecord, output_pdf_path: Path, logo_path: Optional[Path] = None
    ) -> None:
        font_regular, font_bold = _ensure_unicode_serif_font()
        base_styles = getSampleStyleSheet()
        line_spacing = float(job.request.formatting.line_spacing)
        body_leading = 12 * line_spacing

        style_h1 = ParagraphStyle(
            "VetH1",
            parent=base_styles["Heading1"],
            fontName=font_bold,
            fontSize=16,
            leading=20,
            textColor=COLOR_NAVY,
            spaceBefore=10,
            spaceAfter=6,
            keepWithNext=True,
        )
        style_h2 = ParagraphStyle(
            "VetH2",
            parent=base_styles["Heading2"],
            fontName=font_bold,
            fontSize=14,
            leading=18,
            textColor=COLOR_TEAL,
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        )
        style_body = ParagraphStyle(
            "VetBody",
            parent=base_styles["Normal"],
            fontName=font_regular,
            fontSize=12,
            leading=body_leading,
            alignment=TA_JUSTIFY,
            textColor=colors.black,
            spaceAfter=6,
        )
        style_ref = ParagraphStyle(
            "VetRef",
            parent=base_styles["Normal"],
            fontName=font_regular,
            fontSize=11.5,
            leading=14,
            alignment=TA_LEFT,
            leftIndent=28,
            firstLineIndent=-28,
            spaceAfter=6,
        )
        style_tbl_cap = ParagraphStyle(
            "VetTblCap",
            parent=base_styles["Normal"],
            fontName=font_bold,
            fontSize=11,
            leading=14,
            textColor=COLOR_NAVY,
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        )
        style_fig_cap = ParagraphStyle(
            "VetFigCap",
            parent=base_styles["Normal"],
            fontName=font_regular,
            fontSize=10,
            leading=13,
            alignment=TA_CENTER,
            textColor=COLOR_DARK,
            spaceAfter=10,
        )
        style_cell = ParagraphStyle(
            "VetCell",
            parent=base_styles["Normal"],
            fontName=font_regular,
            fontSize=9.5,
            leading=12,
            textColor=colors.black,
        )
        style_cell_hdr = ParagraphStyle(
            "VetCellHdr",
            parent=base_styles["Normal"],
            fontName=font_bold,
            fontSize=9.5,
            leading=12,
            textColor=colors.white,
        )

        cover = job.request.cover

        def on_first_page(canvas, doc_obj):
            canvas.saveState()
            w, h = A4
            if cover.template == "classic_formal":
                canvas.setStrokeColor(COLOR_NAVY)
                canvas.setLineWidth(1.5)
                canvas.rect(0.55 * inch, 0.55 * inch, w - 1.1 * inch, h - 1.1 * inch)
                canvas.setLineWidth(0.7)
                canvas.rect(0.62 * inch, 0.62 * inch, w - 1.24 * inch, h - 1.24 * inch)
            elif cover.template == "modern_bordered":
                canvas.setFillColor(COLOR_TEAL)
                canvas.rect(0, h - 0.32 * inch, w, 0.32 * inch, stroke=0, fill=1)
                canvas.rect(0.5 * inch, 0.8 * inch, 0.08 * inch, h - 1.6 * inch, stroke=0, fill=1)
            else:
                canvas.setStrokeColor(COLOR_DARK)
                canvas.setLineWidth(1.0)
                canvas.line(inch, h - 0.8 * inch, w - inch, h - 0.8 * inch)
                canvas.line(inch, 0.8 * inch, w - inch, 0.8 * inch)
            canvas.restoreState()

        def on_later_pages(canvas, doc_obj):
            canvas.saveState()
            w, _ = A4
            canvas.setFont(font_regular, 10.5)
            canvas.setFillColor(COLOR_MUTED)
            canvas.drawCentredString(w / 2.0, 0.62 * inch, f"Page {doc_obj.page}")
            canvas.restoreState()

        doc = SimpleDocTemplate(
            str(output_pdf_path),
            pagesize=A4,
            leftMargin=inch,
            rightMargin=inch,
            topMargin=inch,
            bottomMargin=inch,
            title=job.request.title,
        )

        story = []
        # Cover page content
        align_cover = TA_CENTER if cover.template == "classic_formal" else TA_LEFT
        story.append(Spacer(1, 14))
        story.append(
            Paragraph(
                _esc(cover.university_name.upper()),
                ParagraphStyle("CUni", fontName=font_bold, fontSize=16, leading=20, alignment=align_cover, textColor=COLOR_NAVY),
            )
        )
        story.append(
            Paragraph(
                _esc(cover.faculty_name),
                ParagraphStyle("CFac", fontName=font_bold, fontSize=14, leading=18, alignment=align_cover, textColor=COLOR_DARK),
            )
        )
        if cover.department_name:
            story.append(
                Paragraph(
                    f"<i>{_esc(cover.department_name)}</i>",
                    ParagraphStyle("CDept", fontName=font_regular, fontSize=12, leading=16, alignment=align_cover, textColor=COLOR_MUTED),
                )
            )
        story.append(Spacer(1, 14))

        if logo_path and logo_path.is_file():
            try:
                with Image.open(logo_path) as im:
                    lw, lh = im.size
                if lw > 0 and lh > 0:
                    target_h = 1.05 * inch
                    target_w = target_h * (lw / float(lh))
                    if target_w > 2.2 * inch:
                        target_w = 2.2 * inch
                        target_h = target_w * (lh / float(lw))
                    rl_logo = RLImage(str(logo_path), width=target_w, height=target_h)
                    rl_logo.hAlign = "CENTER" if align_cover == TA_CENTER else "LEFT"
                    story.append(rl_logo)
                    story.append(Spacer(1, 16))
            except Exception as exc:
                logger.warning("Skipping PDF logo %s: %s", logo_path, exc)

        story.append(Spacer(1, 22))
        story.append(
            Paragraph(
                "VETERINARY ACADEMIC RESEARCH ASSIGNMENT",
                ParagraphStyle("CTag", fontName=font_bold, fontSize=10.5, leading=14, alignment=align_cover, textColor=COLOR_TEAL, spaceAfter=10),
            )
        )
        story.append(
            Paragraph(
                _esc(job.request.title),
                ParagraphStyle("CTitle", fontName=font_bold, fontSize=19, leading=24, alignment=align_cover, textColor=COLOR_DARK, spaceAfter=12),
            )
        )
        story.append(
            Paragraph(
                f"<i>Target Scope: {_esc(', '.join(job.request.species))}</i>",
                ParagraphStyle("CSp", fontName=font_regular, fontSize=11, leading=15, alignment=align_cover, textColor=COLOR_MUTED, spaceAfter=28),
            )
        )

        meta_rows = [
            ["Student Name", cover.student_name],
            ["Academic Year / Grade", cover.academic_year],
            ["Program / Section", cover.section_program],
        ]
        if cover.supervisor_name.strip():
            meta_rows.append(["Supervisor", cover.supervisor_name.strip()])
        meta_rows.append(["Department", cover.department_name or cover.faculty_name])
        meta_rows.append(["Submission Date", cover.submission_date])

        styled_meta = [
            [
                Paragraph(f"<b>{_esc(k)}</b>", ParagraphStyle("MK", fontName=font_bold, fontSize=11, textColor=COLOR_NAVY)),
                Paragraph(_esc(v), ParagraphStyle("MV", fontName=font_regular, fontSize=11, textColor=COLOR_DARK)),
            ]
            for k, v in meta_rows
        ]
        meta_tbl = Table(styled_meta, colWidths=[2.2 * inch, 3.8 * inch])
        meta_style_cmds = [
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
        ]
        if cover.template == "modern_bordered":
            meta_style_cmds.extend(
                [
                    ("BOX", (0, 0), (-1, -1), 0.6, COLOR_BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                    ("BACKGROUND", (0, 0), (0, -1), COLOR_SOFT_TEAL),
                ]
            )
        meta_tbl.setStyle(TableStyle(meta_style_cmds))
        story.append(meta_tbl)

        # Mandatory break after Cover Page
        story.append(PageBreak())
        at_top = True

        tables_by_section: dict[str, list[ComparisonTable]] = {}
        for tbl in job.tables:
            tables_by_section.setdefault(tbl.placement_section_id, []).append(tbl)

        images_by_section: dict[str, list[CuratedImage]] = {}
        if job.checkpoint and job.checkpoint.images:
            for img in sorted(job.checkpoint.images, key=lambda x: x.figure_number):
                if img.included:
                    images_by_section.setdefault(img.section_id, []).append(img)

        separate = job.request.formatting.separate_intro_principles_pages

        for sec_idx, sec in enumerate(job.sections):
            is_intro = sec.is_intro or sec.title.strip().lower().startswith("introduction")
            is_principles = sec.is_principles or "principles" in sec.title.strip().lower()
            if separate and (is_intro or is_principles) and not at_top:
                story.append(PageBreak())
                at_top = True

            story.append(Paragraph(_esc(sec.title), style_h1))
            at_top = False

            for para_text in sec.paragraphs:
                story.append(Paragraph(_esc(para_text), style_body))

            for sub in sec.subsections:
                story.append(Paragraph(_esc(sub.heading), style_h2))
                for sp in sub.paragraphs:
                    story.append(Paragraph(_esc(sp), style_body))

            for tbl in tables_by_section.get(sec.id, []):
                if tbl.headers:
                    story.append(Paragraph(f"Table: {_esc(tbl.title)}", style_tbl_cap))
                    ncols = len(tbl.headers)
                    col_w = (6.27 * inch) / float(max(ncols, 1))
                    rl_rows = [[Paragraph(_esc(h), style_cell_hdr) for h in tbl.headers]]
                    for r in tbl.rows:
                        rl_rows.append(
                            [
                                Paragraph(_esc(r[c] if c < len(r) else ""), style_cell)
                                for c in range(ncols)
                            ]
                        )
                    rl_tbl = Table(rl_rows, colWidths=[col_w] * ncols, repeatRows=1)
                    cmds = [
                        ("BACKGROUND", (0, 0), (-1, 0), COLOR_TEAL),
                        ("GRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ]
                    for r_i in range(1, len(rl_rows)):
                        if r_i % 2 == 0:
                            cmds.append(("BACKGROUND", (0, r_i), (-1, r_i), COLOR_ZEBRA))
                    rl_tbl.setStyle(TableStyle(cmds))
                    story.append(rl_tbl)
                    if tbl.footnote:
                        story.append(
                            Paragraph(
                                f"<i>{_esc(tbl.footnote)}</i>",
                                ParagraphStyle("TFoot", fontName=font_regular, fontSize=9, leading=11, textColor=COLOR_MUTED, spaceBefore=3, spaceAfter=8),
                            )
                        )
                    else:
                        story.append(Spacer(1, 8))

            for img in images_by_section.get(sec.id, []):
                if img.selected.local_path and Path(img.selected.local_path).is_file():
                    try:
                        with Image.open(img.selected.local_path) as im:
                            iw, ih = im.size
                        if iw > 0 and ih > 0:
                            tw = 4.9 * inch
                            th = tw * (ih / float(iw))
                            if th > 3.5 * inch:
                                th = 3.5 * inch
                                tw = th * (iw / float(ih))
                            rl_im = RLImage(img.selected.local_path, width=tw, height=th)
                            rl_im.hAlign = "CENTER"
                            cap_p = Paragraph(
                                f"<b>Figure {img.figure_number}:</b> <i>{_esc(img.caption)}</i> "
                                f"<font size='9' color='#475569'>(Source: {_esc(img.selected.attribution)})</font>",
                                style_fig_cap,
                            )
                            story.append(KeepTogether([Spacer(1, 6), rl_im, Spacer(1, 4), cap_p]))
                    except Exception as exc:
                        logger.warning("Failed to embed image in ReportLab PDF: %s", exc)

            has_more = (sec_idx < len(job.sections) - 1) or bool(job.formatted_references)
            if separate and (is_intro or is_principles) and has_more:
                story.append(PageBreak())
                at_top = True

        if job.formatted_references:
            if not at_top:
                story.append(PageBreak())
            story.append(Paragraph("References", style_h1))
            for ref in job.formatted_references:
                story.append(Paragraph(_esc(ref), style_ref))

        doc.build(story, onFirstPage=on_first_page, onLaterPages=on_later_pages)
