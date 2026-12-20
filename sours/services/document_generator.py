#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 20.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import date, datetime
from pathlib import Path
from typing import Optional
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docxtpl import DocxTemplate
from sqlalchemy.orm import Session

from sours.core.app_config import AppConfig
from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.criminal_case import CriminalCase
from sours.models.department import Department
from sours.models.participant import Participant
from sours.models.user import User
from sours.services.departments_seeder import DepartmentsSeeder
from sours.services.uk_jurisdiction_service import UkJurisdictionService

MONTHS_GEN = {
    1: "января", 2: "февраля", 3: "марта", 4: "апреля",
    5: "мая", 6: "июня", 7: "июля", 8: "августа",
    9: "сентября", 10: "октября", 11: "ноября", 12: "декабря",
}

class DocumentGenerator:
    """Сервис генерации процессуальных документов Word (.docx) с подстановкой тегов и углового штампа."""

    @staticmethod
    def _inflect_fio(full_name: str, case_code: str) -> str:
        """Склоняет русское ФИО в заданный падеж (gent/datv/accs/ablt/loct) через pymorphy3 при наличии."""
        if not full_name:
            return ""
        try:
            import pymorphy3
            morph = pymorphy3.MorphAnalyzer()
            words = full_name.split()
            inflected = []
            for w in words:
                parsed = morph.parse(w)
                if parsed:
                    form = parsed[0].inflect({case_code})
                    if form:
                        res = form.word.capitalize() if w[0].isupper() else form.word
                        inflected.append(res)
                        continue
                inflected.append(w)
            return " ".join(inflected)
        except Exception:
            return full_name

    @staticmethod
    def _build_corner_stamp_subdoc(doc_tpl: DocxTemplate, session: Session, dept: Optional[Department], is_reply: bool = False):
        """Создаёт Subdoc-блок углового штампа по ГОСТ Р 7.0.97-2016 (герб, 12 пт/10.5 пт, прописные, флажки, дата/№)."""
        sub = doc_tpl.new_subdoc()
        stamp_org = DepartmentsSeeder.resolve_stamp_owner(session, dept)
        if not stamp_org:
            return sub

        def _add_centered_line(text_val: str, size_pt: float, bold: bool = False):
            p = sub.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            r = p.add_run(text_val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(size_pt)
            r.bold = bold
            return p

        # 1. Геральдический знак по центру
        img_rel = getattr(stamp_org, "heraldic_image_path", None)
        if img_rel:
            img_path = Path(img_rel)
            if not img_path.is_absolute():
                img_path = AppConfig.BASE_DIR / img_path
            if img_path.exists():
                p_img = sub.add_paragraph()
                p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_img.paragraph_format.space_before = Pt(0)
                p_img.paragraph_format.space_after = Pt(2)
                p_img.add_run().add_picture(str(img_path), height=Cm(1.65))

        # 2. Сокращённое название вышестоящего органа (12 пт, полужирный)
        if stamp_org.parent:
            up_short = (stamp_org.parent.short_name or stamp_org.parent.name or "").strip()
            if up_short:
                _add_centered_line(up_short, 12.0, bold=True)

        # 3. Полное наименование органа (12 пт, полужирный, ВСЕ БУКВЫ ПРОПИСНЫЕ)
        org_upper = (stamp_org.name or "").strip().upper()
        if org_upper:
            _add_centered_line(org_upper, 12.0, bold=True)

        # 4. Сокращённое наименование органа в круглых скобках (12 пт, обычный)
        if getattr(stamp_org, "stamp_show_short_name", True) and stamp_org.short_name:
            _add_centered_line(f"({stamp_org.short_name.strip()})", 12.0, bold=False)

        # 5. Наименование структурного подразделения до адреса (если включён флажок и сотрудник в подотделе)
        if getattr(stamp_org, "stamp_show_subdivision", False) and dept and dept.id != stamp_org.id:
            _add_centered_line(dept.name.strip(), 11.0, bold=False)

        # 6. Почтовый адрес (10.5 пт, обычный)
        addr = (stamp_org.postal_address or (dept.postal_address if dept else "") or "").strip()
        if addr:
            _add_centered_line(addr, 10.5, bold=False)

        # 7. Адрес сайта и электронная почта (10.5 пт, обычный)
        web_parts = []
        if getattr(stamp_org, "stamp_show_website", True):
            web_val = (stamp_org.website or (dept.website if dept else "") or "").strip()
            if web_val:
                web_parts.append(web_val)
        if getattr(stamp_org, "stamp_show_email", True):
            mail_val = (stamp_org.email or (dept.email if dept else "") or "").strip()
            if mail_val:
                web_parts.append(f"e-mail: {mail_val}")
        if web_parts:
            _add_centered_line(", ".join(web_parts), 10.5, bold=False)

        # 8. Телефоны (10.5 пт, обычный)
        if getattr(stamp_org, "stamp_show_phone", True):
            phone_val = (stamp_org.phone or (dept.phone if dept else "") or "").strip()
            if phone_val:
                _add_centered_line(f"тел.: {phone_val}", 10.5, bold=False)

        # 9. Блок даты и исходящего номера регистрации
        p_reg = _add_centered_line("«___» ____________ 202__ г.  № _______________", 11.0, bold=False)
        p_reg.paragraph_format.space_before = Pt(4)

        # 10. Блок ссылки на входящий документ (для ответных писем)
        if is_reply:
            p_in = _add_centered_line("На № _______________ от «___» ____________ 202__ г.", 11.0, bold=False)
            p_in.paragraph_format.space_before = Pt(2)

        return sub

    @classmethod
    def render_template_to_case(
        cls,
        session: Session,
        case: CriminalCase,
        template_path: str | Path,
        target_subfolder: str = "постановления",
        participant: Optional[Participant] = None,
        current_user: Optional[User] = None,
        doc_date: Optional[date] = None,
    ) -> Path:
        """Подставляет реквизиты УД, участника, подразделения и угловой штамп в шаблон .docx."""
        tpl_file = Path(template_path)
        doc_tpl = DocxTemplate(str(tpl_file))
        settings = SettingsService.get_all_settings()

        use_date = doc_date or date.today()
        date_words = f"«{use_date.day:02d}» {MONTHS_GEN.get(use_date.month, '')} {use_date.year} г."

        emp = (current_user.employee if (current_user and current_user.employee) else case.lead_investigator)
        dept = emp.department if emp else None
        parent_dept = dept.parent if (dept and dept.parent) else None
        chief_emp = dept.chief_employee if (dept and dept.chief_employee) else None
        pros_dept = dept.prosecutor_dept if (dept and dept.prosecutor_dept) else None
        court_dept = dept.court_dept if (dept and dept.court_dept) else None

        # Эпизод и квалификация УК РФ
        active_eps = [e for e in (case.episodes or []) if not e.is_deleted]
        ep = active_eps[0] if active_eps else None
        uk_qual = UkJurisdictionService.format_qualification(ep.uk_code, ep.uk_points) if (ep and ep.uk_code) else ""

        # Участник процесса и склонение ФИО по падежам
        p_fio = participant.full_name if participant else ""
        p_short = ""
        if participant and participant.last_name:
            ini1 = f"{participant.first_name[0]}." if participant.first_name else ""
            ini2 = f"{participant.middle_name[0]}." if participant.middle_name else ""
            p_short = f"{participant.last_name} {ini1}{ini2}".strip()

        anketa_parts = []
        if participant:
            anketa_parts.append(p_fio)
            if participant.birth_date:
                anketa_parts.append(f"{participant.birth_date.strftime('%d.%m.%Y')} года рождения")
            if participant.birth_place:
                anketa_parts.append(f"уроженец(ка) {participant.birth_place}")
            if participant.reg_address:
                anketa_parts.append(f"зарегистрированный(ая) по адресу: {participant.reg_address}")
            if participant.actual_address and participant.actual_address != participant.reg_address:
                anketa_parts.append(f"проживающий(ая) по адресу: {participant.actual_address}")
            if participant.workplace:
                anketa_parts.append(f"работающий(ая): {participant.workplace}")
            if participant.identity_doc:
                anketa_parts.append(f"документ, удостоверяющий личность: {participant.identity_doc}")

        # Сведения для углового штампа
        stamp_org = DepartmentsSeeder.resolve_stamp_owner(session, dept)
        stamp_parent_short = (
            (stamp_org.parent.short_name or stamp_org.parent.name)
            if (stamp_org and stamp_org.parent) else ""
        )
        stamp_org_upper = (stamp_org.name or "").upper() if stamp_org else ""
        stamp_org_short_parens = f"({stamp_org.short_name})" if (stamp_org and stamp_org.short_name) else ""
        stamp_subdiv = dept.name if (dept and stamp_org and dept.id != stamp_org.id) else ""
        stamp_addr = (stamp_org.postal_address if stamp_org else "") or (dept.postal_address if dept else "") or ""
        stamp_web = (stamp_org.website if stamp_org else "") or (dept.website if dept else "") or ""
        stamp_mail = (stamp_org.email if stamp_org else "") or (dept.email if dept else "") or ""
        stamp_phone = (stamp_org.phone if stamp_org else "") or (dept.phone if dept else "") or ""
        stamp_web_email = ", ".join(x for x in (stamp_web, f"e-mail: {stamp_mail}" if stamp_mail else "") if x)

        inv_short = ""
        if emp and emp.last_name:
            i1 = f"{emp.first_name[0]}." if emp.first_name else ""
            i2 = f"{emp.middle_name[0]}." if emp.middle_name else ""
            inv_short = f"{emp.last_name} {i1}{i2}".strip()

        chief_short = ""
        if chief_emp and chief_emp.last_name:
            c1 = f"{chief_emp.first_name[0]}." if chief_emp.first_name else ""
            c2 = f"{chief_emp.middle_name[0]}." if chief_emp.middle_name else ""
            chief_short = f"{chief_emp.last_name} {c1}{c2}".strip()

        context = {
            "case_number": case.case_number or "",
            "initiation_date": case.initiation_datetime.strftime("%d.%m.%Y") if case.initiation_datetime else "",
            "initiation_time": case.initiation_datetime.strftime("%H:%M") if case.initiation_datetime else "",
            "initiation_place": case.initiation_place or "",
            "initiation_grounds": case.initiation_grounds or "",
            "short_summary": case.short_summary or "",
            "full_plot": case.full_plot or "",
            "investigation_form": LabelsRu.investigation_form(case.investigation_form),
            "current_deadline": case.current_deadline.strftime("%d.%m.%Y") if case.current_deadline else "",
            "damage_amount": f"{float(case.damage_amount or 0.0):.2f}",
            "seized_property_amount": f"{float(case.seized_property_amount or 0.0):.2f}",
            "suspended_operations_amount": f"{float(case.suspended_operations_amount or 0.0):.2f}",
            "compensated_damage_amount": f"{float(case.compensated_damage_amount or 0.0):.2f}",
            "kusp_number": ep.kusp_number if ep else "",
            "kusp_date": ep.kusp_date.strftime("%d.%m.%Y") if (ep and ep.kusp_date) else "",
            "uk_qualification": uk_qual,
            "uk_article": ep.uk_code if ep else "",
            "uk_part": ep.uk_part if (ep and ep.uk_part) else "",
            "uk_points": ep.uk_points if (ep and ep.uk_points) else "",
            "crime_severity": LabelsRu.crime_severity(ep.crime_severity) if (ep and ep.crime_severity) else "",
            "crime_place": ep.crime_place if (ep and ep.crime_place) else "",
            "crime_datetime": ep.crime_datetime.strftime("%d.%m.%Y %H:%M") if (ep and ep.crime_datetime) else "",
            "applicant": ep.applicant if (ep and ep.applicant) else "",
            "investigator_fio": emp.full_name if emp else "",
            "investigator_short_fio": inv_short,
            "investigator_position": emp.position if emp else "",
            "investigator_rank": emp.rank if emp else "",
            "department_name": dept.name if dept else "",
            "department_short_name": (dept.short_name or dept.name) if dept else "",
            "department_address": (dept.postal_address or "") if dept else "",
            "department_website": (dept.website or "") if dept else "",
            "department_email": (dept.email or "") if dept else "",
            "department_phone": (dept.phone or "") if dept else "",
            "department_extra_info": (dept.extra_info or "") if dept else "",
            "parent_department_name": parent_dept.name if parent_dept else "",
            "parent_department_short_name": (parent_dept.short_name or parent_dept.name) if parent_dept else "",
            "department_chief_fio": chief_emp.full_name if chief_emp else "",
            "department_chief_short_fio": chief_short,
            "department_chief_position": chief_emp.position if chief_emp else "",
            "department_chief_rank": chief_emp.rank if chief_emp else "",
            "prosecutor_department": pros_dept.name if pros_dept else settings.get("prosecutor_department", ""),
            "prosecutor_fio": settings.get("prosecutor_fio", ""),
            "court_department": court_dept.name if court_dept else settings.get("court_department", ""),
            "court_head_fio": settings.get("court_head_fio", ""),
            "participant_fio": p_fio,
            "participant_fio_gen": cls._inflect_fio(p_fio, "gent"),
            "participant_fio_dat": cls._inflect_fio(p_fio, "datv"),
            "participant_fio_acc": cls._inflect_fio(p_fio, "accs"),
            "participant_fio_ins": cls._inflect_fio(p_fio, "ablt"),
            "participant_fio_pre": cls._inflect_fio(p_fio, "loct"),
            "participant_short_fio": p_short,
            "participant_role": LabelsRu.participant_role(participant.role_type) if participant else "",
            "participant_birth_date": participant.birth_date.strftime("%d.%m.%Y") if (
                        participant and participant.birth_date) else "",
            "participant_birth_place": participant.birth_place if (participant and participant.birth_place) else "",
            "participant_reg_address": participant.reg_address if (participant and participant.reg_address) else "",
            "participant_actual_address": participant.actual_address if (
                        participant and participant.actual_address) else "",
            "participant_phones": participant.mobile_phones if (participant and participant.mobile_phones) else "",
            "participant_document": participant.identity_doc if (participant and participant.identity_doc) else "",
            "participant_workplace": participant.workplace if (participant and participant.workplace) else "",
            "participant_anketa_block": ", ".join(anketa_parts),
            "current_date": use_date.strftime("%d.%m.%Y"),
            "current_date_words": date_words,
            "current_year": str(use_date.year),
            "corner_stamp": cls._build_corner_stamp_subdoc(doc_tpl, session, dept, is_reply=False),
            "corner_stamp_reply": cls._build_corner_stamp_subdoc(doc_tpl, session, dept, is_reply=True),
            "stamp_parent_short_name": stamp_parent_short,
            "stamp_org_name_upper": stamp_org_upper,
            "stamp_org_short_parens": stamp_org_short_parens,
            "stamp_subdivision_name": stamp_subdiv,
            "stamp_address": stamp_addr,
            "stamp_web_email": stamp_web_email,
            "stamp_phone": stamp_phone,
        }

        doc_tpl.render(context)
        case_dir = SettingsService.ensure_case_tree(case) / target_subfolder
        case_dir.mkdir(parents=True, exist_ok=True)
        part_sfx = f"_{SettingsService.sanitize_folder_name(p_short)}" if p_short else ""
        ts_sfx = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = case_dir / f"{tpl_file.stem}{part_sfx}_{ts_sfx}.docx"
        doc_tpl.save(str(out_path))
        return out_path

    @staticmethod
    def get_tags_catalog() -> list[dict[str, str]]:
        """Возвращает полный структурированный справочник Jinja2-тегов для шаблонов документов .docx."""
        return [
            # 1. Уголовное дело и процессуальные сроки
            {"category": "1. Уголовное дело и сроки", "tag": "{{ case_number }}", "desc": "Регистрационный номер уголовного дела", "example": "12601050001000125"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ initiation_date }}", "desc": "Дата возбуждения уголовного дела (ДД.ММ.ГГГГ)", "example": "15.12.2026"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ initiation_time }}", "desc": "Время возбуждения уголовного дела (ЧЧ:ММ)", "example": "14:20"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ initiation_place }}", "desc": "Место вынесения постановления о ВУД", "example": "г. Владивосток"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ initiation_grounds }}", "desc": "Повод и основание возбуждения уголовного дела", "example": "Заявление о преступлении КУСП № 1045"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ short_summary }}", "desc": "Краткая фабула уголовного дела", "example": "Тайное хищение имущества гр. Петрова П.П."},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ full_plot }}", "desc": "Подробное описание обстоятельств преступления (фабула)", "example": "10.12.2026 около 18:00 неустановленное лицо..."},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ investigation_form }}", "desc": "Форма предварительного расследования", "example": "Предварительное следствие"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ current_deadline }}", "desc": "Текущий контрольный срок расследования по делу", "example": "15.02.2027"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ damage_amount }}", "desc": "Сумма причинённого имущественного ущерба (руб.)", "example": "45000.00"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ seized_property_amount }}", "desc": "Стоимость имущества, на которое наложен арест (ст. 115 УПК)", "example": "30000.00"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ suspended_operations_amount }}", "desc": "Сумма приостановленных операций (ст. 115.2 УПК)", "example": "15000.00"},
            {"category": "1. Уголовное дело и сроки", "tag": "{{ compensated_damage_amount }}", "desc": "Сумма добровольно возмещённого ущерба (руб.)", "example": "10000.00"},

            # 2. Эпизод преступления и квалификация УК РФ
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ kusp_number }}", "desc": "Регистрационный номер сообщения в КУСП", "example": "1045"},
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ kusp_date }}", "desc": "Дата регистрации сообщения в КУСП", "example": "10.12.2026"},
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ uk_qualification }}", "desc": "Полная формула квалификации по УК РФ (пункт, часть, статья)", "example": "п. «в» ч. 2 ст. 158 УК РФ"},
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ uk_article }}", "desc": "Номер статьи УК РФ", "example": "158"},
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ uk_part }}", "desc": "Часть статьи УК РФ", "example": "2"},
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ uk_points }}", "desc": "Квалифицирующие пункты статьи УК РФ", "example": "в"},
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ crime_severity }}", "desc": "Категория тяжести преступления (ст. 15 УК РФ)", "example": "средней тяжести"},
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ crime_place }}", "desc": "Место совершения преступления", "example": "г. Владивосток, ул. Светланская, д. 15"},
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ crime_datetime }}", "desc": "Дата и время совершения преступления", "example": "10.12.2026 18:30"},
            {"category": "2. Эпизод и квалификация УК РФ", "tag": "{{ applicant }}", "desc": "Заявитель / потерпевшая организация по эпизоду", "example": "Петров Пётр Петрович"},

            # 3. Следователь / дознаватель и подразделение
            {"category": "3. Следователь и подразделение", "tag": "{{ investigator_fio }}", "desc": "Полные ФИО следователя / дознавателя", "example": "Смирнов Алексей Петрович"},
            {"category": "3. Следователь и подразделение", "tag": "{{ investigator_short_fio }}", "desc": "Фамилия и инициалы следователя / дознавателя", "example": "Смирнов А.П."},
            {"category": "3. Следователь и подразделение", "tag": "{{ investigator_position }}", "desc": "Должность сотрудника", "example": "старший следователь"},
            {"category": "3. Следователь и подразделение", "tag": "{{ investigator_rank }}", "desc": "Специальное звание сотрудника", "example": "майор юстиции"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_name }}", "desc": "Полное наименование следственного отдела / органа дознания", "example": "СО ОП № 1 УМВД России по г. Владивостоку"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_short_name }}", "desc": "Краткое наименование подразделения", "example": "СО ОП № 1"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_address }}", "desc": "Почтовый адрес подразделения", "example": "690001, г. Владивосток, ул. Пушкинская, д. 10"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_website }}", "desc": "Официальный сайт подразделения в сети Интернет", "example": "https://25.мвд.рф"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_email }}", "desc": "Адрес электронной почты подразделения", "example": "so_op1@mvd.ru"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_phone }}", "desc": "Телефоны дежурной части, канцелярии и руководства", "example": "+7 (423) 249-09-20"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_extra_info }}", "desc": "Иная служебная информация подразделения", "example": "Код органа 05001"},
            {"category": "3. Следователь и подразделение", "tag": "{{ parent_department_name }}", "desc": "Полное наименование вышестоящего органа", "example": "УМВД России по Приморскому краю"},
            {"category": "3. Следователь и подразделение", "tag": "{{ parent_department_short_name }}", "desc": "Сокращённое наименование вышестоящего органа", "example": "УМВД России по ПК"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_chief_fio }}", "desc": "Полные ФИО руководителя подразделения", "example": "Кузнецов Олег Викторович"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_chief_short_fio }}", "desc": "Фамилия и инициалы руководителя подразделения", "example": "Кузнецов О.В."},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_chief_position }}", "desc": "Должность руководителя подразделения", "example": "Начальник следственного отдела"},
            {"category": "3. Следователь и подразделение", "tag": "{{ department_chief_rank }}", "desc": "Специальное звание руководителя подразделения", "example": "полковник юстиции"},

            # 4. Надзирающая прокуратура и суд
            {"category": "4. Прокуратура и суд", "tag": "{{ prosecutor_department }}", "desc": "Наименование надзирающей прокуратуры (из карточки отдела или Настроек)", "example": "Прокуратура Ленинского района г. Владивостока"},
            {"category": "4. Прокуратура и суд", "tag": "{{ prosecutor_fio }}", "desc": "ФИО и классный чин прокурора", "example": "советник юстиции Ковалёв И.С."},
            {"category": "4. Прокуратура и суд", "tag": "{{ court_department }}", "desc": "Наименование суда первой инстанции (из карточки отдела или Настроек)", "example": "Ленинский районный суд г. Владивостока"},
            {"category": "4. Прокуратура и суд", "tag": "{{ court_head_fio }}", "desc": "ФИО председателя / судьи", "example": "Соколова Е.В."},

            # 5. Участник процесса (с морфологическим склонением по падежам)
            {"category": "5. Участник процесса", "tag": "{{ participant_fio }}", "desc": "ФИО участника в именительном падеже (Кто?)", "example": "Иванов Сергей Николаевич"},
            {"category": "5. Участник процесса", "tag": "{{ participant_fio_gen }}", "desc": "ФИО участника в родительном падеже (Кого?)", "example": "Иванова Сергея Николаевича"},
            {"category": "5. Участник процесса", "tag": "{{ participant_fio_dat }}", "desc": "ФИО участника в дательном падеже (Кому?)", "example": "Иванову Сергею Николаевичу"},
            {"category": "5. Участник процесса", "tag": "{{ participant_fio_acc }}", "desc": "ФИО участника в винительном падеже (Кого?)", "example": "Иванова Сергея Николаевича"},
            {"category": "5. Участник процесса", "tag": "{{ participant_fio_ins }}", "desc": "ФИО участника в творительном падеже (Кем?)", "example": "Ивановым Сергеем Николаевичем"},
            {"category": "5. Участник процесса", "tag": "{{ participant_fio_pre }}", "desc": "ФИО участника в предложном падеже (О ком?)", "example": "Иванове Сергее Николаевиче"},
            {"category": "5. Участник процесса", "tag": "{{ participant_short_fio }}", "desc": "Фамилия и инициалы участника", "example": "Иванов С.Н."},
            {"category": "5. Участник процесса", "tag": "{{ participant_role }}", "desc": "Процессуальный статус участника", "example": "Потерпевший / Свидетель / Обвиняемый"},
            {"category": "5. Участник процесса", "tag": "{{ participant_birth_date }}", "desc": "Дата рождения участника (ДД.ММ.ГГГГ)", "example": "14.05.1990"},
            {"category": "5. Участник процесса", "tag": "{{ participant_birth_place }}", "desc": "Место рождения участника", "example": "г. Владивосток Приморского края"},
            {"category": "5. Участник процесса", "tag": "{{ participant_reg_address }}", "desc": "Адрес регистрации по месту жительства", "example": "г. Владивосток, ул. Алеутская, д. 20, кв. 5"},
            {"category": "5. Участник процесса", "tag": "{{ participant_actual_address }}", "desc": "Адрес фактического проживания", "example": "г. Владивосток, пр-т Красного Знамени, д. 45"},
            {"category": "5. Участник процесса", "tag": "{{ participant_phones }}", "desc": "Контактные телефоны участника", "example": "+7 (914) 700-11-22"},
            {"category": "5. Участник процесса", "tag": "{{ participant_document }}", "desc": "Документ, удостоверяющий личность (серия, номер, кем и когда выдан)", "example": "Паспорт РФ 05 12 345678 выдан ОУФМС..."},
            {"category": "5. Участник процесса", "tag": "{{ participant_workplace }}", "desc": "Место работы / учёбы и должность участника", "example": "ООО «Восток», менеджер"},
            {"category": "5. Участник процесса", "tag": "{{ participant_anketa_block }}", "desc": "Готовый связный абзац анкетных данных для вводной части протокола допроса", "example": "Иванов С.Н., 14.05.1990 г.р., уроженец..."},

            # 6. Текущая дата и системные поля
            {"category": "6. Дата и системные поля", "tag": "{{ current_date }}", "desc": "Текущая дата формирования документа (ДД.ММ.ГГГГ)", "example": "20.12.2026"},
            {"category": "6. Дата и системные поля", "tag": "{{ current_date_words }}", "desc": "Текущая дата прописью («ДД» месяца ГГГГ г.)", "example": "«20» декабря 2026 г."},
            {"category": "6. Дата и системные поля", "tag": "{{ current_year }}", "desc": "Текущий календарный год", "example": "2026"},

            # 7. Угловой штамп органа (ГОСТ Р 7.0.97-2016)
            {"category": "7. Угловой штамп органа", "tag": "{{ corner_stamp }}", "desc": "Готовый угловой штамп (герб, 12 пт/10.5 пт, прописные, флажки контактов, дата и №)", "example": "[Графический блок штампа]"},
            {"category": "7. Угловой штамп органа", "tag": "{{ corner_stamp_reply }}", "desc": "Готовый угловой штамп для ответных писем (со строкой «На № ___ от ___»)", "example": "[Блок штампа со ссылкой на вх. №]"},
            {"category": "7. Угловой штамп органа", "tag": "{{ stamp_parent_short_name }}", "desc": "Сокращённое наименование вышестоящего органа для углового штампа", "example": "УМВД России по Хабаровскому краю"},
            {"category": "7. Угловой штамп органа", "tag": "{{ stamp_org_name_upper }}", "desc": "Полное наименование органа-владельца штампа ПРОПИСНЫМИ буквами", "example": "УМВД РОССИИ ПО ГОРОДУ ХАБАРОВСКУ"},
            {"category": "7. Угловой штамп органа", "tag": "{{ stamp_org_short_parens }}", "desc": "Сокращённое наименование органа-владельца штампа в круглых скобках", "example": "(УМВД России по г. Хабаровску)"},
            {"category": "7. Угловой штамп органа", "tag": "{{ stamp_subdivision_name }}", "desc": "Наименование структурного подразделения сотрудника (размещается до адреса)", "example": "Следственный отдел"},
            {"category": "7. Угловой штамп органа", "tag": "{{ stamp_address }}", "desc": "Почтовый адрес органа-владельца углового штампа", "example": "680000, г. Хабаровск, ул. Ленина, д. 1"},
            {"category": "7. Угловой штамп органа", "tag": "{{ stamp_web_email }}", "desc": "Адрес сайта и электронная почта для углового штампа", "example": "https://27.мвд.рф, e-mail: umvd@mvd.ru"},
            {"category": "7. Угловой штамп органа", "tag": "{{ stamp_phone }}", "desc": "Телефоны дежурной части и канцелярии для углового штампа", "example": "тел.: (4212) 36-20-29"},
        ]
