#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import datetime, date
from pathlib import Path
from typing import Dict, Any, Optional
from docxtpl import DocxTemplate

from sours.core.app_config import AppConfig
from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.participant import Participant
from sours.services.docx_helper import DocxHelper

try:
    import pymorphy3
    _MORPH = pymorphy3.MorphAnalyzer()
except Exception:
    _MORPH = None

class DocumentGenerator:
    """Генератор процессуальных документов .docx, повесток УД, извещений КУСП и контроль несовершеннолетних."""

    @staticmethod
    def inflect_fio(full_name: str, case_gram: str = "gent") -> str:
        """Склоняет ФИО по падежам ('gent', 'datv', 'accs', 'ablt', 'loct') через pymorphy3."""
        if not full_name or not _MORPH:
            return full_name or ""
        parts = []
        for word in full_name.split():
            inf = _MORPH.parse(word)[0].inflect({case_gram})
            if inf:
                parts.append(inf.word.capitalize() if word[0].isupper() else inf.word)
            else:
                parts.append(word)
        return " ".join(parts)

    @staticmethod
    def format_short_fio(full_name: str) -> str:
        """Преобразует 'Иванов Иван Иванович' в 'Иванов_ИИ' для подстановки в имена файлов."""
        parts = [p.strip() for p in (full_name or "").split() if p.strip()]
        if not parts:
            return "Участник"
        surname = SettingsService.sanitize_folder_name(parts[0])
        initials = "".join(p[0].upper() for p in parts[1:3])
        return f"{surname}_{initials}" if initials else surname

    @staticmethod
    def check_minor_requirements(participant: Optional[Participant], template_name: str) -> Optional[str]:
        """Проверяет возраст участника и возвращает предупреждение по ст. 191, 425 УПК РФ."""
        if not participant or not participant.birth_date:
            return None
        today = date.today()
        bd = participant.birth_date
        age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
        if age >= 18:
            return None

        t_low = (template_name or "").lower()
        if any(k in t_low for k in ("допрос", "очн", "опознан", "проверк")):
            if participant.role_type in ("suspect", "accused"):
                return (
                    f"Внимание: {participant.full_name} является несовершеннолетним ({age} лет).\n"
                    "В соответствии со ст. 425, 426 УПК РФ обязательно участие защитника, законного представителя, "
                    "а также педагога или психолога (при возрасте до 16 лет либо отставании в психическом развитии)."
                )
            return (
                f"Внимание: {participant.full_name} является несовершеннолетним ({age} лет).\n"
                "В соответствии со ст. 191 УПК РФ обязательно участие педагога или психолога и законного представителя."
            )
        return None

    @classmethod
    def build_context(
        cls,
        case: CriminalCase,
        current_user: User,
        participant: Optional[Participant] = None,
        extra_vars: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Собирает полный словарь переменных для подстановки в шаблон DocxTemplate."""
        emp = current_user.employee
        dept = emp.department if emp else None
        proc_dept = emp.prosecutor_department if emp else None
        court_dept = emp.court_department if emp else None

        eps = [e for e in case.episodes if not e.is_deleted]
        first_ep = eps[0] if eps else None
        quals = ", ".join(dict.fromkeys(e.uk_qualification for e in eps if e.uk_qualification)) or "—"

        ctx: Dict[str, Any] = {
            "case": case,
            "case_number": case.case_number,
            "initiation_date": case.initiation_datetime.strftime("%d.%m.%Y"),
            "initiation_time": case.initiation_datetime.strftime("%H:%M"),
            "initiation_place": case.initiation_place,
            "initiation_grounds": case.initiation_grounds or "—",
            "short_summary": case.short_summary,
            "full_plot": case.full_plot or case.short_summary,
            "investigation_form": LabelsRu.investigation_form(case.investigation_form),
            "current_deadline": case.current_deadline.strftime("%d.%m.%Y") if case.current_deadline else "—",
            "kusp_number": first_ep.kusp_number if first_ep else "—",
            "uk_qualification": quals,
            "current_date": datetime.now().strftime("%d.%m.%Y"),
            "investigator_fio": emp.full_name if emp else current_user.login,
            "investigator_position": emp.position if emp else "Следователь",
            "investigator_rank": emp.rank or "" if emp else "",
            "department_name": dept.name if dept else "Следственный отдел",
            "department_address": dept.address or "—" if dept else "—",
            "prosecutor_office": proc_dept.name if proc_dept else "Прокуратура района",
            "prosecutor_fio": (emp.prosecutor_fio if emp and emp.prosecutor_fio else "Прокурору района"),
            "court_name": court_dept.name if court_dept else "Районный суд",
            "court_head_fio": (emp.court_head_fio if emp and emp.court_head_fio else "Председателю суда"),
        }

        if participant is not None:
            ctx.update({
                "participant": participant,
                "participant_role": LabelsRu.participant_role(participant.role_type),
                "participant_full_name": participant.full_name,
                "participant_fio_gent": cls.inflect_fio(participant.full_name, "gent"),
                "participant_fio_datv": cls.inflect_fio(participant.full_name, "datv"),
                "participant_fio_accs": cls.inflect_fio(participant.full_name, "accs"),
                "participant_birth_date": participant.birth_date.strftime("%d.%m.%Y") if participant.birth_date else "—",
                "participant_birth_place": participant.birth_place or "—",
                "participant_address": participant.priority_address,
                "participant_passport": participant.identity_document or "—",
                "participant_phone": participant.mobile_phones or "—",
            })

        if extra_vars:
            ctx.update(extra_vars)
        return ctx

    @classmethod
    def render_template_to_case(
        cls,
        template_path: Path,
        case: CriminalCase,
        current_user: User,
        participant: Optional[Participant] = None,
        extra_vars: Optional[Dict[str, Any]] = None,
    ) -> Path:
        """Заполняет шаблон DocxTemplate и сохраняет готовый документ в соответствующий каталог дела."""
        tpl_path = Path(template_path)
        if not tpl_path.exists():
            raise FileNotFoundError(f"Файл шаблона не найден: {tpl_path}")

        ctx = cls.build_context(case, current_user, participant=participant, extra_vars=extra_vars)
        tpl = DocxTemplate(str(tpl_path))
        tpl.render(ctx)

        case_dir = SettingsService.ensure_case_tree(case)
        try:
            out_dir = case_dir / tpl_path.parent.relative_to(AppConfig.TEMPLATES_DIR)
        except ValueError:
            out_dir = case_dir
        out_dir.mkdir(parents=True, exist_ok=True)

        stem = tpl_path.stem
        if participant is not None:
            short_fio = cls.format_short_fio(participant.full_name)
            stem = stem.replace("___", short_fio) if "___" in stem else f"{stem}_{short_fio}"
        elif "обвинительн" in stem.lower():
            accused_names = [
                cls.format_short_fio(p.full_name)
                for p in case.participants
                if not p.is_deleted and p.role_type in ("accused", "suspect")
            ]
            if accused_names:
                stem = f"{stem}_{'_'.join(accused_names[:3])}"

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = out_dir / f"{SettingsService.sanitize_folder_name(stem)}_{ts}.docx"
        tpl.save(str(out_path))
        return out_path

    @staticmethod
    def _officer_header_data(current_user: User) -> tuple[str, str, str]:
        """Возвращает кортеж (наименование органа, адрес органа, строка должности/звания/ФИО)."""
        emp = current_user.employee
        dept = emp.department if emp else None
        dept_name = dept.name if dept else "Следственный отдел / Орган дознания"
        dept_addr = dept.address if (dept and dept.address) else "—"
        inv_line = f"{emp.position} {emp.rank or ''} {emp.full_name}".strip() if emp else "Следователь"
        return dept_name, dept_addr, inv_line

    @classmethod
    def generate_summons_docx(
        cls,
        case: CriminalCase,
        participant: Participant,
        scheduled_dt: datetime,
        current_user: User,
        room_number: str = "",
    ) -> Path:
        """Формирует повестку о вызове на допрос (ст. 188 УПК РФ) из карточки планировщика."""
        dept_name, dept_addr, inv_line = cls._officer_header_data(current_user)
        role_label = LabelsRu.participant_role(participant.role_type).lower()
        doc = DocxHelper.create_centered_doc(
            f"ПОВЕСТКА\nо вызове на допрос в качестве {role_label}а\n(в порядке ст. 188 УПК РФ)"
        )
        doc.add_paragraph(
            f"Кому: {participant.full_name}\nАдрес: {participant.priority_address}\nТелефон: {participant.mobile_phones or '—'}"
        )
        cab_str = f", кабинет № {room_number.strip()}" if room_number and room_number.strip() else ""
        doc.add_paragraph(
            f"В соответствии со ст. 188 УПК РФ Вам надлежит явиться "
            f"{scheduled_dt.strftime('%d.%m.%Y')} г. к {scheduled_dt.strftime('%H:%M')} ч. "
            f"в {dept_name} по адресу: {dept_addr}{cab_str}, к {inv_line} "
            f"для допроса в качестве {role_label}а по уголовному делу № {case.case_number}."
        )
        doc.add_paragraph(
            "При себе необходимо иметь паспорт или иной документ, удостоверяющий личность. "
            "В случае неявки без уважительных причин Вы можете быть подвергнуты приводу (ст. 113 УПК РФ)."
        )
        doc.add_paragraph(f"\n{inv_line}")

        out_dir = SettingsService.ensure_case_tree(case) / "запросы и поручения"
        out_path = out_dir / f"Повестка_{cls.format_short_fio(participant.full_name)}_{scheduled_dt.strftime('%Y%m%d_%H%M')}.docx"
        return DocxHelper.finalize_and_save(doc, out_path)

    @classmethod
    def generate_kusp_notice_docx(
        cls,
        material: Any,
        participant: Participant,
        scheduled_dt: datetime,
        current_user: User,
        room_number: str = "",
    ) -> Path:
        """Формирует извещение о явке для получения объяснения по материалу КУСП (ст. 144 УПК РФ)."""
        dept_name, dept_addr, inv_line = cls._officer_header_data(current_user)
        doc = DocxHelper.create_centered_doc("ИЗВЕЩЕНИЕ\nо явке для дачи объяснения\n(в порядке ст. 144 УПК РФ)")
        doc.add_paragraph(
            f"Кому: {participant.full_name}\nАдрес: {participant.priority_address}\nТелефон: {participant.mobile_phones or '—'}"
        )
        cab_str = f", кабинет № {room_number.strip()}" if room_number and room_number.strip() else ""
        kusp_d = material.kusp_datetime.strftime("%d.%m.%Y") if getattr(material, "kusp_datetime", None) else "—"
        doc.add_paragraph(
            f"В связи с проведением проверки по сообщению о преступлении КУСП № {material.kusp_number} от {kusp_d} г. "
            f"Вам необходимо явиться {scheduled_dt.strftime('%d.%m.%Y')} г. к {scheduled_dt.strftime('%H:%M')} ч. "
            f"в {dept_name} по адресу: {dept_addr}{cab_str}, к {inv_line} "
            f"для получения объяснения по обстоятельствам проводимой проверки."
        )
        doc.add_paragraph("При себе необходимо иметь паспорт или иной документ, удостоверяющий личность.")
        doc.add_paragraph(f"\n{inv_line}")

        kusp_dir = SettingsService.get_export_dir() / f"КУСП_{SettingsService.sanitize_folder_name(material.kusp_number)}"
        out_path = kusp_dir / f"Извещение_{cls.format_short_fio(participant.full_name)}_{scheduled_dt.strftime('%Y%m%d_%H%M')}.docx"
        return DocxHelper.finalize_and_save(doc, out_path)
