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
from typing import Dict, Any, List, Optional
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from sqlalchemy.orm import Session

from sours.core.settings_service import SettingsService
from sours.models.criminal_case import CriminalCase
from sours.models.employee import Employee
from sours.models.inspection_material import InspectionMaterial

MONTHLY_ROWS = [
    ("initiated", "Возбуждено уголовных дел"),
    ("in_progress", "Находится в производстве на конец месяца"),
    ("over_2m", "Из них расследуется свыше 2 месяцев"),
    ("sent_to_court", "Направлено в суд (прокурору)"),
    ("terminated", "Прекращено уголовных дел"),
    ("suspended_1", "Приостановлено по п. 1 ч. 1 ст. 208 УПК РФ"),
    ("suspended_2_4", "Приостановлено по пп. 2–4 ч. 1 ст. 208 УПК РФ"),
    ("returned_add", "Возвращено на дополнительное расследование"),
    ("damage_total", "Установлен материальный ущерб по оконченным делам (руб.)"),
    ("suspended_ops", "Приостановлено банковских операций по ст. 115.2 УПК РФ (руб.)"),
    ("seized_prop", "Наложен арест на имущество по ст. 115 УПК РФ (руб.)"),
    ("compensated", "Добровольно возмещено ущерба на следствии (руб.)"),
]

MONEY_ROW_CODES = {"damage_total", "suspended_ops", "seized_prop", "compensated"}

