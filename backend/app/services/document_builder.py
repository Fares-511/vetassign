"""Deterministic academic Word (.docx) builder with OOXML-level formatting control."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor
from PIL import Image

from app.models.schemas import ComparisonTable, CuratedImage, JobRecord

logger = logging.getLogger(__name__)

TEAL_HEX = "0F766E"
NAVY_HEX = "0F4C5C"
DARK_SLATE_HEX = "0F172A"
MUTED_SLATE_HEX = "475569"
BORDER_HEX = "CBD5E1"
ZEBRA_HEX = "F8FAFC"
SOFT_TEAL_HEX = "F0FDFA"

COLOR_TEAL = RGBColor(0x0F, 0x76, 0x6E)
COLOR_NAVY = RGBColor(0x0F, 0x4C, 0x5C)
COLOR_DARK = RGBColor(0x0F, 0x17, 0x2A)
COLOR_MUTED = RGBColor(0x47, 0x55, 0x69)
COLOR_BLACK = RGBColor(0x00, 0x00, 0x00)
COLOR_WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _set_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(old)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _set_cell_margins(cell, top: int = 100, bottom: int = 100, left: int = 130, right: int = 130) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:tcMar")):
        tc_pr.remove(old)
    mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tc_pr.append(mar)


def _set_table_borders(table, color: str = BORDER_HEX, sz: str = "4") -> None:
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders_xml = (
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(parse_xml(borders_xml))


def _set_row_header_and_nosplit(row, is_header: bool = False) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)
    if is_header:
        tbl_header = OxmlElement("w:tblHeader")
        tr_pr.append(tbl_header)


def _set_paragraph_border(paragraph, side: str, val: str = "single", sz: str = "12", color: str = TEAL_HEX, space: str = "8") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = p_pr.find(qn("w:pBdr"))
    if p_bdr is None:
        p_bdr = OxmlElement("w:pBdr")
        p_pr.append(p_bdr)
    edge = OxmlElement(f"w:{side}")
    edge.set(qn("w:val"), val)
    edge.set(qn("w:sz"), sz)
    edge.set(qn("w:space"), space)
    edge.set(qn("w:color"), color)
    p_bdr.append(edge)


def _apply_first_page_double_border(section) -> None:
    """Apply classic double-line border strictly to page 1 (cover page) via OOXML."""
    sect_pr = section._sectPr
    for old in sect_pr.findall(qn("w:pgBorders")):
        sect_pr.remove(old)
    pg_borders = parse_xml(
        f'<w:pgBorders {nsdecls("w")} w:display="firstPage" w:offsetFrom="page">'
        f'<w:top w:val="double" w:sz="12" w:space="24" w:color="{NAVY_HEX}"/>'
        f'<w:left w:val="double" w:sz="12" w:space="24" w:color="{NAVY_HEX}"/>'
        f'<w:bottom w:val="double" w:sz="12" w:space="24" w:color="{NAVY_HEX}"/>'
        f'<w:right w:val="double" w:sz="12" w:space="24" w:color="{NAVY_HEX}"/>'
        "</w:pgBorders>"
    )
    sect_pr.append(pg_borders)


def _add_page_number_footer(section) -> None:
    """Render centered page number starting from page 2 (cover page has empty footer)."""
    section.different_first_page_header_footer = True
    # Ensure page 1 footer is explicitly blank
    first_footer = section.first_page_footer
    first_footer.is_linked_to_previous = False
    for p in list(first_footer.paragraphs):
        p.text = ""

    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def _append_run(text: str = "") -> None:
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.color.rgb = COLOR_MUTED

    _append_run("Page ")

    run_fld = p.add_run()
    run_fld.font.name = "Times New Roman"
    run_fld.font.size = Pt(10.5)
    run_fld.font.color.rgb = COLOR_MUTED

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")

    run_fld._r.append(fld_begin)
    run_fld._r.append(instr)
    run_fld._r.append(fld_sep)
    run_fld._r.append(fld_end)


def _style_run(
    run,
    size_pt: float = 12.0,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = COLOR_BLACK,
) -> None:
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color


class DocumentBuilder:
    """Renders print-ready academic veterinary `.docx` files from completed jobs."""

    def __init__(self, logos_dir: Optional[Path] = None) -> None:
        self.logos_dir = logos_dir

    def _resolve_logo_path(self, logo_id: Optional[str]) -> Optional[Path]:
        if not logo_id or not self.logos_dir:
            return None
        safe_name = Path(logo_id).name
        candidate = self.logos_dir / safe_name
        if candidate.is_file():
            return candidate
        # Check with common extensions if logo_id has no extension
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            p = self.logos_dir / f"{safe_name}{ext}"
            if p.is_file():
                return p
        return None

    def build_docx(self, job: JobRecord, output_path: Path) -> Path:
        """Build complete formatted `.docx` file and return output path."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        doc = Document()

        section = doc.sections[0]
        section.page_width = Mm(210)
        section.page_height = Mm(297)
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

        normal_style = doc.styles["Normal"]
        normal_style.font.name = "Times New Roman"
        normal_style.font.size = Pt(12)
        normal_style.font.color.rgb = COLOR_BLACK
        # Ensure East Asia/Complex Script fallback also resolves cleanly
        rpr = normal_style.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        rfonts.set(qn("w:ascii"), "Times New Roman")
        rfonts.set(qn("w:hAnsi"), "Times New Roman")
        rfonts.set(qn("w:cs"), "Times New Roman")

        _add_page_number_footer(section)

        # 1. Cover Page
        logo_path = self._resolve_logo_path(job.request.cover.logo_id)
        template = job.request.cover.template
        if template == "classic_formal":
            _apply_first_page_double_border(section)
            self._render_cover_classic_formal(doc, job, logo_path)
        elif template == "modern_bordered":
            self._render_cover_modern_bordered(doc, job, logo_path)
        else:
            self._render_cover_clean_minimal(doc, job, logo_path)

        # Mandatory page break after cover page
        doc.add_page_break()
        at_page_top = True

        # Index attached tables and figures by section_id
        tables_by_section: dict[str, list[ComparisonTable]] = {}
        for tbl in job.tables:
            tables_by_section.setdefault(tbl.placement_section_id, []).append(tbl)

        images_by_section: dict[str, list[CuratedImage]] = {}
        if job.checkpoint and job.checkpoint.images:
            for img in sorted(job.checkpoint.images, key=lambda x: x.figure_number):
                if img.included:
                    images_by_section.setdefault(img.section_id, []).append(img)

        separate_pages = job.request.formatting.separate_intro_principles_pages
        line_spacing = float(job.request.formatting.line_spacing)

        # 2. Body Sections with Smart Page Breaks
        for sec_idx, sec in enumerate(job.sections):
            is_intro = sec.is_intro or sec.title.strip().lower().startswith("introduction")
            is_principles = sec.is_principles or "principles" in sec.title.strip().lower()

            if separate_pages and (is_intro or is_principles) and not at_page_top:
                doc.add_page_break()
                at_page_top = True

            self._add_heading_1(doc, sec.title)
            at_page_top = False

            for para_text in sec.paragraphs:
                self._add_body_paragraph(doc, para_text, line_spacing)

            for sub in sec.subsections:
                self._add_heading_2(doc, sub.heading)
                for sub_para in sub.paragraphs:
                    self._add_body_paragraph(doc, sub_para, line_spacing)

            for tbl in tables_by_section.get(sec.id, []):
                self._add_comparison_table(doc, tbl)

            for img in images_by_section.get(sec.id, []):
                self._add_figure(doc, img)

            has_more_content = (sec_idx < len(job.sections) - 1) or bool(job.formatted_references)
            if separate_pages and (is_intro or is_principles) and has_more_content:
                doc.add_page_break()
                at_page_top = True

        # Attach any orphan tables whose placement_section_id wasn't matched
        matched_section_ids = {s.id for s in job.sections}
        for tbl in job.tables:
            if tbl.placement_section_id not in matched_section_ids:
                self._add_comparison_table(doc, tbl)
                at_page_top = False

        # 3. References Section (Mandatory Page Break Before References)
        if job.formatted_references:
            if not at_page_top:
                doc.add_page_break()
            self._add_heading_1(doc, "References")
            for ref in job.formatted_references:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                pf = p.paragraph_format
                pf.left_indent = Inches(0.45)
                pf.first_line_indent = Inches(-0.45)
                pf.line_spacing = 1.15
                pf.space_after = Pt(6)
                r = p.add_run(ref)
                _style_run(r, size_pt=11.5, color=COLOR_BLACK)

        doc.save(str(output_path))
        return output_path

    @staticmethod
    def _insert_logo(doc: Document, logo_path: Optional[Path], align=WD_ALIGN_PARAGRAPH.CENTER, max_height_in: float = 1.15) -> None:
        if not logo_path or not logo_path.is_file():
            return
        try:
            with Image.open(logo_path) as im:
                w, h = im.size
            if w <= 0 or h <= 0:
                return
            aspect = w / float(h)
            height_in = min(max_height_in, 2.2 / max(aspect, 0.4))
            p = doc.add_paragraph()
            p.alignment = align
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(8)
            run = p.add_run()
            run.add_picture(str(logo_path), height=Inches(height_in))
        except Exception as exc:
            logger.warning("Skipping logo %s due to error: %s", logo_path, exc)

    def _render_cover_classic_formal(
        self, doc: Document, job: JobRecord, logo_path: Optional[Path]
    ) -> None:
        cover = job.request.cover
        p_uni = doc.add_paragraph()
        p_uni.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_uni.paragraph_format.space_before = Pt(18)
        p_uni.paragraph_format.space_after = Pt(4)
        _style_run(p_uni.add_run(cover.university_name.upper()), 16, bold=True, color=COLOR_NAVY)

        p_fac = doc.add_paragraph()
        p_fac.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_fac.paragraph_format.space_after = Pt(4)
        _style_run(p_fac.add_run(cover.faculty_name), 14, bold=True, color=COLOR_DARK)

        if cover.department_name:
            p_dept = doc.add_paragraph()
            p_dept.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_dept.paragraph_format.space_after = Pt(14)
            _style_run(p_dept.add_run(cover.department_name), 12, italic=True, color=COLOR_MUTED)

        self._insert_logo(doc, logo_path, align=WD_ALIGN_PARAGRAPH.CENTER, max_height_in=1.2)

        p_rule_top = doc.add_paragraph()
        p_rule_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_rule_top.paragraph_format.space_before = Pt(28)
        p_rule_top.paragraph_format.space_after = Pt(12)
        _set_paragraph_border(p_rule_top, "top", val="single", sz="8", color=NAVY_HEX, space="10")
        _style_run(
            p_rule_top.add_run("VETERINARY ACADEMIC RESEARCH ASSIGNMENT"),
            11,
            bold=True,
            color=COLOR_TEAL,
        )

        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_title.paragraph_format.space_before = Pt(12)
        p_title.paragraph_format.space_after = Pt(12)
        p_title.paragraph_format.line_spacing = 1.25
        _style_run(p_title.add_run(job.request.title), 19, bold=True, color=COLOR_DARK)

        p_sp = doc.add_paragraph()
        p_sp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_sp.paragraph_format.space_after = Pt(36)
        _set_paragraph_border(p_sp, "bottom", val="single", sz="8", color=NAVY_HEX, space="14")
        species_line = "Target Scope: " + ", ".join(job.request.species)
        _style_run(p_sp.add_run(species_line), 11, italic=True, color=COLOR_MUTED)

        self._render_cover_metadata_table(doc, job, boxed=False)

    def _render_cover_modern_bordered(
        self, doc: Document, job: JobRecord, logo_path: Optional[Path]
    ) -> None:
        cover = job.request.cover
        # Full-width Deep Teal top accent banner
        banner = doc.add_table(rows=1, cols=1)
        banner.alignment = WD_TABLE_ALIGNMENT.CENTER
        banner.autofit = False
        cell = banner.cell(0, 0)
        cell.width = Inches(6.27)
        _set_cell_shading(cell, TEAL_HEX)
        _set_cell_margins(cell, top=180, bottom=180, left=220, right=220)

        p1 = cell.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p1.paragraph_format.space_after = Pt(3)
        _style_run(p1.add_run(cover.university_name.upper()), 14, bold=True, color=COLOR_WHITE)

        p2 = cell.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p2.paragraph_format.space_after = Pt(2)
        _style_run(p2.add_run(cover.faculty_name), 12, bold=True, color=RGBColor(0xCC, 0xFB, 0xF1))

        if cover.department_name:
            p3 = cell.add_paragraph()
            p3.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p3.paragraph_format.space_after = Pt(0)
            _style_run(p3.add_run(cover.department_name), 10.5, color=RGBColor(0xE2, 0xE8, 0xF0))

        self._insert_logo(doc, logo_path, align=WD_ALIGN_PARAGRAPH.LEFT, max_height_in=1.05)

        p_tag = doc.add_paragraph()
        p_tag.paragraph_format.space_before = Pt(36)
        p_tag.paragraph_format.space_after = Pt(6)
        _style_run(p_tag.add_run("FACULTY OF VETERINARY MEDICINE  |  ACADEMIC PAPER"), 10, bold=True, color=COLOR_TEAL)

        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_title.paragraph_format.left_indent = Inches(0.18)
        p_title.paragraph_format.space_before = Pt(4)
        p_title.paragraph_format.space_after = Pt(12)
        p_title.paragraph_format.line_spacing = 1.2
        _set_paragraph_border(p_title, "left", val="single", sz="24", color=TEAL_HEX, space="12")
        _style_run(p_title.add_run(job.request.title), 19, bold=True, color=COLOR_DARK)

        p_sp = doc.add_paragraph()
        p_sp.paragraph_format.space_after = Pt(36)
        _style_run(
            p_sp.add_run("Veterinary Focus: " + " • ".join(job.request.species)),
            11,
            italic=True,
            color=COLOR_MUTED,
        )

        self._render_cover_metadata_table(doc, job, boxed=True)

    def _render_cover_clean_minimal(
        self, doc: Document, job: JobRecord, logo_path: Optional[Path]
    ) -> None:
        cover = job.request.cover
        p_head = doc.add_paragraph()
        p_head.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_head.paragraph_format.space_before = Pt(14)
        p_head.paragraph_format.space_after = Pt(4)
        _set_paragraph_border(p_head, "top", val="single", sz="6", color=DARK_SLATE_HEX, space="10")
        _style_run(p_head.add_run(cover.university_name), 13, bold=True, color=COLOR_DARK)

        p_sub = doc.add_paragraph()
        p_sub.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_sub.paragraph_format.space_after = Pt(18)
        subtitle = cover.faculty_name + (f" — {cover.department_name}" if cover.department_name else "")
        _style_run(p_sub.add_run(subtitle), 11, color=COLOR_MUTED)

        self._insert_logo(doc, logo_path, align=WD_ALIGN_PARAGRAPH.LEFT, max_height_in=0.95)

        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_title.paragraph_format.space_before = Pt(48)
        p_title.paragraph_format.space_after = Pt(14)
        p_title.paragraph_format.line_spacing = 1.25
        _style_run(p_title.add_run(job.request.title), 20, bold=True, color=COLOR_DARK)

        p_sp = doc.add_paragraph()
        p_sp.paragraph_format.space_after = Pt(54)
        _set_paragraph_border(p_sp, "bottom", val="single", sz="4", color=BORDER_HEX, space="16")
        _style_run(p_sp.add_run("Species Coverage: " + ", ".join(job.request.species)), 11, color=COLOR_MUTED)

        self._render_cover_metadata_table(doc, job, boxed=False)

    def _render_cover_metadata_table(self, doc: Document, job: JobRecord, boxed: bool) -> None:
        cover = job.request.cover
        rows_data: list[tuple[str, str]] = [
            ("Student Name", cover.student_name),
            ("Academic Year / Grade", cover.academic_year),
            ("Program / Section", cover.section_program),
        ]
        if cover.supervisor_name.strip():
            rows_data.append(("Supervisor", cover.supervisor_name.strip()))
        rows_data.append(("Department", cover.department_name or cover.faculty_name))
        rows_data.append(("Submission Date", cover.submission_date))

        tbl = doc.add_table(rows=len(rows_data), cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False

        if boxed:
            _set_table_borders(tbl, color=BORDER_HEX, sz="4")
        else:
            tbl_pr = tbl._tbl.tblPr
            for old in tbl_pr.findall(qn("w:tblBorders")):
                tbl_pr.remove(old)
            tbl_pr.append(
                parse_xml(
                    f'<w:tblBorders {nsdecls("w")}>'
                    '<w:top w:val="none"/><w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
                    f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{BORDER_HEX}"/>'
                    f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{BORDER_HEX}"/>'
                    "</w:tblBorders>"
                )
            )

        for idx, (label, value) in enumerate(rows_data):
            row = tbl.rows[idx]
            _set_row_header_and_nosplit(row, is_header=False)
            c0, c1 = row.cells[0], row.cells[1]
            c0.width = Inches(2.2)
            c1.width = Inches(3.8)
            _set_cell_margins(c0, top=90, bottom=90, left=120, right=120)
            _set_cell_margins(c1, top=90, bottom=90, left=120, right=120)
            if boxed:
                _set_cell_shading(c0, SOFT_TEAL_HEX)
            p0 = c0.paragraphs[0]
            p0.paragraph_format.space_after = Pt(0)
            _style_run(p0.add_run(label), 11, bold=True, color=COLOR_NAVY)

            p1 = c1.paragraphs[0]
            p1.paragraph_format.space_after = Pt(0)
            _style_run(p1.add_run(value), 11, color=COLOR_DARK)

    @staticmethod
    def _add_heading_1(doc: Document, title: str) -> None:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.keep_with_next = True
        pf.space_before = Pt(14)
        pf.space_after = Pt(6)
        _set_paragraph_border(p, "bottom", val="single", sz="4", color=BORDER_HEX, space="3")
        _style_run(p.add_run(title), 16, bold=True, color=COLOR_NAVY)

    @staticmethod
    def _add_heading_2(doc: Document, title: str) -> None:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.keep_with_next = True
        pf.space_before = Pt(10)
        pf.space_after = Pt(4)
        _style_run(p.add_run(title), 14, bold=True, color=COLOR_TEAL)

    @staticmethod
    def _add_body_paragraph(doc: Document, text: str, line_spacing: float) -> None:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.line_spacing = line_spacing
        pf.space_before = Pt(0)
        pf.space_after = Pt(6)
        _style_run(p.add_run(text), 12, color=COLOR_BLACK)

    @staticmethod
    def _add_comparison_table(doc: Document, table_data: ComparisonTable) -> None:
        if not table_data.headers:
            return

        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_cap.paragraph_format.keep_with_next = True
        p_cap.paragraph_format.space_before = Pt(10)
        p_cap.paragraph_format.space_after = Pt(4)
        _style_run(p_cap.add_run(f"Table: {table_data.title}"), 11, bold=True, color=COLOR_NAVY)

        ncols = len(table_data.headers)
        nrows = 1 + len(table_data.rows)
        tbl = doc.add_table(rows=nrows, cols=ncols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        _set_table_borders(tbl, color=BORDER_HEX, sz="4")

        total_width = 6.27
        col_width = Inches(total_width / float(max(ncols, 1)))

        # Header row with XML tblHeader repeat flag
        hdr_row = tbl.rows[0]
        _set_row_header_and_nosplit(hdr_row, is_header=True)
        for c_idx, header_text in enumerate(table_data.headers):
            cell = hdr_row.cells[c_idx]
            cell.width = col_width
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_shading(cell, TEAL_HEX)
            _set_cell_margins(cell, top=100, bottom=100, left=110, right=110)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.1
            _style_run(p.add_run(str(header_text)), 10, bold=True, color=COLOR_WHITE)

        # Data rows
        for r_idx, row_vals in enumerate(table_data.rows):
            row = tbl.rows[r_idx + 1]
            _set_row_header_and_nosplit(row, is_header=False)
            fill = ZEBRA_HEX if r_idx % 2 == 1 else "FFFFFF"
            for c_idx in range(ncols):
                val = str(row_vals[c_idx]) if c_idx < len(row_vals) else ""
                cell = row.cells[c_idx]
                cell.width = col_width
                cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                _set_cell_shading(cell, fill)
                _set_cell_margins(cell, top=85, bottom=85, left=110, right=110)
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.15
                _style_run(p.add_run(val), 9.5, bold=(c_idx == 0), color=COLOR_BLACK)

        if table_data.footnote:
            p_fn = doc.add_paragraph()
            p_fn.paragraph_format.space_before = Pt(3)
            p_fn.paragraph_format.space_after = Pt(8)
            _style_run(p_fn.add_run(table_data.footnote), 9.5, italic=True, color=COLOR_MUTED)
        else:
            p_sp = doc.add_paragraph()
            p_sp.paragraph_format.space_before = Pt(0)
            p_sp.paragraph_format.space_after = Pt(6)

    @staticmethod
    def _add_figure(doc: Document, img_entry: CuratedImage) -> None:
        local_str = img_entry.selected.local_path
        if not local_str:
            return
        img_path = Path(local_str)
        if not img_path.is_file():
            return

        try:
            with Image.open(img_path) as im:
                w, h = im.size
            if w <= 0 or h <= 0:
                return
        except Exception as exc:
            logger.warning("Failed to open image %s for Word embedding: %s", img_path, exc)
            return

        # Constrain width to 4.8-5.3 inches while avoiding tall overflow
        target_width_in = 5.0
        scaled_height_in = target_width_in * (h / float(w))
        if scaled_height_in > 3.7:
            scaled_height_in = 3.7
            target_width_in = max(3.6, min(5.4, scaled_height_in * (w / float(h))))

        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.keep_with_next = True
        p_img.paragraph_format.space_before = Pt(8)
        p_img.paragraph_format.space_after = Pt(4)
        run = p_img.add_run()
        run.add_picture(str(img_path), width=Inches(target_width_in))

        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.keep_together = True
        p_cap.paragraph_format.space_before = Pt(0)
        p_cap.paragraph_format.space_after = Pt(10)
        p_cap.paragraph_format.line_spacing = 1.15
        _style_run(
            p_cap.add_run(f"Figure {img_entry.figure_number}: "),
            10,
            bold=True,
            color=COLOR_NAVY,
        )
        _style_run(
            p_cap.add_run(f"{img_entry.caption} "),
            10,
            italic=True,
            color=COLOR_DARK,
        )
        _style_run(
            p_cap.add_run(f"(Source: {img_entry.selected.attribution})"),
            9,
            color=COLOR_MUTED,
        )
