#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 10.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from typing import Optional

CASE_STATUS_RU = {
    "in_progress": "В производстве",
    "suspended": "Приостановлено (ст. 208 УПК РФ)",
    "completed": "Окончено расследованием",
    "joined": "Соединено (ст. 153 УПК РФ)",
    "transferred": "Передано по подследственности",
}

INVESTIGATION_FORM_RU = {
    "preliminary_investigation": "Предварительное следствие",
    "inquiry": "Дознание",
    "short_inquiry": "Дознание в сокращённой форме",
}

MATERIAL_STATUS_RU = {
    "in_check": "На проверке (до 3 сут.)",
    "extended_10": "Срок продлён до 10 суток",
    "extended_30": "Срок продлён до 30 суток",
    "refused": "Отказано в возбуждении УД",
    "case_initiated": "Возбуждено уголовное дело",
    "transferred": "Передано по подследственности",
}

DECISION_TYPE_RU = {
    "extend": "Продление срока предварительного следствия",
    "extend_inquiry": "Продление срока дознания",
    "suspend": "Приостановление производства по делу",
    "resume": "Возобновление производства по делу",
    "return_additional": "Возвращение на дополнительное расследование",
    "join": "Соединение уголовных дел",
    "transfer": "Передача по подследственности",
    "send_to_court": "Направление дела прокурору / в суд",
    "send_to_prosecutor": "Направление дела прокурору",
    "terminate": "Прекращение уголовного дела",
    "extend_10": "Продление проверки до 10 суток",
    "extend_30": "Продление проверки до 30 суток",
    "cancel_refusal": "Отмена постановления об отказе в ВУД (доп. проверка)",
    "refuse": "Отказ в возбуждении уголовного дела",
    "reassigned": "Передача материала другому сотруднику",
    "initiate_case": "Возбуждение уголовного дела",
}

PARTICIPANT_ROLE_RU = {
    "suspect": "Подозреваемый",
    "accused": "Обвиняемый",
    "victim": "Потерпевший",
    "witness": "Свидетель",
    "lawyer": "Защитник (адвокат)",
    "specialist": "Специалист",
    "attestor": "Понятой",
    "applicant": "Заявитель",
    "eyewitness": "Очевидец",
}

EXAM_STATUS_RU = {
    "appointed": "Назначена",
    "sent": "Направлена в экспертное учреждение",
    "completed": "Заключение получено",
}

EVIDENCE_STATUS_RU = {
    "attached": "Приобщено к делу",
    "returned": "Возвращено владельцу",
    "destroyed": "Уничтожено",
    "transferred": "Передано",
}

USER_ROLE_RU = {
    "investigator": "Следователь",
    "inquirer": "Дознаватель",
    "chief": "Руководитель СО / ОД",
    "admin": "Администратор",
}

AGENCY_TYPE_RU = {
    "ovd_investigation": "Следствие ОВД (МВД)",
    "ovd_inquiry": "Дознание ОВД (МВД)",
    "sk_rf": "Следственный комитет РФ",
    "fsb": "ФСБ России",
    "fssp": "ФССП России",
    "mchs": "МЧС России (ГПН)",
    "prosecutor": "Прокуратура РФ",
    "court": "Судебная система РФ",
}
AUDIT_ACTION_RU = {
    "CREATE": "Создание записи",
    "UPDATE": "Изменение данных",
    "DELETE": "Удаление записи",
    "IMPORT_HIGHER_AGENCY_PKG": "Приём пакета от подразделения",
    "PUSH_TO_HIGHER_PG": "Передача данных в вышестоящий орган",
    "GENERATE_CHARACTER_REQUESTS": "Формирование запросов характеристик",
}

SUSPENSION_CLAUSE_RU = {
    "1": "п. 1 ч. 1 ст. 208 УПК РФ (не установлено лицо)",
    "2": "п. 2 ч. 1 ст. 208 УПК РФ (скрылся от следствия)",
    "3": "п. 3 ч. 1 ст. 208 УПК РФ (местонахождение известно)",
    "3.1": "п. 3.1 ч. 1 ст. 208 УПК РФ (призыв / контракт ВС РФ)",
    "4": "п. 4 ч. 1 ст. 208 УПК РФ (тяжкое заболевание)",
}

class LabelsRu:
    """Единый справочник локализации системных кодов БД в официальные русскоязычные наименования.

    Исключает попадание внутренних идентификаторов (напр., 'in_progress', 'accused', 'extend_10')
    в таблицы, информационные баннеры и диалоговые окна графического интерфейса.
    """

    @staticmethod
    def case_status(code: Optional[str]) -> str:
        """Возвращает русскоязычное наименование статуса уголовного дела."""
        return CASE_STATUS_RU.get(code or "", code or "—")

    @staticmethod
    def investigation_form(code: Optional[str]) -> str:
        """Возвращает русскоязычное наименование формы предварительного расследования."""
        return INVESTIGATION_FORM_RU.get(code or "", code or "—")

    @staticmethod
    def material_status(code: Optional[str]) -> str:
        """Возвращает русскоязычное наименование состояния материала проверки КУСП."""
        return MATERIAL_STATUS_RU.get(code or "", code or "—")

    @staticmethod
    def decision_type(code: Optional[str]) -> str:
        """Возвращает русскоязычное наименование принятого процессуального решения."""
        return DECISION_TYPE_RU.get(code or "", code or "—")

    @staticmethod
    def participant_role(code: Optional[str]) -> str:
        """Возвращает процессуальный статус участника уголовного судопроизводства на русском языке."""
        return PARTICIPANT_ROLE_RU.get(code or "", code or "—")

    @staticmethod
    def exam_status(code: Optional[str]) -> str:
        """Возвращает русскоязычное наименование стадии производства судебной экспертизы или запроса."""
        return EXAM_STATUS_RU.get(code or "", code or "—")

    @staticmethod
    def evidence_status(code: Optional[str]) -> str:
        """Возвращает русскоязычное наименование процессуального статуса вещественного доказательства."""
        return EVIDENCE_STATUS_RU.get(code or "", code or "—")

    @staticmethod
    def user_role(code: Optional[str]) -> str:
        """Возвращает русскоязычное наименование должностной роли пользователя в системе."""
        return USER_ROLE_RU.get(code or "", code or "—")

    @staticmethod
    def agency_type(code: Optional[str]) -> str:
        """Возвращает русскоязычное наименование ведомственной принадлежности органа."""
        return AGENCY_TYPE_RU.get(code or "", code or "—")

    @staticmethod
    def audit_action(code: Optional[str]) -> str:
        """Возвращает русскоязычное описание операции для журнала аудита безопасности."""
        return AUDIT_ACTION_RU.get(code or "", code or "—")

    @staticmethod
    def suspension_clause(code: Optional[str]) -> str:
        """Возвращает полную формулировку основания приостановления по ч. 1 ст. 208 УПК РФ."""
        return SUSPENSION_CLAUSE_RU.get(code or "", code or "—")
