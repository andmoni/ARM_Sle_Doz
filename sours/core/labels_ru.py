#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 12.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from typing import List

# Специальные звания юстиции (для следователей СК РФ и органов предварительного следствия МВД)
JUSTICE_RANKS = [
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

# Специальные звания полиции (для дознавателей и сотрудников органов внутренних дел)
POLICE_RANKS = [
    "младший лейтенант полиции",
    "лейтенант полиции",
    "старший лейтенант полиции",
    "капитан полиции",
    "майор полиции",
    "подполковник полиции",
    "полковник полиции",
]

# Специальные звания внутренней службы (для дознавателей ФССП и ГПН МЧС России)
INTERNAL_SERVICE_RANKS = [
    "младший лейтенант внутренней службы",
    "лейтенант внутренней службы",
    "старший лейтенант внутренней службы",
    "капитан внутренней службы",
    "майор внутренней службы",
    "подполковник внутренней службы",
    "полковник внутренней службы",
]

class LabelsRu:
    """Единый словарь перевода системных кодов БД в русские формулировки и справочник званий РФ."""

    # Статусы уголовных дел
    CASE_STATUS = {
        "in_progress": "В производстве",
        "suspended": "Приостановлено",
        "completed": "Окончено / направлено в суд",
        "joined": "Соединено (ст. 153 УПК РФ)",
        "transferred": "Передано по подследственности",
    }

    # Статусы материалов досудебной проверки КУСП (ст. 144–148 УПК РФ)
    MATERIAL_STATUS = {
        "in_check": "На проверке (3 сут.)",
        "extended_10": "Продлено до 10 суток",
        "extended_30": "Продлено до 30 суток",
        "case_initiated": "Возбуждено уголовное дело",
        "refused": "Отказано в возбуждении УД",
        "transferred": "Передано по подследственности",
    }

    # Формы предварительного расследования
    INVESTIGATION_FORM = {
        "preliminary_investigation": "Предварительное следствие",
        "inquiry": "Дознание",
        "short_inquiry": "Дознание в сокращённой форме",
    }

    # Процессуальные статусы участников дела и проверки
    PARTICIPANT_ROLE = {
        "victim": "Потерпевший",
        "witness": "Свидетель",
        "suspect": "Подозреваемый",
        "accused": "Обвиняемый",
        "applicant": "Заявитель",
        "eyewitness": "Очевидец",
        "lawyer": "Защитник (адвокат)",
        "specialist": "Специалист / эксперт",
        "attestor": "Понятой",
    }

    # Виды процессуальных решений по УД и КУСП
    DECISION_TYPE = {
        "extend": "Продление срока следствия",
        "extend_inquiry": "Продление срока дознания",
        "extend_10": "Продление срока проверки до 10 суток",
        "extend_30": "Продление срока проверки до 30 суток",
        "cancel_refusal": "Отмена постановления об отказе в ВУД (ч. 6 ст. 148 УПК)",
        "suspend": "Приостановление расследования (ст. 208 УПК РФ)",
        "resume": "Возобновление производства (ст. 211 УПК РФ)",
        "return_additional": "Возвращение на дополнительное расследование",
        "send_to_court": "Направление дела в суд / прокурору",
        "send_to_prosecutor": "Направление прокурору с обвинительным актом",
        "terminate": "Прекращение уголовного дела",
        "transfer": "Передача по подследственности",
        "join": "Соединение уголовных дел (ст. 153 УПК РФ)",
        "refuse": "Отказ в возбуждении уголовного дела (ст. 148 УПК РФ)",
        "initiate_case": "Возбуждение уголовного дела (ст. 146 УПК РФ)",
        "reassigned": "Передача материала другому сотруднику",
    }

    # Основания приостановления по ч. 1 ст. 208 УПК РФ
    SUSPENSION_CLAUSE = {
        "1": "п. 1 ч. 1 ст. 208 УПК РФ (лицо не установлено)",
        "2": "п. 2 ч. 1 ст. 208 УПК РФ (подозреваемый/обвиняемый скрылся)",
        "3": "п. 3 ч. 1 ст. 208 УПК РФ (место нахождения известно, нет возможности участия)",
        "3.1": "п. 3.1 ч. 1 ст. 208 УПК РФ (призыв / контракт в ВС РФ в период мобилизации)",
        "4": "п. 4 ч. 1 ст. 208 УПК РФ (тяжкое заболевание подозреваемого/обвиняемого)",
    }

    # Роли пользователей в системе
    USER_ROLE = {
        "investigator": "Следователь",
        "inquirer": "Дознаватель",
        "chief": "Руководитель СО / ОД",
        "admin": "Администратор системы",
    }

    # Ведомственная принадлежность подразделений
    AGENCY_TYPE = {
        "sk_rf": "Следственный комитет РФ",
        "ovd_investigation": "Следствие ОВД / МВД России",
        "ovd_inquiry": "Дознание ОВД / МВД России",
        "fsb": "Органы ФСБ России",
        "fssp": "Дознание ФССП России",
        "mchs": "Дознание ГПН МЧС России",
        "prosecutor": "Органы прокуратуры РФ",
        "court": "Судебная система РФ",
    }

    # Статусы вещественных доказательств
    EVIDENCE_STATUS = {
        "attached": "Приобщено к делу",
        "returned": "Возвращено владельцу",
        "destroyed": "Уничтожено",
        "transferred": "Передано по подследственности",
    }

    # Статусы судебных экспертиз и ведомственных запросов
    EXAM_STATUS = {
        "appointed": "Назначена / направлен запрос",
        "completed": "Получено заключение / ответ",
    }

    # Типы операций в журнале аудита информационной безопасности
    AUDIT_ACTION = {
        "CREATE": "Создание записи",
        "UPDATE": "Изменение записи",
        "DELETE": "Удаление записи",
        "IMPORT_HIGHER_AGENCY_PKG": "Приём пакета из подразделения",
        "PUSH_TO_HIGHER_PG": "Передача данных в вышестоящий орган",
        "GENERATE_CHARACTER_REQUESTS": "Формирование запросов характеристик",
    }

    @classmethod
    def get_ranks_for_role(cls, role: str, agency_type: str = "") -> List[str]:
        """Возвращает перечень специальных званий для комплитера с учётом роли и ведомства."""
        if agency_type in ("fssp", "mchs"):
            return list(INTERNAL_SERVICE_RANKS)
        if role == "inquirer" or agency_type == "ovd_inquiry":
            return list(POLICE_RANKS)
        if role == "investigator" or agency_type in ("sk_rf", "ovd_investigation"):
            return list(JUSTICE_RANKS)
        return list(JUSTICE_RANKS) + list(POLICE_RANKS) + list(INTERNAL_SERVICE_RANKS)

    @classmethod
    def case_status(cls, code: str | None) -> str:
        """Возвращает русское наименование статуса уголовного дела."""
        return cls.CASE_STATUS.get(code or "", code or "—")

    @classmethod
    def material_status(cls, code: str | None) -> str:
        """Возвращает русское наименование статуса материала проверки КУСП."""
        return cls.MATERIAL_STATUS.get(code or "", code or "—")

    @classmethod
    def investigation_form(cls, code: str | None) -> str:
        """Возвращает русское наименование формы предварительного расследования."""
        return cls.INVESTIGATION_FORM.get(code or "", code or "—")

    @classmethod
    def participant_role(cls, code: str | None) -> str:
        """Возвращает русское наименование процессуального статуса участника."""
        return cls.PARTICIPANT_ROLE.get(code or "", code or "—")

    @classmethod
    def decision_type(cls, code: str | None) -> str:
        """Возвращает русское наименование процессуального решения."""
        return cls.DECISION_TYPE.get(code or "", code or "—")

    @classmethod
    def suspension_clause(cls, code: str | None) -> str:
        """Возвращает формулировку пункта ч. 1 ст. 208 УПК РФ."""
        return cls.SUSPENSION_CLAUSE.get(code or "", code or "—")

    @classmethod
    def user_role(cls, code: str | None) -> str:
        """Возвращает русское наименование роли пользователя в системе."""
        return cls.USER_ROLE.get(code or "", code or "—")

    @classmethod
    def agency_type(cls, code: str | None) -> str:
        """Возвращает русское наименование ведомства."""
        return cls.AGENCY_TYPE.get(code or "", code or "—")

    @classmethod
    def evidence_status(cls, code: str | None) -> str:
        """Возвращает русское наименование статуса вещественного доказательства."""
        return cls.EVIDENCE_STATUS.get(code or "", code or "—")

    @classmethod
    def exam_status(cls, code: str | None) -> str:
        """Возвращает русское наименование статуса экспертизы или запроса."""
        return cls.EXAM_STATUS.get(code or "", code or "—")

    @classmethod
    def audit_action(cls, code: str | None) -> str:
        """Возвращает русское наименование операции в журнале аудита."""
        return cls.AUDIT_ACTION.get(code or "", code or "—")