class StatsService:
    """Аналитический сервис Отчётной доски руководителя: помесячная сводка, ущерб и «Светофор» нагрузки."""

    @staticmethod
    def _filter_cases(
        session: Session,
        form_filter: str = "all",
        department_id: str = "all",
    ) -> List[CriminalCase]:
        """Отбирает активные (не удалённые) уголовные дела с учётом формы расследования и подразделения."""
        q = session.query(CriminalCase).filter(CriminalCase.is_deleted.is_(False))
        if form_filter and form_filter != "all":
            q = q.filter(CriminalCase.investigation_form == form_filter)
        cases = q.all()
        if department_id and department_id != "all":
            cases = [
                c for c in cases
                if c.lead_investigator and c.lead_investigator.department_id == department_id
            ]
        return cases

    @classmethod
    def get_monthly_report(
        cls,
        session: Session,
        year: int,
        form_filter: str = "all",
        department_id: str = "all",
    ) -> Dict[str, Any]:
        """Формирует помесячную матрицу количественных и финансовых показателей для Drill-Down."""
        cases = cls._filter_cases(session, form_filter, department_id)
        matrix: Dict[str, Dict[int, List[CriminalCase]]] = {
            code: {m: [] for m in range(1, 13)} for code, _ in MONTHLY_ROWS
        }

        for c in cases:
            init_d = c.initiation_datetime.date()
            if init_d.year == year:
                matrix["initiated"][init_d.month].append(c)

            if c.status == "in_progress" and init_d.year <= year:
                start_m = init_d.month if init_d.year == year else 1
                for m in range(start_m, 13):
                    matrix["in_progress"][m].append(c)
                    if (date(year, m, 28) - init_d).days > 60:
                        matrix["over_2m"][m].append(c)

            for d in c.decisions:
                if d.is_deleted or d.decision_date.year != year:
                    continue
                m = d.decision_date.month
                if d.decision_type in ("send_to_court", "send_to_prosecutor"):
                    matrix["sent_to_court"][m].append(c)
                elif d.decision_type == "terminate":
                    matrix["terminated"][m].append(c)
                elif d.decision_type == "suspend":
                    if d.suspension_clause == "1":
                        matrix["suspended_1"][m].append(c)
                    else:
                        matrix["suspended_2_4"][m].append(c)
                elif d.decision_type == "return_additional":
                    matrix["returned_add"][m].append(c)

            # Финансовые показатели ущерба и обеспечительных мер привязываем к месяцу окончания или ВУД
            fin_month = None
            for d in c.decisions:
                if not d.is_deleted and d.decision_date.year == year and d.decision_type in ("send_to_court", "send_to_prosecutor", "terminate"):
                    fin_month = d.decision_date.month
                    break
            if fin_month is None and init_d.year == year:
                fin_month = init_d.month

            if fin_month:
                if float(c.damage_amount or 0.0) > 0:
                    matrix["damage_total"][fin_month].append(c)
                if float(c.suspended_operations_amount or 0.0) > 0:
                    matrix["suspended_ops"][fin_month].append(c)
                if float(c.seized_property_amount or 0.0) > 0:
                    matrix["seized_prop"][fin_month].append(c)
                if float(c.compensated_damage_amount or 0.0) > 0:
                    matrix["compensated"][fin_month].append(c)

        return {"rows": MONTHLY_ROWS, "matrix": matrix, "money_codes": MONEY_ROW_CODES}

    @staticmethod
    def sum_money_for_cases(code: str, cases: List[CriminalCase]) -> float:
        """Суммирует денежный показатель указанного типа по списку уголовных дел."""
        attr_map = {
            "damage_total": "damage_amount",
            "suspended_ops": "suspended_operations_amount",
            "seized_prop": "seized_property_amount",
            "compensated": "compensated_damage_amount",
        }
        attr = attr_map.get(code)
        if not attr:
            return 0.0
        return round(sum(float(getattr(c, attr, 0.0) or 0.0) for c in cases), 2)

    @classmethod
    def get_employees_report(
        cls,
        session: Session,
        year: int,
        form_filter: str = "all",
        department_id: str = "all",
    ) -> Dict[str, Any]:
        """Формирует сводку показателей в разрезе следователей и дознавателей подразделения."""
        cases = cls._filter_cases(session, form_filter, department_id)
        emp_q = session.query(Employee).filter(Employee.is_deleted.is_(False))
        if department_id and department_id != "all":
            emp_q = emp_q.filter(Employee.department_id == department_id)
        employees = sorted(emp_q.all(), key=lambda e: e.full_name)

        matrix: Dict[str, Dict[str, List[CriminalCase]]] = {
            code: {e.id: [] for e in employees} for code, _ in MONTHLY_ROWS
        }
        emp_ids = {e.id for e in employees}

        for c in cases:
            eid = c.lead_investigator_id
            if not eid or eid not in emp_ids:
                continue
            init_d = c.initiation_datetime.date()
            if init_d.year == year:
                matrix["initiated"][eid].append(c)
            if c.status == "in_progress":
                matrix["in_progress"][eid].append(c)
                if (date.today() - init_d).days > 60:
                    matrix["over_2m"][eid].append(c)

            for d in c.decisions:
                if d.is_deleted or d.decision_date.year != year:
                    continue
                if d.decision_type in ("send_to_court", "send_to_prosecutor"):
                    matrix["sent_to_court"][eid].append(c)
                elif d.decision_type == "terminate":
                    matrix["terminated"][eid].append(c)
                elif d.decision_type == "suspend":
                    key = "suspended_1" if d.suspension_clause == "1" else "suspended_2_4"
                    matrix["suspended_1" if key == "suspended_1" else "suspended_2_4"][eid].append(c)
                elif d.decision_type == "return_additional":
                    matrix["returned_add"][eid].append(c)

            if float(c.damage_amount or 0.0) > 0:
                matrix["damage_total"][eid].append(c)
            if float(c.suspended_operations_amount or 0.0) > 0:
                matrix["suspended_ops"][eid].append(c)
            if float(c.seized_property_amount or 0.0) > 0:
                matrix["seized_prop"][eid].append(c)
            if float(c.compensated_damage_amount or 0.0) > 0:
                matrix["compensated"][eid].append(c)

        return {"rows": MONTHLY_ROWS, "employees": employees, "matrix": matrix, "money_codes": MONEY_ROW_CODES}

    @classmethod
    def get_workload_traffic_light(
        cls,
        session: Session,
        department_id: str = "all",
    ) -> List[Dict[str, Any]]:
        """Рассчитывает матрицу нагрузки («Светофор») по каждому следователю и дознавателю."""
        emp_q = session.query(Employee).filter(Employee.is_deleted.is_(False))
        if department_id and department_id != "all":
            emp_q = emp_q.filter(Employee.department_id == department_id)
        employees = sorted(emp_q.all(), key=lambda e: e.full_name)

        today = date.today()
        rows: List[Dict[str, Any]] = []

        for emp in employees:
            active_cases = session.query(CriminalCase).filter(
                CriminalCase.is_deleted.is_(False),
                CriminalCase.status == "in_progress",
                CriminalCase.lead_investigator_id == emp.id,
            ).all()

            over_2m = sum(1 for c in active_cases if (today - c.initiation_datetime.date()).days > 60)
            overdue_cases = sum(1 for c in active_cases if c.current_deadline and c.current_deadline < today)

            active_mats = session.query(InspectionMaterial).filter(
                InspectionMaterial.is_deleted.is_(False),
                InspectionMaterial.status.in_(("in_check", "extended_10", "extended_30")),
                InspectionMaterial.assignee_id == emp.id,
            ).all()
            kusp_over_3 = sum(1 for m in active_mats if (today - m.kusp_datetime.date()).days > 3)
            kusp_over_10 = sum(1 for m in active_mats if (today - m.kusp_datetime.date()).days > 10)

            all_plans = [wp for c in active_cases for wp in c.work_plans if not wp.is_deleted]
            done_plans = sum(1 for wp in all_plans if wp.is_completed)
            plan_pct = round((done_plans / len(all_plans)) * 100) if all_plans else 100

            pending_instr = sum(
                1 for c in active_cases for ins in c.instructions
                if not ins.is_deleted and not ins.is_completed
            )

            level = "green"
            if overdue_cases > 0 or kusp_over_10 > 0 or over_2m >= 4:
                level = "red"
            elif over_2m >= 2 or kusp_over_3 > 0 or plan_pct < 60 or pending_instr > 0:
                level = "yellow"

            rows.append({
                "employee_id": emp.id,
                "full_name": emp.full_name,
                "position": emp.position,
                "in_progress_count": len(active_cases),
                "over_2m_count": over_2m,
                "overdue_cases_count": overdue_cases,
                "kusp_total": len(active_mats),
                "kusp_over_3": kusp_over_3,
                "kusp_over_10": kusp_over_10,
                "plan_pct": plan_pct,
                "pending_instructions": pending_instr,
                "level": level,
            })
        return rows

    @staticmethod
    def export_report_docx(title: str, headers: List[str], rows_data: List[List[str]]) -> Path:
        """Выгружает сводную статистическую таблицу в форматированный документ Word (.docx)."""
        doc = Document()
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(f"{title}\n(сформировано: {datetime.now().strftime('%d.%m.%Y %H:%M')})").bold = True

        tbl = doc.add_table(rows=1, cols=len(headers))
        tbl.style = "Table Grid"
        for idx, h in enumerate(headers):
            tbl.rows[0].cells[idx].paragraphs[0].add_run(h).bold = True

        for r_vals in rows_data:
            cells = tbl.add_row().cells
            for idx, val in enumerate(r_vals):
                cells[idx].text = str(val)

        SettingsService.apply_to_docx(doc, is_table_doc=True)
        out_path = SettingsService.get_export_dir() / f"Статистический_отчёт_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        doc.save(str(out_path))
        return out_path
