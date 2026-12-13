#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from collections import defaultdict
from pathlib import Path
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from sqlalchemy.orm import Session

from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.criminal_case import CriminalCase
from sours.models.case_inventory import CaseInventory
from sours.services.docx_helper import DocxHelper
from sours.services.inventory_service import InventoryService

class CaseSpecialDocsService:
    """Формирование специальных процессуальных документов дела: Обложки, Описи по томам и Хронометража."""

    @staticmethod
    def _recalc_and_get_path(session: Session, case: CriminalCase, prefix: str) -> Path:
        """Пересчитывает тома и листы описи и возвращает выходной путь документа в папке дела."""
        InventoryService.recalculate_all_volumes(session, case.id)
        session.commit()
        case_dir = SettingsService.ensure_case_tree(case)
        safe_num = SettingsService.sanitize_folder_name(case.case_number)
        return case_dir / f"{prefix}_{safe_num}.docx"

    @classmethod
    def generate_cover_docx(cls, session: Session, case: CriminalCase) -> Path:
        """Формирует титульный лист (Обложку) уголовного дела в формате .docx."""
        out_path = cls._recalc_and_get_path(session, case, "Обложка_УД")
        items = [it for it in case.inventory_items if not it.is_deleted]
        max_vol = max((it.volume_number for it in items), default=1)

        inv = case.lead_investigator
        dept_name = inv.department.name if (inv and inv.department) else "Следственный отдел / Орган дознания"
        inv_line = f"{inv.position} {inv.rank or ''} {inv.full_name}".strip() if inv else "—"
        eps = [e for e in case.episodes if not e.is_deleted]
        quals = ", ".join(dict.fromkeys(e.uk_qualification for e in eps if e.uk_qualification)) or "—"
        accused_list = [p.full_name for p in case.participants if not p.is_deleted and p.role_type in ("accused", "suspect")]

        doc = Document()
        p_top = doc.add_paragraph()
        p_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_top.add_run(f"{dept_name.upper()}\n\n").bold = True
        r_num = p_top.add_run(f"УГОЛОВНОЕ ДЕЛО № {case.case_number}\n")
        r_num.bold = True
        r_num.font.size = Pt(18)

        doc.add_paragraph(f"Форма расследования: {LabelsRu.investigation_form(case.investigation_form)}")
        doc.add_paragraph(f"Квалификация преступления: {quals}")
        doc.add_paragraph(f"Обвиняемый (подозреваемый): {', '.join(accused_list) if accused_list else 'не установлено'}")
        doc.add_paragraph(f"Краткая фабула: {case.short_summary}")
        doc.add_paragraph(f"Возбуждено: {case.initiation_datetime.strftime('%d.%m.%Y')} г.")
        doc.add_paragraph(f"В производстве: {inv_line}")
        doc.add_paragraph(f"Количество томов: {max_vol} (Том № 1)")
        return DocxHelper.finalize_and_save(doc, out_path)

    @classmethod
    def generate_inventory_docx(cls, session: Session, case: CriminalCase) -> Path:
        """Формирует внутреннюю опись документов уголовного дела с разбивкой по томам (по 250 листов)."""
        out_path = cls._recalc_and_get_path(session, case, "Внутренняя_опись_УД")
        items = sorted([it for it in case.inventory_items if not it.is_deleted], key=lambda x: (x.volume_number, x.order_number))
        by_vol = defaultdict(list)
        for it in items:
            by_vol[it.volume_number].append(it)
        if not by_vol:
            by_vol[1] = []

        doc = Document()
        for idx_v, vol_num in enumerate(sorted(by_vol.keys())):
            if idx_v > 0:
                doc.add_page_break()
            p_hdr = doc.add_paragraph()
            p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_hdr.add_run(f"ВНУТРЕННЯЯ ОПИСЬ\nдокументов уголовного дела № {case.case_number}\nТом № {vol_num}").bold = True

            vol_items: list[CaseInventory] = by_vol[vol_num]
            rows_data = [
                [
                    str(it.order_number),
                    it.document_title,
                    it.document_date.strftime("%d.%m.%Y") if it.document_date else "—",
                    f"{it.page_start}-{it.page_end}" if it.page_start != it.page_end else str(it.page_start),
                    it.reference_text or "",
                ]
                for it in vol_items
            ]
            DocxHelper.add_grid_table(doc, ["№ п/п", "Наименование документа", "Дата документа", "Листы дела", "Примечание"], rows_data)
            total_pages = max((it.page_end for it in vol_items), default=0)
            doc.add_paragraph(f"\nИтого в томе № {vol_num} документов: {len(vol_items)}, пронумеровано листов: {total_pages}.")

        return DocxHelper.finalize_and_save(doc, out_path, is_table_doc=True)

    @classmethod
    def generate_chronometry_docx(cls, session: Session, case: CriminalCase) -> Path:
        """Формирует сводную хронологическую ведомость (хронометраж) следственных действий и решений."""
        out_path = cls._recalc_and_get_path(session, case, "Хронометраж_УД")
        events = [[
            case.initiation_datetime.strftime("%d.%m.%Y %H:%M"),
            f"Возбуждение уголовного дела № {case.case_number} ({case.initiation_grounds or 'ст. 146 УПК РФ'})",
            "Том 1, л.д. 1",
        ]]
        for d in sorted([x for x in case.decisions if not x.is_deleted], key=lambda x: x.decision_date):
            events.append([d.decision_date.strftime("%d.%m.%Y"), f"{LabelsRu.decision_type(d.decision_type)} ({d.grounds_article or ''}) {d.notes or ''}".strip(), "—"])
        for it in sorted([x for x in case.inventory_items if not x.is_deleted], key=lambda x: (x.volume_number, x.order_number)):
            dt_str = f"{it.document_date.strftime('%d.%m.%Y')} {it.chronometry_time or ''}".strip() if it.document_date else "—"
            events.append([dt_str, it.document_title, f"Том {it.volume_number}, л.д. {it.page_start}-{it.page_end}"])

        doc = DocxHelper.create_centered_doc(f"ХРОНОМЕТРАЖ\nрасследования уголовного дела № {case.case_number}")
        DocxHelper.add_grid_table(doc, ["Дата / время", "Процессуальное действие / решение", "Листы дела"], events)
        return DocxHelper.finalize_and_save(doc, out_path, is_table_doc=True)

