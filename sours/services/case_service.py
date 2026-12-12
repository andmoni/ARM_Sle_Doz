#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import date, datetime, timedelta
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.crime_episode import CrimeEpisode
from sours.models.case_decision import CaseDecision
from sours.models.case_group import CaseGroup
from sours.models.work_plan import WorkPlan
from sours.models.supervisor_instruction import SupervisorInstruction
from sours.models.inspection_material import InspectionMaterial
from sours.services.deadline_calculator import DeadlineCalculator
from sours.services.uk_jurisdiction_service import UkJurisdictionService

class CaseService:
    """Сервис управления уголовными делами, процессуальными сроками, планом расследования и сквозным поиском."""

    @staticmethod
    def get_filtered_cases(
        session: Session,
        current_user: User,
        show_all_department: bool = False,
        status_filter: str = "in_progress",
        search_text: str = "",
    ) -> List[CriminalCase]:
        """Возвращает отфильтрованный список уголовных дел с приоритетной сортировкой просроченных дел."""
        q = session.query(CriminalCase).filter(CriminalCase.is_deleted.is_(False))

        if current_user.role in ("investigator", "inquirer") and not show_all_department:
            emp_id = current_user.employee_id
            group_ids = [
                r[0] for r in session.query(CaseGroup.case_id).filter(
                    CaseGroup.employee_id == emp_id,
                    CaseGroup.is_deleted.is_(False),
                ).all()
            ]
            q = q.filter((CriminalCase.lead_investigator_id == emp_id) | (CriminalCase.id.in_(group_ids)))

        today = date.today()
        if status_filter == "statute_2m":
            limit_2m = today + timedelta(days=60)
            q = q.filter(CriminalCase.status == "suspended")
            cases_raw = [
                c for c in q.all()
                if any(
                    not ep.is_deleted and ep.statute_of_limitations_date and ep.statute_of_limitations_date <= limit_2m
                    for ep in c.episodes
                )
            ]
        elif status_filter.startswith("suspended_"):
            clause = status_filter.split("_", 1)[1]
            q = q.filter(CriminalCase.status == "suspended")
            cases_raw = [
                c for c in q.all()
                if any(
                    not d.is_deleted and d.decision_type == "suspend" and d.suspension_clause == clause
                    for d in c.decisions
                )
            ]
        elif status_filter != "all":
            q = q.filter(CriminalCase.status == status_filter)
            cases_raw = q.all()
        else:
            cases_raw = q.all()

        s_low = (search_text or "").strip().lower()
        if s_low:
            cases_raw = [
                c for c in cases_raw
                if s_low in (c.case_number or "").lower()
                or s_low in (c.short_summary or "").lower()
                or any(s_low in (ep.uk_qualification or "").lower() for ep in c.episodes if not ep.is_deleted)
                or any(s_low in (p.full_name or "").lower() for p in c.participants if not p.is_deleted)
            ]

        def sort_key(c: CriminalCase):
            is_overdue = 0 if (c.status == "in_progress" and c.current_deadline and c.current_deadline < today) else 1
            dl = c.current_deadline or date.max
            return (is_overdue, dl, c.case_number or "")

        return sorted(cases_raw, key=sort_key)

    @classmethod
    def create_new_case(
        cls,
        session: Session,
        case_data: Dict[str, Any],
        episode_data: Dict[str, Any],
        current_user: User,
    ) -> CriminalCase:
        """Возбуждает новое уголовное дело, создаёт первый эпизод, типовой план расследования и папки."""
        init_dt = case_data["initiation_datetime"]
        init_d = init_dt.date() if isinstance(init_dt, datetime) else init_dt
        form = case_data.get("investigation_form", "preliminary_investigation")
        urgent = bool(case_data.get("is_urgent_157", False))
        deadline = DeadlineCalculator.calculate_initial_deadline(init_d, form, urgent)

        emp = current_user.employee
        snap = f"{emp.position} {emp.rank or ''} {emp.full_name}".strip() if emp else "Следователь"

        new_case = CriminalCase(
            case_number=case_data["case_number"].strip(),
            initiation_datetime=init_dt,
            initiation_place=case_data["initiation_place"].strip(),
            initiator_employee_id=current_user.employee_id,
            initiator_snapshot=snap,
            initiation_grounds=case_data.get("initiation_grounds"),
            short_summary=case_data["short_summary"].strip(),
            full_plot=case_data.get("full_plot"),
            lead_investigator_id=case_data.get("lead_investigator_id") or current_user.employee_id,
            investigation_form=form,
            is_urgent_157=urgent,
            status="in_progress",
            current_deadline=deadline,
        )
        session.add(new_case)
        session.flush()

        uk_code = episode_data.get("uk_code", 1580010)
        rule = UkJurisdictionService.get_rule_by_code(uk_code)
        sev = rule.get("severity", "medium")
        crime_dt = episode_data.get("crime_start_datetime") or init_dt
        crime_d = crime_dt.date() if isinstance(crime_dt, datetime) else crime_dt

        ep = CrimeEpisode(
            case_id=new_case.id,
            kusp_number=episode_data.get("kusp_number", "б/н"),
            kusp_date=episode_data.get("kusp_date", init_d),
            applicant=episode_data.get("applicant"),
            crime_place=episode_data.get("crime_place"),
            crime_start_datetime=crime_dt,
            uk_code=uk_code,
            uk_points=episode_data.get("uk_points"),
            crime_severity=sev,
            statute_of_limitations_date=DeadlineCalculator.calculate_statute_of_limitations(crime_d, sev),
        )
        session.add(ep)
        session.flush()

        cls.generate_default_work_plan(session, new_case, current_user.employee_id, auto_commit=False)
        AuditLogger.log_create(session, new_case, current_user.employee_id, new_case.id)
        session.commit()
        SettingsService.ensure_case_tree(new_case)
        return new_case

    @staticmethod
    def save_case(
        session: Session,
        case: CriminalCase,
        data: Dict[str, Any],
        employee_id: Optional[str],
    ) -> CriminalCase:
        """Обновляет реквизиты уголовного дела, включая показатели материального ущерба и возмещения."""
        for k, v in data.items():
            setattr(case, k, v)
        AuditLogger.log_update(session, case, employee_id, case.id)
        session.commit()
        return case

    @staticmethod
    def add_episode(
        session: Session,
        case: CriminalCase,
        ep_data: Dict[str, Any],
        employee_id: Optional[str],
    ) -> CrimeEpisode:
        """Добавляет новый эпизод преступления в уголовное дело с расчётом тяжести и срока давности."""
        uk_code = ep_data.get("uk_code", 1580010)
        rule = UkJurisdictionService.get_rule_by_code(uk_code)
        sev = rule.get("severity", "medium")
        c_dt = ep_data.get("crime_start_datetime") or case.initiation_datetime
        c_d = c_dt.date() if isinstance(c_dt, datetime) else c_dt

        ep = CrimeEpisode(
            case_id=case.id,
            kusp_number=ep_data.get("kusp_number", "б/н"),
            kusp_date=ep_data.get("kusp_date"),
            applicant=ep_data.get("applicant"),
            crime_place=ep_data.get("crime_place"),
            crime_start_datetime=c_dt,
            uk_code=uk_code,
            uk_points=ep_data.get("uk_points"),
            crime_severity=sev,
            statute_of_limitations_date=DeadlineCalculator.calculate_statute_of_limitations(c_d, sev),
        )
        session.add(ep)
        session.flush()
        AuditLogger.log_create(session, ep, employee_id, case.id)
        session.commit()
        return ep

    @staticmethod
    def add_decision(
        session: Session,
        case: CriminalCase,
        dec_data: Dict[str, Any],
        employee_id: Optional[str],
    ) -> CaseDecision:
        """Регистрирует процессуальное решение по УД и пересчитывает процессуальный срок."""
        dec = CaseDecision(case_id=case.id, **dec_data)
        session.add(dec)
        session.flush()

        dtype = dec.decision_type
        d_date = dec.decision_date
        init_d = case.initiation_datetime.date()

        if dtype in ("extend", "extend_inquiry"):
            if dec.new_deadline_date:
                case.current_deadline = dec.new_deadline_date
            elif dec.total_months:
                case.current_deadline = DeadlineCalculator.add_months(init_d, dec.total_months)
            elif dec.extra_days:
                base_dl = case.current_deadline or d_date
                case.current_deadline = base_dl + timedelta(days=dec.extra_days)
            case.status = "in_progress"
        elif dtype == "suspend":
            case.status = "suspended"
            case.current_deadline = None
        elif dtype in ("resume", "return_additional"):
            case.status = "in_progress"
            if dec.new_deadline_date:
                case.current_deadline = dec.new_deadline_date
            else:
                days = dec.extra_days if (dec.extra_days and dec.extra_days > 0) else 30
                case.current_deadline = d_date + timedelta(days=days)
        elif dtype in ("send_to_court", "send_to_prosecutor", "terminate"):
            case.status = "completed"
            case.current_deadline = None
        elif dtype == "transfer":
            case.status = "transferred"
            case.current_deadline = None

        AuditLogger.log_create(session, dec, employee_id, case.id)
        AuditLogger.log_update(session, case, employee_id, case.id)
        session.commit()
        return dec

    @staticmethod
    def join_cases(
        session: Session,
        main_case: CriminalCase,
        joined_case: CriminalCase,
        decision_date: date,
        employee_id: Optional[str],
    ) -> None:
        """Соединяет уголовные дела в одно производство по ст. 153 УПК РФ."""
        joined_case.status = "joined"
        joined_case.parent_case_id = main_case.id
        joined_case.current_deadline = None

        dec = CaseDecision(
            case_id=joined_case.id,
            decision_type="join",
            decision_date=decision_date,
            grounds_article="ст. 153 УПК РФ",
            notes=f"Соединено в одно производство с УД № {main_case.case_number}",
        )
        session.add(dec)
        AuditLogger.log_create(session, dec, employee_id, joined_case.id)
        AuditLogger.log_update(session, joined_case, employee_id, joined_case.id)
        session.commit()
        SettingsService.copy_joined_case_folder(joined_case, main_case)

    @classmethod
    def generate_default_work_plan(
        cls,
        session: Session,
        case: CriminalCase,
        employee_id: Optional[str],
        auto_commit: bool = True,
    ) -> None:
        """Формирует типовой календарный план расследования при возбуждении уголовного дела."""
        init_dt = case.initiation_datetime if isinstance(case.initiation_datetime, datetime) else datetime.combine(case.initiation_datetime, datetime.min.time())
        deadline_d = case.current_deadline or (init_dt.date() + timedelta(days=30))
        deadline_dt = datetime.combine(deadline_d, init_dt.time())

        def clamp_dt(target_dt: datetime) -> datetime:
            return max(init_dt, min(deadline_dt, target_dt))

        active_parts = [p for p in case.participants if not p.is_deleted]
        victims = [p for p in active_parts if p.role_type in ("victim", "applicant")]
        witnesses = [p for p in active_parts if p.role_type in ("witness", "eyewitness")]
        suspects = [p for p in active_parts if p.role_type in ("suspect", "accused")]

        plan_items: List[tuple[str, datetime]] = []
        if victims:
            for v in victims:
                plan_items.append((f"Признать потерпевшим {v.full_name}", clamp_dt(init_dt)))
                plan_items.append((f"Допросить потерпевшего {v.full_name}", clamp_dt(init_dt + timedelta(days=3))))
        else:
            plan_items.append(("Признать потерпевшим ____", clamp_dt(init_dt)))
            plan_items.append(("Допросить потерпевшего ____", clamp_dt(init_dt + timedelta(days=3))))

        if witnesses:
            for idx, w in enumerate(witnesses):
                plan_items.append((f"Допросить свидетеля {w.full_name}", clamp_dt(init_dt + timedelta(days=min(15, 3 + idx * 2)))))
        else:
            plan_items.append(("Допросить свидетеля ____", clamp_dt(init_dt + timedelta(days=5))))

        plan_items.extend([
            ("Назначить судебную экспертизу", clamp_dt(init_dt + timedelta(days=3))),
            ("Выполнить требования ст. 198 УПК РФ", clamp_dt(init_dt + timedelta(days=4))),
            ("Осмотреть изъятые предметы", clamp_dt(init_dt + timedelta(days=5))),
            ("Признать изъятые предметы вещественными доказательствами", clamp_dt(init_dt + timedelta(days=6))),
            ("Истребовать заключение эксперта", clamp_dt(init_dt + timedelta(days=15))),
            ("Выполнить требования ст. 206 УПК РФ", clamp_dt(init_dt + timedelta(days=17))),
        ])

        if suspects:
            for s in suspects:
                plan_items.extend([
                    (f"Допросить подозреваемого {s.full_name}", clamp_dt(init_dt)),
                    (f"Избрать меру пресечения в отношении {s.full_name}", clamp_dt(init_dt + timedelta(days=1))),
                    (f"Составить обвинение в отношении {s.full_name}", clamp_dt(init_dt + timedelta(days=7))),
                    (f"Предъявить обвинение и допросить обвиняемым {s.full_name}", clamp_dt(init_dt + timedelta(days=8))),
                ])
            plan_items.extend([
                ("Выполнить требования ст. 215 УПК РФ", clamp_dt(deadline_dt - timedelta(days=10))),
                ("Выполнить требования ст. 216 УПК РФ", clamp_dt(deadline_dt - timedelta(days=9))),
                ("Выполнить требования ст. 217 УПК РФ", clamp_dt(deadline_dt - timedelta(days=7))),
                ("Составить обвинительное заключение (акт)", clamp_dt(deadline_dt - timedelta(days=5))),
            ])

        for title, sched_dt in plan_items:
            session.add(WorkPlan(
                case_id=case.id,
                action_title=title,
                scheduled_datetime=sched_dt,
                duration_minutes=60,
                assignee_id=employee_id or case.lead_investigator_id,
                is_completed=False,
            ))
        session.flush()
        if auto_commit:
            session.commit()

    @classmethod
    def sync_work_plan_for_participant(
        cls,
        session: Session,
        case: CriminalCase,
        participant: Any,
        employee_id: Optional[str],
    ) -> int:
        """Добавляет мероприятия в план расследования при появлении нового потерпевшего, свидетеля или фигуранта."""
        if not participant or getattr(participant, "is_deleted", False):
            return 0

        role = getattr(participant, "role_type", "")
        fio = (getattr(participant, "full_name", "") or "").strip()
        if not fio or role not in ("victim", "witness", "suspect", "accused"):
            return 0

        now_dt = datetime.now()
        deadline_d = case.current_deadline or (now_dt.date() + timedelta(days=30))
        deadline_dt = datetime.combine(deadline_d, now_dt.time())

        def clamp_dt(target_dt: datetime) -> datetime:
            return max(now_dt, min(deadline_dt, target_dt))

        active_plans = [wp for wp in case.work_plans if not wp.is_deleted]
        existing_titles = {wp.action_title.strip().lower() for wp in active_plans}

        placeholder_prefixes = {
            "victim": ("признать потерпевшим ____", "допросить потерпевшего ____"),
            "witness": ("допросить свидетеля ____",),
        }
        for wp in active_plans:
            if wp.action_title.strip().lower() in placeholder_prefixes.get(role, ()):
                wp.is_deleted = True

        candidates: List[tuple[str, datetime]] = []
        if role == "victim":
            candidates.extend([
                (f"Признать потерпевшим {fio}", clamp_dt(now_dt)),
                (f"Допросить потерпевшего {fio}", clamp_dt(now_dt + timedelta(days=3))),
            ])
        elif role == "witness":
            candidates.append((f"Допросить свидетеля {fio}", clamp_dt(now_dt + timedelta(days=5))))
        elif role in ("suspect", "accused"):
            candidates.extend([
                (f"Допросить подозреваемого {fio}", clamp_dt(now_dt)),
                (f"Избрать меру пресечения в отношении {fio}", clamp_dt(now_dt + timedelta(days=1))),
                (f"Составить обвинение в отношении {fio}", clamp_dt(now_dt + timedelta(days=7))),
                (f"Предъявить обвинение и допросить обвиняемым {fio}", clamp_dt(now_dt + timedelta(days=8))),
            ])
            ending_items = [
                ("Выполнить требования ст. 215 УПК РФ", clamp_dt(deadline_dt - timedelta(days=10))),
                ("Выполнить требования ст. 216 УПК РФ", clamp_dt(deadline_dt - timedelta(days=9))),
                ("Выполнить требования ст. 217 УПК РФ", clamp_dt(deadline_dt - timedelta(days=7))),
                ("Составить обвинительное заключение (акт)", clamp_dt(deadline_dt - timedelta(days=5))),
            ]
            for end_title, end_dt in ending_items:
                if end_title.lower() not in existing_titles:
                    candidates.append((end_title, end_dt))

        added = 0
        for title, sched_dt in candidates:
            if title.lower() in existing_titles:
                continue
            wp = WorkPlan(
                case_id=case.id,
                action_title=title,
                scheduled_datetime=sched_dt,
                duration_minutes=60,
                assignee_id=employee_id or case.lead_investigator_id,
                participant_id=participant.id,
                is_completed=False,
            )
            session.add(wp)
            session.flush()
            AuditLogger.log_create(session, wp, employee_id, case.id)
            existing_titles.add(title.lower())
            added += 1

        if added > 0:
            session.commit()
        return added

    @staticmethod
    def add_supervisor_instruction(
        session: Session,
        case: CriminalCase,
        instruction_text: str,
        due_date: date,
        author_id: Optional[str],
    ) -> SupervisorInstruction:
        """Регистрирует указание руководителя/прокурора и ставит его в план расследования следователя."""
        sched_dt = datetime.combine(due_date, datetime.min.time()).replace(hour=10)
        wp = WorkPlan(
            case_id=case.id,
            action_title=f"[Указание руководителя] {instruction_text.strip()}",
            scheduled_datetime=sched_dt,
            duration_minutes=60,
            assignee_id=case.lead_investigator_id,
            is_completed=False,
        )
        session.add(wp)
        session.flush()

        instr = SupervisorInstruction(
            case_id=case.id,
            author_id=author_id,
            assignee_id=case.lead_investigator_id,
            instruction_text=instruction_text.strip(),
            due_date=due_date,
            is_completed=False,
            work_plan_id=wp.id,
        )
        session.add(instr)
        session.flush()
        AuditLogger.log_create(session, instr, author_id, case.id)
        session.commit()
        return instr

    @staticmethod
    def global_search(session: Session, query: str) -> List[Dict[str, Any]]:
        """Выполняет сквозной поиск по УД в производстве, архиву, материалам КУСП, участникам и вещдокам."""
        q = (query or "").strip().lower()
        if len(q) < 2:
            return []

        results: List[Dict[str, Any]] = []
        for c in session.query(CriminalCase).filter(CriminalCase.is_deleted.is_(False)).all():
            matched_in = []
            if q in (c.case_number or "").lower() or q in (c.short_summary or "").lower() or q in (c.full_plot or "").lower():
                matched_in.append("Реквизиты / фабула УД")
            for p in c.participants:
                if not p.is_deleted and (
                    q in (p.full_name or "").lower()
                    or q in (p.mobile_phones or "").lower()
                    or q in (p.identity_document or "").lower()
                    or q in (p.registration_address or "").lower()
                ):
                    matched_in.append(f"Участник: {p.full_name}")
            for ev in c.evidence:
                if not ev.is_deleted and (q in (ev.item_name or "").lower() or q in (ev.individual_features or "").lower()):
                    matched_in.append(f"Вещдок: {ev.item_name}")
            if matched_in:
                results.append({
                    "kind": "case",
                    "id": c.id,
                    "number": f"УД № {c.case_number}",
                    "status": c.status,
                    "match_details": "; ".join(matched_in[:3]),
                    "summary": c.short_summary or "",
                })

        for m in session.query(InspectionMaterial).filter(InspectionMaterial.is_deleted.is_(False)).all():
            matched_m = []
            if q in (m.kusp_number or "").lower() or q in (m.applicant or "").lower() or q in (m.summary or "").lower():
                matched_m.append("Материал КУСП")
            for p in m.participants:
                if not p.is_deleted and (q in (p.full_name or "").lower() or q in (p.mobile_phones or "").lower()):
                    matched_m.append(f"Участник КУСП: {p.full_name}")
            if matched_m:
                results.append({
                    "kind": "material",
                    "id": m.id,
                    "number": f"КУСП № {m.kusp_number}",
                    "status": m.status,
                    "match_details": "; ".join(matched_m[:3]),
                    "summary": m.summary or "",
                })
        return results
