#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from pathlib import Path
from sqlalchemy.orm import Session

from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.criminal_case import CriminalCase
from sours.services.docx_helper import DocxHelper
from sours.services.inventory_service import InventoryService

class ReportService:
    """Сервис формирования свода доказательств для обвинительного заключения и справок в суд."""

    @staticmethod
    def generate_court_references_docx(session: Session, case: CriminalCase) -> Path:
        """Формирует свод доказательств и справку по результатам расследования в формате .docx."""
        # Предварительно пересчитываем номера томов и границы листов внутренней описи
        InventoryService.recalculate_all_volumes(session, case.id)
        session.commit()

        doc = DocxHelper.create_centered_doc(f"СПРАВКА И СВОД ДОКАЗАТЕЛЬСТВ\nпо уголовному делу № {case.case_number}")

        # Раздел 1–3: общие сведения о возбуждении, форме расследования и возмещении ущерба
        doc.add_paragraph(f"1. Возбуждено: {case.initiation_datetime.strftime('%d.%m.%Y')} г. ({case.initiation_grounds or '—'}).")
        doc.add_paragraph(f"2. Форма расследования: {LabelsRu.investigation_form(case.investigation_form)}.")
        doc.add_paragraph(
            f"3. Имущественный ущерб: {float(case.damage_amount or 0.0):.2f} руб.; "
            f"наложен арест: {float(case.seized_property_amount or 0.0):.2f} руб.; "
            f"приостановлено операций: {float(case.suspended_operations_amount or 0.0):.2f} руб.; "
            f"возмещено вреда: {float(case.compensated_damage_amount or 0.0):.2f} руб."
        )

        # Раздел 4: перечень доказательств с точными ссылками на тома и листы уголовного дела
        doc.add_paragraph().add_run("\n4. Перечень доказательств (из внутренней описи дела):").bold = True
        inv_items = sorted(
            [it for it in case.inventory_items if not it.is_deleted],
            key=lambda x: (x.volume_number, x.order_number),
        )
        for it in inv_items:
            line = f"• {it.document_title} (Том {it.volume_number}, л.д. {it.page_start}-{it.page_end})"
            if it.evidence_text:
                line += f" — {it.evidence_text}"
            doc.add_paragraph(line)

        # Раздел 5: сведения об обвиняемых / подозреваемых и сроках мер пресечения
        doc.add_paragraph().add_run("\n5. Сведения об обвиняемых и мерах пресечения:").bold = True
        for p in case.participants:
            if not p.is_deleted and p.role_type in ("accused", "suspect"):
                bd = p.birth_date.strftime("%d.%m.%Y") if p.birth_date else "—"
                dl = p.measure_deadline.strftime("%d.%m.%Y") if p.measure_deadline else "без срока"
                doc.add_paragraph(
                    f"• {p.full_name} ({bd} г.р.), {LabelsRu.participant_role(p.role_type)} — "
                    f"мера пресечения: {p.preventive_measure or 'не избиралась'} (до {dl})."
                )

        out_path = (
            SettingsService.ensure_case_tree(case)
            / f"Свод_доказательств_и_справка_УД_{SettingsService.sanitize_folder_name(case.case_number)}.docx"
        )
        return DocxHelper.finalize_and_save(doc, out_path)
