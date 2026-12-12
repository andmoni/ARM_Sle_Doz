#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import shutil
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Optional, Dict, Any, List
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.employee import Employee
from sours.models.inspection_material import InspectionMaterial
from sours.models.material_decision import MaterialDecision
from sours.models.criminal_case import CriminalCase
from sours.models.crime_episode import CrimeEpisode
from sours.services.deadline_calculator import DeadlineCalculator
from sours.services.uk_jurisdiction_service import UkJurisdictionService

class MaterialService:
    """Сервис учёта материалов проверки КУСП (ст. 144–148 УПК РФ) и преобразования в УД."""

    @staticmethod
    def get_filtered_materials(
        session: Session,
        current_user: User,
        show_all_department: bool = False,
        status_filter: str = "in_check_all",
        assignee_id: Optional[str] = None,
        search_text: str = "",
    ) -> List[InspectionMaterial]:
        """Возвращает отфильтрованный список материалов проверки КУСП."""
        q = session.query(InspectionMaterial).filter(InspectionMaterial.is_deleted.is_(False))

        if current_user.role in ("investigator", "inquirer") and not show_all_department:
            q = q.filter(InspectionMaterial.assignee_id == current_user.employee_id)
        elif assignee_id and assignee_id != "all":
            q = q.filter(InspectionMaterial.assignee_id == assignee_id)

        if status_filter == "in_check_all":
            q = q.filter(InspectionMaterial.status.in_(("in_check", "extended_10", "extended_30")))
        elif status_filter != "all":
            q = q.filter(InspectionMaterial.status == status_filter)

        items = q.order_by(InspectionMaterial.check_deadline.asc(), InspectionMaterial.kusp_datetime.desc()).all()
        s_low = (search_text or "").strip().lower()
        if not s_low:
            return items

        return [
            m for m in items
            if s_low in (m.kusp_number or "").lower()
            or s_low in (m.applicant or "").lower()
            or s_low in (m.summary or "").lower()
            or s_low in (m.uk_qualification or "").lower()
        ]

    @classmethod
    def save_material(
        cls,
        session: Session,
        material: Optional[InspectionMaterial],
        data: Dict[str, Any],
        employee_id: Optional[str],
    ) -> InspectionMaterial:
        """Создаёт или обновляет карточку материала проверки КУСП."""
        uk_code = data.get("uk_code")
        if uk_code:
            rule = UkJurisdictionService.get_rule_by_code(uk_code)
            sev = rule.get("severity", "medium")
            data["crime_severity"] = sev
            base_dt = data.get("crime_datetime") or data.get("kusp_datetime") or datetime.now()
            base_d = base_dt.date() if isinstance(base_dt, datetime) else base_dt
            data["statute_of_limitations_date"] = DeadlineCalculator.calculate_statute_of_limitations(base_d, sev)

        if material is None:
            k_dt = data.get("kusp_datetime") or datetime.now()
            k_d = k_dt.date() if isinstance(k_dt, datetime) else k_dt
            data.setdefault("check_deadline", k_d + timedelta(days=3))
            material = InspectionMaterial(**data)
            session.add(material)
            session.flush()
            AuditLogger.log_create(session, material, employee_id)
        else:
            for k, v in data.items():
                setattr(material, k, v)
            AuditLogger.log_update(session, material, employee_id)

        try:
            session.commit()
        except Exception:
            session.rollback()
            raise
        return material

    @staticmethod
    def get_current_cycle_extensions(material: InspectionMaterial) -> set[str]:
        """Возвращает множество типов продлений ('extend_10', 'extend_30') в текущем цикле проверки."""
        active_decs = sorted(
            [d for d in material.decisions if not d.is_deleted],
            key=lambda x: (x.decision_date, x.created_at),
        )
        used: set[str] = set()
        for d in active_decs:
            if d.decision_type == "cancel_refusal":
                used.clear()
            elif d.decision_type in ("extend_10", "extend_30"):
                used.add(d.decision_type)
        return used

    @classmethod
    def add_decision(
        cls,
        session: Session,
        material: InspectionMaterial,
        dec_data: Dict[str, Any],
        employee_id: Optional[str],
    ) -> MaterialDecision:
        """Регистрирует процессуальное решение по материалу КУСП с контролем однократности продлений."""
        dtype = dec_data.get("decision_type")
        used_extensions = cls.get_current_cycle_extensions(material)

        if dtype == "extend_10" and "extend_10" in used_extensions:
            raise ValueError("Срок проверки по материалу КУСП уже продлевался до 10 суток (ч. 3 ст. 144 УПК РФ).")
        if dtype == "extend_30" and "extend_30" in used_extensions:
            raise ValueError("Срок проверки по материалу КУСП уже продлевался до 30 суток (ч. 3 ст. 144 УПК РФ).")

        dec = MaterialDecision(material_id=material.id, **dec_data)
        session.add(dec)
        session.flush()

        d_date = dec.decision_date
        kusp_d = material.kusp_datetime.date() if isinstance(material.kusp_datetime, datetime) else d_date

        if dtype == "extend_10":
            material.status = "extended_10"
            material.check_deadline = dec.new_deadline_date or (kusp_d + timedelta(days=10))
        elif dtype == "extend_30":
            material.status = "extended_30"
            material.check_deadline = dec.new_deadline_date or (kusp_d + timedelta(days=30))
        elif dtype == "cancel_refusal":
            material.status = "in_check"
            material.check_deadline = dec.new_deadline_date or (d_date + timedelta(days=10))
        elif dtype == "refuse":
            material.status = "refused"
            material.check_deadline = None
        elif dtype == "transfer":
            material.status = "transferred"
            material.check_deadline = None
        elif dtype == "initiate_case":
            material.status = "case_initiated"
            material.check_deadline = None

        AuditLogger.log_create(session, dec, employee_id)
        AuditLogger.log_update(session, material, employee_id)
        try:
            session.commit()
        except Exception:
            session.rollback()
            raise
        return dec

    @staticmethod
    def generate_cancel_refusal_docx(
        material: InspectionMaterial,
        decision: MaterialDecision,
        chief_user: User,
        days_count: int,
    ) -> Path:
        """Формирует Постановление об отмене постановления об отказе в ВУД и установлении срока доп. проверки."""
        kusp_dir = SettingsService.get_export_dir() / f"КУСП_{SettingsService.sanitize_folder_name(material.kusp_number)}"
        kusp_dir.mkdir(parents=True, exist_ok=True)

        emp = chief_user.employee
        dept_name = emp.department.name if (emp and emp.department) else "Следственный отдел / Орган дознания"
        chief_pos = emp.position if emp else "Руководитель"
        chief_rank = emp.rank or "" if emp else ""
        chief_fio = emp.full_name if emp else chief_user.login
        exec_fio = material.assignee.full_name if material.assignee else "сотруднику подразделения"

        doc = Document()
        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_title.add_run(
            "ПОСТАНОВЛЕНИЕ\nоб отмене постановления об отказе в возбуждении уголовного дела\n"
            "и установлении срока дополнительной проверки"
        ).bold = True

        doc.add_paragraph(f"{material.crime_place or 'г. Владивосток'}\t\t{decision.decision_date.strftime('%d.%m.%Y')} г.")
        doc.add_paragraph(
            f"{chief_pos} {dept_name} {chief_rank} {chief_fio}, рассмотрев материалы проверки "
            f"сообщения о преступлении КУСП № {material.kusp_number} от "
            f"{material.kusp_datetime.strftime('%d.%m.%Y')} г. по заявлению "
            f"{material.applicant or 'заявителя'} ({material.uk_qualification or 'ст. УК РФ'}),"
        )

        p_ust = doc.add_paragraph()
        p_ust.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_ust.add_run("УСТАНОВИЛ:").bold = True
        doc.add_paragraph(
            f"По результатам проверки сообщения о преступлении КУСП № {material.kusp_number} ранее было вынесено "
            f"постановление об отказе в возбуждении уголовного дела. Изучением материала установлено, что "
            f"данное решение является преждевременным и необоснованным. {decision.notes or ''}".strip()
        )
        doc.add_paragraph("На основании изложенного и руководствуясь ч. 6 ст. 148 УПК РФ,")

        p_post = doc.add_paragraph()
        p_post.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_post.add_run("ПОСТАНОВИЛ:").bold = True
        dl_str = decision.new_deadline_date.strftime("%d.%m.%Y") if decision.new_deadline_date else "—"
        doc.add_paragraph(
            f"1. Постановление об отказе в возбуждении уголовного дела по материалу проверки "
            f"КУСП № {material.kusp_number} — отменить.\n"
            f"2. Направить материал для проведения дополнительной проверки ({exec_fio}), установив срок "
            f"дополнительной проверки {days_count} суток со дня поступления материала (до {dl_str} г. включительно)."
        )
        doc.add_paragraph(f"\n{chief_pos}\n{chief_rank}\t\t\t\t{chief_fio}")

        SettingsService.apply_to_docx(doc)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = kusp_dir / f"Постановление_об_отмене_отказа_КУСП_{SettingsService.sanitize_folder_name(material.kusp_number)}_{ts}.docx"
        doc.save(str(out_path))
        return out_path

    @staticmethod
    def transfer_material_to_employee(
        session: Session,
        material: InspectionMaterial,
        new_assignee_id: str,
        current_user: User,
    ) -> None:
        """Передаёт материал проверки КУСП другому сотруднику подразделения."""
        target = session.query(Employee).filter(Employee.id == new_assignee_id).first()
        if not target:
            raise ValueError("Целевой сотрудник не найден.")
        material.assignee_id = target.id
        dec = MaterialDecision(
            material_id=material.id,
            decision_type="reassigned",
            decision_date=date.today(),
            authorized_by_id=current_user.employee_id,
            notes=f"Передано исполнителю: {target.full_name}",
        )
        session.add(dec)
        AuditLogger.log_update(session, material, current_user.employee_id)
        session.commit()

    @classmethod
    def convert_material_to_case(
        cls,
        session: Session,
        material: InspectionMaterial,
        case_number: str,
        initiation_datetime: datetime,
        initiation_place: str,
        investigation_form: str,
        is_urgent_157: bool,
        current_user: User,
    ) -> CriminalCase:
        """Преобразует материал проверки КУСП в уголовное дело с переносом данных, файлов и типового плана."""
        if material.initiated_case_id:
            existing = session.query(CriminalCase).filter(CriminalCase.id == material.initiated_case_id).first()
            if existing:
                return existing

        emp = current_user.employee
        snap = f"{emp.position} {emp.rank or ''} {emp.full_name}".strip() if emp else "Следователь"
        init_d = initiation_datetime.date()
        deadline = DeadlineCalculator.calculate_initial_deadline(init_d, investigation_form, is_urgent_157)

        new_case = CriminalCase(
            case_number=case_number.strip(),
            initiation_datetime=initiation_datetime,
            initiation_place=initiation_place.strip(),
            initiator_employee_id=current_user.employee_id,
            initiator_snapshot=snap,
            initiation_grounds=material.check_grounds or f"КУСП № {material.kusp_number}",
            short_summary=(material.summary or f"По материалу КУСП № {material.kusp_number}")[:480],
            full_plot=material.summary,
            lead_investigator_id=material.assignee_id or current_user.employee_id,
            investigation_form=investigation_form,
            is_urgent_157=is_urgent_157,
            status="in_progress",
            current_deadline=deadline,
        )
        session.add(new_case)
        session.flush()

        ep = CrimeEpisode(
            case_id=new_case.id,
            kusp_number=material.kusp_number,
            kusp_date=material.kusp_datetime.date(),
            applicant=material.applicant,
            crime_place=material.crime_place,
            crime_start_datetime=material.crime_datetime,
            uk_code=material.uk_code or 1580010,
            uk_points=material.uk_points,
            crime_severity=material.crime_severity or "medium",
            statute_of_limitations_date=material.statute_of_limitations_date,
        )
        session.add(ep)

        role_map = {"applicant": "victim", "eyewitness": "witness"}
        for p in material.participants:
            if not p.is_deleted:
                p.case_id = new_case.id
                if p.role_type in role_map:
                    p.role_type = role_map[p.role_type]

        for obj_list in (material.inspections, material.evidence, material.examinations):
            for item in obj_list:
                if not item.is_deleted:
                    item.case_id = new_case.id

        material.status = "case_initiated"
        material.check_deadline = None
        material.initiated_case_id = new_case.id

        dec = MaterialDecision(
            material_id=material.id,
            decision_type="initiate_case",
            decision_date=init_d,
            grounds_article="ст. 146 УПК РФ",
            authorized_by_id=current_user.employee_id,
            notes=f"Возбуждено уголовное дело № {new_case.case_number}",
        )
        session.add(dec)

        from sours.services.case_service import CaseService
        CaseService.generate_default_work_plan(session, new_case, current_user.employee_id, auto_commit=False)

        AuditLogger.log_create(session, new_case, current_user.employee_id, new_case.id)
        AuditLogger.log_update(session, material, current_user.employee_id, new_case.id)
        session.commit()

        case_dir = SettingsService.ensure_case_tree(new_case)
        kusp_dir = SettingsService.get_export_dir() / f"КУСП_{SettingsService.sanitize_folder_name(material.kusp_number)}"
        if kusp_dir.exists():
            shutil.copytree(str(kusp_dir), str(case_dir), dirs_exist_ok=True)
        return new_case
