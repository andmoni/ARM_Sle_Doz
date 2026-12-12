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
from sours.services.inventory_service import InventoryService

class CaseSpecialDocsService:
    """Формирование специальных процессуальных документов дела: Обложки, Описи по томам и Хронометража."""

    @staticmethod
    def generate_cover_docx(session: Session, case: CriminalCase) -> Path:
        """Формирует титульный лист (Обложку) уголовного дела в формате .docx."""
        InventoryService.recalculate_all_volumes(session, case.id)
        session.commit()

        items = [it for it in case.inventory_items if not it.is_deleted]
        max_vol = max((it.volume_number for it in items), default=1)

        inv = case.lead_investigator
        dept_name = inv.department.name if (inv and inv.department) else "Следственный отдел / Орган дознания"
        inv_line = f"{inv.position} {inv.rank or ''} {inv.full_name}".strip() if inv else "—"

        eps = [e for e in case.episodes if not e.is_deleted]
        quals = ", ".join(dict.fromkeys(e.uk_qualification for e in eps if e.uk_qualification)) or "—"

        accused_list = [
            p.full_name for p in case.participants
            if not p.is_deleted and p.role_type in ("accused", "suspect")
        ]
        accused_str = ", ".join(accused_list) if accused_list else "не установлено"

        doc = Document()
        p_top = doc.add_paragraph()
        p_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_top.add_run(f"{dept_name.upper()}\n\n").bold = True
        r_num = p_top.add_run(f"УГОЛОВНОЕ ДЕЛО № {case.case_number}\n")
        r_num.bold = True
        r_num.font.size = Pt(18)

        doc.add_paragraph(f"Форма расследования: {LabelsRu.investigation_form(case.investigation_form)}")
        doc.add_paragraph(f"Квалификация преступления: {quals}")
        doc.add_paragraph(f"Обвиняемый (подозреваемый): {accused_str}")
        doc.add_paragraph(f"Краткая фабула: {case.short_summary}")
        doc.add_paragraph(f"Возбуждено: {case.initiation_datetime.strftime('%d.%m.%Y')} г.")
        doc.add_paragraph(f"В производстве: {inv_line}")
        doc.add_paragraph(f"Количество томов: {max_vol} (Том № 1)")

        SettingsService.apply_to_docx(doc)
        case_dir = SettingsService.ensure_case_tree(case)
        safe_num = SettingsService.sanitize_folder_name(case.case_number)
        out_path = case_dir / f"Обложка_УД_{safe_num}.docx"
        doc.save(str(out_path))
        return out_path

    @staticmethod
    def generate_inventory_docx(session: Session, case: CriminalCase) -> Path:
        """Формирует внутреннюю опись документов уголовного дела с разбивкой по томам (по 250 листов)."""
        InventoryService.recalculate_all_volumes(session, case.id)
        session.commit()

        items = sorted(
            [it for it in case.inventory_items if not it.is_deleted],
            key=lambda x: (x.volume_number, x.order_number),
        )
        by_vol = defaultdict(list)
        for it in items:
            by_vol[it.volume_number].append(it)
        if not by_vol:
            by_vol[1] = []

        doc = Document()
        first = True
        for vol_num in sorted(by_vol.keys()):
            if not first:
                doc.add_page_break()
            first = False

            p_hdr = doc.add_paragraph()
            p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_hdr.add_run(f"ВНУТРЕННЯЯ ОПИСЬ\nдокументов уголовного дела № {case.case_number}\nТом № {vol_num}").bold = True

            tbl = doc.add_table(rows=1, cols=5)
            tbl.style = "Table Grid"
            headers = ["№ п/п", "Наименование документа", "Дата документа", "Листы дела", "Примечание"]
            for idx, h in enumerate(headers):
                tbl.rows[0].cells[idx].paragraphs[0].add_run(h).bold = True

            vol_items: list[CaseInventory] = by_vol[vol_num]
            for it in vol_items:
                cells = tbl.add_row().cells
                cells[0].text = str(it.order_number)
                cells[1].text = it.document_title
                cells[2].text = it.document_date.strftime("%d.%m.%Y") if it.document_date else "—"
                cells[3].text = f"{it.page_start}-{it.page_end}" if it.page_start != it.page_end else str(it.page_start)
                cells[4].text = it.reference_text or ""

            total_pages = max((it.page_end for it in vol_items), default=0)
            doc.add_paragraph(
                f"\nИтого в томе № {vol_num} документов: {len(vol_items)}, пронумеровано листов: {total_pages}."
            )

        SettingsService.apply_to_docx(doc, is_table_doc=True)
        case_dir = SettingsService.ensure_case_tree(case)
        safe_num = SettingsService.sanitize_folder_name(case.case_number)
        out_path = case_dir / f"Внутренняя_опись_УД_{safe_num}.docx"
        doc.save(str(out_path))
        return out_path

    @staticmethod
    def generate_chronometry_docx(session: Session, case: CriminalCase) -> Path:
        """Формирует сводную хронологическую ведомость (хронометраж) следственных действий и решений."""
        InventoryService.recalculate_all_volumes(session, case.id)
        session.commit()

        events = []
        events.append((
            case.initiation_datetime.strftime("%d.%m.%Y %H:%M"),
            f"Возбуждение уголовного дела № {case.case_number} ({case.initiation_grounds or 'ст. 146 УПК РФ'})",
            "Том 1, л.д. 1",
        ))

        for d in sorted([x for x in case.decisions if not x.is_deleted], key=lambda x: x.decision_date):
            events.append((
                d.decision_date.strftime("%d.%m.%Y"),
                f"{LabelsRu.decision_type(d.decision_type)} ({d.grounds_article or ''}) {d.notes or ''}".strip(),
                "—",
            ))

        for it in sorted([x for x in case.inventory_items if not x.is_deleted], key=lambda x: (x.volume_number, x.order_number)):
            dt_str = it.document_date.strftime("%d.%m.%Y") if it.document_date else "—"
            if it.chronometry_time:
                dt_str = f"{dt_str} {it.chronometry_time}".strip()
            pages_s = f"Том {it.volume_number}, л.д. {it.page_start}-{it.page_end}"
            events.append((dt_str, it.document_title, pages_s))

        doc = Document()
        p_hdr = doc.add_paragraph()
        p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_hdr.add_run(f"ХРОНОМЕТРАЖ\nрасследования уголовного дела № {case.case_number}").bold = True

        tbl = doc.add_table(rows=1, cols=3)
        tbl.style = "Table Grid"
        for idx, h in enumerate(["Дата / время", "Процессуальное действие / решение", "Листы дела"]):
            tbl.rows[0].cells[idx].paragraphs[0].add_run(h).bold = True

        for dt_s, act_s, pg_s in events:
            cells = tbl.add_row().cells
            cells[0].text = dt_s
            cells[1].text = act_s
            cells[2].text = pg_s

        SettingsService.apply_to_docx(doc, is_table_doc=True)
        case_dir = SettingsService.ensure_case_tree(case)
        safe_num = SettingsService.sanitize_folder_name(case.case_number)
        out_path = case_dir / f"Хронометраж_УД_{safe_num}.docx"
        doc.save(str(out_path))
        return out_path
