#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 15.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from pathlib import Path
from docx import Document, oxml
from docx.shared import Cm, Pt
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from sqlalchemy.orm import Session

from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.criminal_case import CriminalCase
from sours.models.case_inventory import CaseInventory
from sours.services.docx_helper import DocxHelper
from sours.services.inventory_service import InventoryService

class CaseSpecialDocsService:
    """Сервис формирования обложки дела, 3-колоночной внутренней описи томов и хронометража (.docx)."""

    @staticmethod
    def _create_inventory_word_doc(user_label: str = "") -> Document:
        """Создаёт и настраивает документ Word для внутренней описи (поля 3/1/2/2 см, переплёт 0.5 см)."""
        doc = Document()
        doc._body.clear_content()

        cp = doc.core_properties
        cp.author = f"Пользователь {user_label} — АРМ Следователя (Дознавателя)"
        cp.title = "Опись по делу"
        cp.language = "ru-RU"

        sec = doc.sections[0]
        sec.orientation = WD_ORIENT.PORTRAIT
        sec.page_height = Cm(29.7)
        sec.page_width = Cm(21.0)
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(2.0)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(1.0)
        sec.gutter = Cm(0.0)
        sec.header_distance = Cm(0.0)
        sec.footer_distance = Cm(0.5)

        footer = sec.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_foot = footer.add_run("Создано в АРМ Следователя (Дознавателя)")
        r_foot.font.name = "Times New Roman"
        r_foot.font.size = Pt(9)

        # Язык проверки правописания ru-RU и сброс интервалов стилей
        rpr_nodes = doc.styles.element.xpath("./w:docDefaults/w:rPrDefault/w:rPr")
        if rpr_nodes:
            lang_nodes = rpr_nodes[0].xpath("w:lang")
            if lang_nodes:
                lang_nodes[0].set(oxml.shared.qn("w:val"), "ru-RU")

        for st in doc.styles:
            if hasattr(st, "paragraph_format"):
                st.paragraph_format.space_before = Pt(0)
                st.paragraph_format.space_after = Pt(0)
            if hasattr(st, "font"):
                st.font.name = "Times New Roman"
                st.font.size = Pt(12)

        return doc

    @staticmethod
    def _insert_inventory_table(doc: Document):
        """Вставляет таблицу описи из 3 колонок с ширинами 1.2 см, 13.8 см и 2.0 см."""
        names = ["№\nп/п", "Наименование документа", "листы"]
        cols_sizes = [1.2, 13.8, 2.0]

        table = doc.add_table(rows=1, cols=3, style="Table Grid")
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False

        for i, w_cm in enumerate(cols_sizes):
            table.columns[i].width = Cm(w_cm)

        hdr_cells = table.rows[0].cells
        for i, title in enumerate(names):
            hdr_cells[i].width = Cm(cols_sizes[i])
            hdr_cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = hdr_cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(title)
            run.font.name = "Times New Roman"
            run.font.size = Pt(12)
            run.font.bold = True

        return table

    @staticmethod
    def _insert_inventory_row(table, npp: int, title: str, sheets_str: str) -> None:
        """Добавляет строку документа в таблицу описи (11 пт: право, по ширине, по центру)."""
        cols_sizes = [1.2, 13.8, 2.0]
        row_cells = table.add_row().cells
        for i, w_cm in enumerate(cols_sizes):
            row_cells[i].width = Cm(w_cm)

        p0 = row_cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r0 = p0.add_run(f"{npp}.")
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(11)

        p1 = row_cells[1].paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r1 = p1.add_run(title)
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(11)

        p2 = row_cells[2].paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r2 = p2.add_run(sheets_str)
        r2.font.name = "Times New Roman"
        r2.font.size = Pt(11)

    @staticmethod
    def _format_emp_short(emp) -> str:
        """Формирует краткую подпись сотрудника в формате 'И.О. Фамилия'."""
        if not emp:
            return "_______________"
        ini_f = f"{emp.first_name[0]}." if getattr(emp, "first_name", None) else ""
        ini_m = f"{emp.middle_name[0]}." if getattr(emp, "middle_name", None) else ""
        last = getattr(emp, "last_name", "") or ""
        return f"{ini_f}{ini_m} {last}".strip() or getattr(emp, "full_name", "_______________")

    @classmethod
    def _insert_signature(cls, doc: Document, case: CriminalCase) -> None:
        """Добавляет блок подписи исполнителя с правым табулятором на 17 см."""
        doc.add_paragraph("")
        inv = case.lead_investigator
        post_line = f"\n{inv.position}" if (inv and inv.position) else ""
        fio_line = cls._format_emp_short(inv)

        sig_p = doc.add_paragraph()
        sig_p.paragraph_format.tab_stops.add_tab_stop(Cm(17.0), WD_TAB_ALIGNMENT.RIGHT)
        r = sig_p.add_run(f"Опись составил: {post_line}\t{fio_line}")
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)

    @classmethod
    def generate_inventory_docx(cls, session: Session, case: CriminalCase) -> Path:
        """Формирует единый файл внутренней описи в Word с разбивкой по томам, итогами и подписями."""
        InventoryService.recalculate_all_volumes(session, case_id=case.id)
        session.commit()

        items = (
            session.query(CaseInventory)
            .filter(CaseInventory.case_id == case.id, CaseInventory.is_deleted.is_(False))
            .order_by(CaseInventory.volume_number.asc(), CaseInventory.order_number.asc())
            .all()
        )

        volumes_map: dict[int, list[CaseInventory]] = {}
        for it in items:
            volumes_map.setdefault(it.volume_number, []).append(it)
        if not volumes_map:
            volumes_map[1] = []

        user_lbl = cls._format_emp_short(case.lead_investigator) if case.lead_investigator else ""

        doc = cls._create_inventory_word_doc(user_lbl)
        vol_numbers = sorted(volumes_map.keys())

        for idx_v, vol_num in enumerate(vol_numbers):
            if idx_v > 0:
                doc.add_page_break()

            top = doc.add_paragraph()
            top.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r_top = top.add_run(f"ОПИСЬ ДОКУМЕНТОВ\nв деле № {case.case_number}")
            r_top.font.name = "Times New Roman"
            r_top.font.size = Pt(12)
            r_top.bold = True

            vol_p = doc.add_paragraph()
            vol_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r_vol = vol_p.add_run(f"Том № {vol_num}")
            r_vol.font.name = "Times New Roman"
            r_vol.font.size = Pt(12)

            doc.add_paragraph("")
            table_inv = cls._insert_inventory_table(doc)

            npp = 0
            sheets = 0
            for it in volumes_map[vol_num]:
                npp += 1
                sheets += int(it.pages_count or 1)
                date_sfx = f" от {it.document_date.strftime('%d.%m.%Y')} г." if it.document_date else ""
                sheets_str = str(it.page_start) if it.page_start == it.page_end else f"{it.page_start}-{it.page_end}"
                cls._insert_inventory_row(table_inv, npp, f"{it.document_title}{date_sfx}", sheets_str)

            is_last = (idx_v == len(vol_numbers) - 1)
            tot_text = (
                f"В томе документов: {npp} на {sheets} листах."
                if is_last
                else f"Всего документов {npp} на {sheets} листах."
            )
            tot_p = doc.add_paragraph()
            tot_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r_tot = tot_p.add_run(tot_text)
            r_tot.font.name = "Times New Roman"
            r_tot.font.size = Pt(12)

            cls._insert_signature(doc, case)

        out_path = (
            SettingsService.ensure_case_tree(case)
            / f"Внутренняя_опись_УД_{SettingsService.sanitize_folder_name(case.case_number)}.docx"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path))
        return out_path

    @staticmethod
    def generate_cover_docx(session: Session, case: CriminalCase) -> Path:
        """Формирует титульную обложку уголовного дела в формате .docx."""
        doc = DocxHelper.create_centered_doc(f"УГОЛОВНОЕ ДЕЛО № {case.case_number}")
        doc.add_paragraph(f"Возбуждено: {case.initiation_datetime.strftime('%d.%m.%Y')} г.")
        doc.add_paragraph(f"Форма расследования: {LabelsRu.investigation_form(case.investigation_form)}")
        doc.add_paragraph(f"Краткая фабула: {case.short_summary or '—'}")
        if case.lead_investigator:
            doc.add_paragraph(f"В производстве: {case.lead_investigator.position} {case.lead_investigator.full_name}")
        out_path = (
            SettingsService.ensure_case_tree(case)
            / f"Обложка_УД_{SettingsService.sanitize_folder_name(case.case_number)}.docx"
        )
        return DocxHelper.finalize_and_save(doc, out_path)

    @staticmethod
    def generate_chronometry_docx(session: Session, case: CriminalCase) -> Path:
        """Формирует хронометраж следственных и процессуальных действий по делу в .docx."""
        InventoryService.recalculate_all_volumes(session, case_id=case.id)
        items = (
            session.query(CaseInventory)
            .filter(CaseInventory.case_id == case.id, CaseInventory.is_deleted.is_(False))
            .order_by(CaseInventory.document_date.asc(), CaseInventory.volume_number.asc(), CaseInventory.order_number.asc())
            .all()
        )
        doc = DocxHelper.create_centered_doc(f"ХРОНОМЕТРАЖ РАССЛЕДОВАНИЯ\nпо уголовному делу № {case.case_number}")
        rows_data = [
            [
                it.document_date.strftime("%d.%m.%Y") if it.document_date else "—",
                it.chronometry_time or "—",
                it.document_title,
                f"Том {it.volume_number}, л.д. {it.page_start}" if it.page_start == it.page_end
                else f"Том {it.volume_number}, л.д. {it.page_start}-{it.page_end}",
            ]
            for it in items
        ]
        DocxHelper.add_grid_table(doc, ["Дата", "Время", "Процессуальное действие / документ", "Том, листы"], rows_data)
        out_path = (
            SettingsService.ensure_case_tree(case)
            / f"Хронометраж_УД_{SettingsService.sanitize_folder_name(case.case_number)}.docx"
        )
        return DocxHelper.finalize_and_save(doc, out_path, is_table_doc=True)
