#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import datetime
from pathlib import Path
from typing import List
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.participant import Participant

CHARACTER_REQUEST_PRESETS = [
    ("ic_conviction", "Требование в ИЦ УМВД (сведения о судимости и привлечении)"),
    ("uup_residence", "Запрос участковому уполномоченному полиции (характеристика с места жительства)"),
    ("narcology", "Запрос в наркологический диспансер (сведения о диспансерном наблюдении)"),
    ("psychoneurology", "Запрос в психоневрологический диспансер (сведения об учёте)"),
    ("workplace_study", "Запрос по месту работы / учёбы (производственная характеристика)"),
    ("military_commissariat", "Запрос в военный комиссариат (сведения о воинском учёте)"),
]

class CharacterRequestService:
    """Пакетное формирование запросов характеризующего материала в отношении участников дела (.docx)."""

    @classmethod
    def generate_requests_for_participant(
        cls,
        session: Session,
        case: CriminalCase,
        participant: Participant,
        preset_codes: List[str],
        current_user: User,
    ) -> List[Path]:
        """Формирует пакет запросов характеристик для выбранного лица в подпапке 'запросы и поручения'."""
        case_dir = SettingsService.ensure_case_tree(case)
        req_dir = case_dir / "запросы и поручения"
        req_dir.mkdir(parents=True, exist_ok=True)

        emp = current_user.employee
        dept_name = emp.department.name if (emp and emp.department) else "Следственный отдел / Орган дознания"
        dept_addr = emp.department.address if (emp and emp.department and emp.department.address) else "—"
        inv_line = f"{emp.position} {emp.rank or ''} {emp.full_name}".strip() if emp else "Следователь"

        preset_map = dict(CHARACTER_REQUEST_PRESETS)
        created_files: List[Path] = []
        bd_str = participant.birth_date.strftime("%d.%m.%Y") if participant.birth_date else "—"
        fio_short = SettingsService.sanitize_folder_name(participant.full_name)

        for code in preset_codes:
            title = preset_map.get(code)
            if not title:
                continue

            doc = Document()
            p_hdr = doc.add_paragraph()
            p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_hdr.add_run(f"{dept_name}\nАдрес: {dept_addr}\n\n").bold = True
            p_hdr.add_run(f"ЗАПРОС\n({title})").bold = True

            doc.add_paragraph(
                f"В связи с расследованием уголовного дела № {case.case_number}, возбуждённого "
                f"{case.initiation_datetime.strftime('%d.%m.%Y')} г., прошу Вас в кратчайший срок направить "
                f"в наш адрес имеющиеся сведения и характеризующий материал в отношении гражданина(ки):"
            )
            doc.add_paragraph(
                f"• ФИО: {participant.full_name}\n"
                f"• Дата и место рождения: {bd_str} г.р., {participant.birth_place or '—'}\n"
                f"• Адрес регистрации: {participant.registration_address or '—'}\n"
                f"• Адрес фактического проживания: {participant.actual_address or '—'}\n"
                f"• Документ, удостоверяющий личность: {participant.identity_document or '—'}"
            )
            doc.add_paragraph(f"\n{inv_line}")

            SettingsService.apply_to_docx(doc)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = req_dir / f"Запрос_{code}_{fio_short}_{ts}.docx"
            doc.save(str(out_path))
            created_files.append(out_path)

        if created_files:
            AuditLogger.log_action(
                session,
                action="GENERATE_CHARACTER_REQUESTS",
                employee_id=current_user.employee_id,
                entity_type="participant",
                entity_id=participant.id,
                details=f"Сформировано запросов характеристик ({len(created_files)} шт.) для {participant.full_name}",
                case_id=case.id,
            )
            session.commit()

        return created_files
