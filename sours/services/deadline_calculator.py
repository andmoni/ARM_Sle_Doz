#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import calendar
from datetime import date, timedelta
from typing import Optional, Tuple, List

SEVERITY_LIMITATION_YEARS = {
    "small": 2,
    "medium": 6,
    "grave": 10,
    "especially_grave": 15,
}

class DeadlineCalculator:
    """Калькулятор процессуальных сроков (ст. 109, 128, 144, 162, 223 УПК РФ) и сроков давности (ст. 78 УК РФ)."""

    @staticmethod
    def add_months(base_date: date, months: int) -> date:
        """Прибавляет целое число календарных месяцев согласно правилам ст. 128 УПК РФ."""
        total_m = (base_date.month - 1) + months
        year = base_date.year + total_m // 12
        month = total_m % 12 + 1
        last_day = calendar.monthrange(year, month)[1]
        return date(year, month, min(base_date.day, last_day))

    @classmethod
    def calculate_initial_deadline(
        cls,
        initiation_date: date,
        investigation_form: str,
        is_urgent_157: bool = False,
    ) -> date:
        """Вычисляет первоначальный процессуальный срок расследования с момента возбуждения дела."""
        if is_urgent_157:
            return initiation_date + timedelta(days=10)
        if investigation_form == "short_inquiry":
            return initiation_date + timedelta(days=15)
        if investigation_form == "inquiry":
            return initiation_date + timedelta(days=30)
        return cls.add_months(initiation_date, 2)

    @classmethod
    def calculate_statute_of_limitations(cls, crime_date: date, severity: str) -> date:
        """Вычисляет дату истечения срока давности уголовного преследования (ст. 78 УК РФ)."""
        years = SEVERITY_LIMITATION_YEARS.get(severity or "medium", 6)
        return cls.add_months(crime_date, years * 12)

    @staticmethod
    def get_custody_petition_deadline(measure_deadline: date) -> date:
        """Вычисляет крайний срок подачи ходатайства о продлении стражи в суд (-7 суток по ч. 8 ст. 109 УПК РФ)."""
        return measure_deadline - timedelta(days=7)

    @staticmethod
    def get_deadline_indicator(target_date: Optional[date], today: Optional[date] = None) -> Tuple[str, str]:
        """Возвращает текстовый индикатор остатка дней и цветовой код ('red', 'yellow', 'green', 'gray')."""
        if target_date is None:
            return "Без срока", "gray"
        ref = today or date.today()
        delta = (target_date - ref).days
        d_str = target_date.strftime("%d.%m.%Y")
        if delta < 0:
            return f"ПРОСРОЧЕНО ({d_str}, {abs(delta)} дн.)", "red"
        if delta == 0:
            return f"СЕГОДНЯ ({d_str})", "red"
        if delta <= 5:
            return f"{d_str} (ост. {delta} дн.)", "red"
        if delta <= 14:
            return f"{d_str} (ост. {delta} дн.)", "yellow"
        return f"{d_str} (ост. {delta} дн.)", "green"

    @classmethod
    def collect_login_warnings(
        cls,
        session,
        current_user,
        today: Optional[date] = None,
    ) -> List[dict]:
        """Формирует список предупреждений о предстоящих сроках при входе пользователя в систему."""
        from sours.models.criminal_case import CriminalCase
        from sours.models.case_group import CaseGroup

        ref_date = today or date.today()
        q = session.query(CriminalCase).filter(
            CriminalCase.is_deleted.is_(False),
            CriminalCase.status == "in_progress",
            CriminalCase.current_deadline.isnot(None),
        )

        if current_user.role in ("investigator", "inquirer"):
            emp_id = current_user.employee_id
            group_ids = [
                r[0] for r in session.query(CaseGroup.case_id).filter(
                    CaseGroup.employee_id == emp_id,
                    CaseGroup.is_deleted.is_(False),
                ).all()
            ]
            q = q.filter((CriminalCase.lead_investigator_id == emp_id) | (CriminalCase.id.in_(group_ids)))

        warnings: List[dict] = []
        for case in sorted(q.all(), key=lambda c: c.current_deadline or date.max):
            days_left = (case.current_deadline - ref_date).days
            active_parts = [p for p in case.participants if not p.is_deleted]
            suspects = [p for p in active_parts if p.role_type in ("suspect", "accused")]

            active_plans = [wp for wp in case.work_plans if not wp.is_deleted]
            total_plans = len(active_plans)
            done_plans = sum(1 for wp in active_plans if wp.is_completed)
            completion_pct = round((done_plans / total_plans) * 100) if total_plans > 0 else 0

            reasons: List[str] = []

            if not suspects:
                if days_left <= 10 and completion_pct < 90:
                    reasons.append(
                        f"До окончания срока расследования осталось {days_left} дн. (до {case.current_deadline.strftime('%d.%m.%Y')}): "
                        f"по делу без подозреваемого выполнено менее 90% запланированных мероприятий ({completion_pct}%, {done_plans} из {total_plans})."
                    )
                elif days_left <= 20 and completion_pct < 50:
                    reasons.append(
                        f"До окончания срока расследования осталось {days_left} дн. (до {case.current_deadline.strftime('%d.%m.%Y')}): "
                        f"по делу без подозреваемого выполнено менее 50% запланированных мероприятий ({completion_pct}%, {done_plans} из {total_plans})."
                    )
            else:
                if days_left <= 15:
                    for s in suspects:
                        m_name = (s.preventive_measure or "").lower()
                        if "страж" in m_name:
                            if not s.measure_deadline or s.measure_deadline <= case.current_deadline:
                                dl_m = s.measure_deadline.strftime("%d.%m.%Y") if s.measure_deadline else "не указан"
                                reasons.append(
                                    f"До окончания срока расследования осталось {days_left} дн.: "
                                    f"в отношении {s.full_name} не продлён срок содержания под стражей (срок стражи: {dl_m})."
                                )

                if days_left <= 10:
                    has_215_done = any(
                        wp.is_completed and "215" in (wp.action_title or "")
                        for wp in active_plans
                    )
                    if not has_215_done:
                        reasons.append(
                            f"До окончания срока расследования осталось {days_left} дн. (до {case.current_deadline.strftime('%d.%m.%Y')}): "
                            f"не выполнен пункт плана «Выполнить требования ст. 215 УПК РФ»."
                        )

            for ex in case.examinations:
                if ex.is_deleted or ex.status == "completed":
                    continue
                exp_d = ex.expected_date or (ex.appointment_date + timedelta(days=20) if ex.appointment_date else None)
                if exp_d and exp_d <= ref_date:
                    reasons.append(
                        f"Истёк плановый срок получения заключения / ответа ({exp_d.strftime('%d.%m.%Y')}): {ex.exam_type}."
                    )

            for r_text in reasons:
                warnings.append({
                    "case_id": case.id,
                    "case_number": case.case_number,
                    "deadline": case.current_deadline.strftime("%d.%m.%Y"),
                    "days_left": days_left,
                    "category": "Без подозреваемого" if not suspects else "Установлен подозреваемый (обвиняемый)",
                    "message": r_text,
                })

        return warnings
