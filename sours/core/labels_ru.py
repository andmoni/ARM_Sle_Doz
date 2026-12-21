#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 20.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

class LabelsRu:
    """Единый справочник перевода кодов сущностей, званий, ролей, статусов и решений на русский язык."""

    # Перечни специальных и воинских званий по ведомственной принадлежности
    JUSTICE_RANKS: list[str] = [
        "младший лейтенант юстиции",
        "лейтенант юстиции",
        "старший лейтенант юстиции",
        "капитан юстиции",
        "майор юстиции",
        "подполковник юстиции",
        "полковник юстиции",
        "генерал-майор юстиции",
        "генерал-лейтенант юстиции",
        "генерал-полковник юстиции",
    ]

    POLICE_RANKS: list[str] = [
        "младший лейтенант полиции",
        "лейтенант полиции",
        "старший лейтенант полиции",
        "капитан полиции",
        "майор полиции",
        "подполковник полиции",
        "полковник полиции",
    ]

    INTERNAL_RANKS: list[str] = [
        "младший лейтенант внутренней службы",
        "лейтенант внутренней службы",
        "старший лейтенант внутренней службы",
        "капитан внутренней службы",
        "майор внутренней службы",
        "подполковник внутренней службы",
        "полковник внутренней службы",
    ]

    MILITARY_RANKS: list[str] = [
        "младший лейтенант",
        "лейтенант",
        "старший лейтенант",
        "капитан",
        "майор",
        "подполковник",
        "полковник",
        "генерал-майор",
        "генерал-лейтенант",
        "генерал-полковник",
    ]

    # Наименования ведомственной принадлежности органов и подразделений
    AGENCY_TYPE_LABELS: dict[str, str] = {
        "sk_rf": "Следственный комитет РФ",
        "ovd_investigation": "МВД России (органы предварительного следствия)",
        "ovd_inquiry": "МВД России (органы дознания)",
        "fsb_investigation": "ФСБ России (следственные подразделения)",
        "fssp_inquiry": "ФССП России (органы дознания)",
        "mchs_inquiry": "МЧС России (органы дознания ГПН)",
        "prosecutor": "Органы прокуратуры РФ",
        "court": "Суды общей юрисдикции РФ",
        "other": "Иные государственные органы и организации",
    }

    # Роли пользователей в системе
    USER_ROLE_LABELS: dict[str, str] = {
        "investigator": "Следователь",
        "inquirer": "Дознаватель",
        "chief": "Руководитель СО / ОД",
        "admin": "Администратор системы",
    }

    # Формы предварительного расследования
    INVESTIGATION_FORM_LABELS: dict[str, str] = {
        "preliminary_investigation": "Предварительное следствие",
        "inquiry": "Дознание",
        "short_inquiry": "Дознание в сокращённой форме",
    }

    # Статусы уголовного дела (согласованы с графами Отчётной доски руководителя)
    CASE_STATUS_LABELS: dict[str, str] = {
        "in_progress": "В производстве",
        "joined": "Присоединено к делу",
        "suspended_p1": "Приостановлено (п. 1 ч. 1 ст. 208 УПК РФ)",
        "suspended_p2": "Приостановлено (п. 2 ч. 1 ст. 208 УПК РФ)",
        "suspended_p3": "Приостановлено (п. 3 ч. 1 ст. 208 УПК РФ)",
        "suspended_p3_1": "Приостановлено (п. 3.1 ч. 1 ст. 208 УПК РФ)",
        "suspended_p4": "Приостановлено (п. 4 ч. 1 ст. 208 УПК РФ)",
        "suspended": "Приостановлено (ст. 208 УПК РФ)",
        "sent_prosecutor": "Направлено прокурору с обвинительным заключением (актом)",
        "sent_court": "Направлено в суд с обвинительным заключением (актом)",
        "court_pmmh": "Направлено в суд с мерами медицинского характера",
        "court_fine": "Направлено в суд для прекращения и назначения судебного штрафа",
        "terminated_nonrehab": "Прекращено (нереабилитирующие основания)",
        "terminated_rehab": "Прекращено (реабилитирующие основания)",
        "terminated_minor_pmvv": "Прекращено в отношении несовершеннолетнего (ПМВВ)",
        "terminated": "Прекращено",
        "transferred": "Передано в другой орган",
        "transferred_jurisdiction": "Передано в другой орган",
        "deregistered": "Снято с учёта",
        "destroyed": "Уничтожено",
        "other": "Иной статус",
    }

    # Процессуальные решения по уголовному делу
    DECISION_TYPE_LABELS: dict[str, str] = {
        "initiated": "Возбуждение уголовного дела",
        "extended": "Продление срока расследования",
        "returned_ds": "Возвращено для доп. расследования (ст. 221, 226, 237 УПК РФ)",
        "resumed": "Возобновление производства (ст. 211, 214 УПК РФ)",
        "received_other": "Принято к производству из другого органа (ст. 152 УПК РФ)",
        "sent_prosecutor": "Направлено прокурору с обвинительным заключением (актом)",
        "sent_to_court": "Направлено в суд с обвинительным заключением (актом)",
        "court_fine": "Направлено в суд для прекращения и назначения судебного штрафа",
        "court_pmmh": "Направлено в суд с мерами медицинского характера",
        "terminated_rehab": "Прекращено (реабилитирующие основания)",
        "terminated_nonrehab": "Прекращено (нереабилитирующие основания)",
        "terminated_minor_pmvv": "Прекращено в отношении несовершеннолетнего (ПМВВ)",
        "terminated": "Прекращено производство по уголовному делу",
        "suspended_p1": "Приостановлено (п. 1 ч. 1 ст. 208 УПК РФ)",
        "suspended_p2": "Приостановлено (п. 2 ч. 1 ст. 208 УПК РФ)",
        "suspended_p3": "Приостановлено (п. 3 ч. 1 ст. 208 УПК РФ)",
        "suspended_p3_1": "Приостановлено (п. 3.1 ч. 1 ст. 208 УПК РФ)",
        "suspended_p4": "Приостановлено (п. 4 ч. 1 ст. 208 УПК РФ)",
        "suspended": "Приостановлено (ст. 208 УПК РФ)",
        "transferred_jurisdiction": "Передано в другой орган (ст. 152, ч. 3 ст. 157 УПК РФ)",
        "joined": "Присоединено к делу (ст. 153 УПК РФ)",
        "deregistered": "Снято с учёта",
        "destroyed": "Уничтожено",
        "other": "Иное процессуальное решение",
    }

    # Процессуальный статус участников дела и материала проверки
    PARTICIPANT_ROLE_LABELS: dict[str, str] = {
        "applicant": "Заявитель",
        "victim": "Потерпевший",
        "victim_rep": "Представитель потерпевшего",
        "witness": "Свидетель",
        "suspect": "Подозреваемый",
        "accused": "Обвиняемый",
        "defender": "Защитник (адвокат)",
        "legal_rep": "Законный представитель",
        "civil_plaintiff": "Гражданский истец",
        "civil_defendant": "Гражданский ответчик",
        "specialist": "Специалист",
        "expert": "Эксперт",
        "translator": "Переводчик",
        "attestor": "Понятой",
        "other": "Иной участник",
    }

    # Категории тяжести преступлений (ст. 15 УК РФ)
    CRIME_SEVERITY_LABELS: dict[str, str] = {
        "small": "небольшой тяжести",
        "medium": "средней тяжести",
        "grave": "тяжкое",
        "especially_grave": "особо тяжкое",
    }

    # Статусы судебных экспертиз и ведомственных запросов
    EXAM_STATUS_LABELS: dict[str, str] = {
        "appointed": "Назначена / Направлен запрос",
        "in_progress": "В производстве",
        "completed": "Заключение / Ответ получен",
    }

    # Статусы вещественных доказательств
    EVIDENCE_STATUS_LABELS: dict[str, str] = {
        "stored": "На хранении",
        "returned": "Возвращено владельцу",
        "transferred_court": "Передано в суд при УД",
        "destroyed": "Уничтожено",
        "realized": "Передано на реализацию",
    }

    # Статусы материалов доследственной проверки (КУСП)
    MATERIAL_STATUS_LABELS: dict[str, str] = {
        "in_check": "На проверке (ст. 144 УПК РФ)",
        "extended_10": "Продлён до 10 суток",
        "extended_30": "Продлён до 30 суток",
        "initiated": "Возбуждено уголовное дело",
        "refused": "Отказано в возбуждении УД",
        "transferred": "Передано по подследственности",
    }

    @classmethod
    def get_ranks_for_agency(cls, role: str | None, agency_hint: str | None) -> list[str]:
        """Возвращает релевантный перечень званий по роли и ведомству сотрудника."""
        hint = (agency_hint or "").lower()
        if not hint:
            return cls.JUSTICE_RANKS + cls.POLICE_RANKS + cls.INTERNAL_RANKS + cls.MILITARY_RANKS
        if "фсб" in hint:
            return cls.MILITARY_RANKS
        if any(k in hint for k in ("фссп", "мчс")):
            return cls.INTERNAL_RANKS
        if role == "inquirer" and "мвд" in hint:
            return cls.POLICE_RANKS
        if role == "inquirer" and "ск" not in hint:
            return cls.POLICE_RANKS + cls.INTERNAL_RANKS
        return cls.JUSTICE_RANKS

    @classmethod
    def agency_type(cls, code: str | None) -> str:
        """Возвращает русское наименование ведомственной принадлежности подразделения."""
        return cls.AGENCY_TYPE_LABELS.get(code or "", code or "—")

    @classmethod
    def user_role(cls, code: str | None) -> str:
        """Возвращает русское наименование роли пользователя в системе."""
        return cls.USER_ROLE_LABELS.get(code or "", code or "—")

    @classmethod
    def investigation_form(cls, code: str | None) -> str:
        """Возвращает русское наименование формы предварительного расследования."""
        return cls.INVESTIGATION_FORM_LABELS.get(code or "", code or "—")

    @classmethod
    def case_status(cls, code: str | None) -> str:
        """Возвращает русское наименование текущего статуса уголовного дела."""
        return cls.CASE_STATUS_LABELS.get(code or "", code or "—")

    @classmethod
    def decision_type(cls, code: str | None) -> str:
        """Возвращает русское наименование процессуального решения."""
        return cls.DECISION_TYPE_LABELS.get(code or "", code or "—")

    @classmethod
    def participant_role(cls, code: str | None) -> str:
        """Возвращает русское наименование процессуального статуса участника."""
        return cls.PARTICIPANT_ROLE_LABELS.get(code or "", code or "—")

    @classmethod
    def crime_severity(cls, code: str | None) -> str:
        """Возвращает русское наименование категории тяжести преступления по ст. 15 УК РФ."""
        return cls.CRIME_SEVERITY_LABELS.get(code or "", code or "—")

    @classmethod
    def exam_status(cls, code: str | None) -> str:
        """Возвращает русское наименование статуса экспертизы или ведомственного запроса."""
        return cls.EXAM_STATUS_LABELS.get(code or "", code or "—")

    @classmethod
    def evidence_status(cls, code: str | None) -> str:
        """Возвращает русское наименование статуса вещественного доказательства."""
        return cls.EVIDENCE_STATUS_LABELS.get(code or "", code or "—")

    @classmethod
    def material_status(cls, code: str | None) -> str:
        """Возвращает русское наименование статуса материала доследственной проверки КУСП."""
        return cls.MATERIAL_STATUS_LABELS.get(code or "", code or "—")
