#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

from sours.core.app_config import AppConfig
from sours.core.settings_service import CASE_SUBFOLDERS

STARTER_TEMPLATES = {
    "0.процессуальные решения (срок расследования)/Постановление_о_возбуждении_УД.docx": (
        "ПОСТАНОВЛЕНИЕ\nо возбуждении уголовного дела и принятии его к производству",
        "{{ initiation_place }}\t\t{{ initiation_date }}\n\n"
        "{{ investigator_position }} {{ department_name }} {{ investigator_rank }} {{ investigator_fio }}, "
        "рассмотрев сообщение о преступлении КУСП № {{ kusp_number }}, установил:\n{{ short_summary }}\n\n"
        "ПОСТАНОВИЛ:\n1. Возбудить уголовное дело № {{ case_number }} по признакам преступления, "
        "предусмотренного {{ uk_qualification }}.\n2. Уголовное дело принять к своему производству.",
    ),
    "потерпевшие/Постановление_о_признании_потерпевшим.docx": (
        "ПОСТАНОВЛЕНИЕ\nо признании потерпевшим",
        "{{ initiation_place }}\t\t{{ current_date }}\n\n"
        "{{ investigator_position }} {{ investigator_fio }} по уголовному делу № {{ case_number }}, "
        "руководствуясь ст. 42 УПК РФ, ПОСТАНОВИЛ:\n"
        "Признать {{ participant_full_name }} ({{ participant_birth_date }} г.р.) потерпевшим по уголовному делу № {{ case_number }}.",
    ),
    "свидетели/Протокол_допроса_свидетеля.docx": (
        "ПРОТОКОЛ\nдопроса свидетеля",
        "{{ initiation_place }}\t\t{{ current_date }}\n\n"
        "Допрос начат в ___ ч. ___ мин. Допрос окончен в ___ ч. ___ мин.\n"
        "{{ investigator_position }} {{ investigator_fio }} допросил в качестве свидетеля:\n"
        "1. Фамилия, имя, отчество: {{ participant_full_name }}\n"
        "2. Дата рождения: {{ participant_birth_date }}\n"
        "3. Адрес: {{ participant_address }}\n"
        "4. Паспорт: {{ participant_passport }}\n\nПо существу дела свидетель показал следующее:\n",
    ),
    "преступники/Протокол_допроса_подозреваемого.docx": (
        "ПРОТОКОЛ\nдопроса подозреваемого",
        "{{ initiation_place }}\t\t{{ current_date }}\n\n"
        "{{ investigator_position }} {{ investigator_fio }} с участием защитника __________________ "
        "допросил в качестве подозреваемого:\n"
        "1. Фамилия, имя, отчество: {{ participant_full_name }}\n"
        "2. Дата рождения: {{ participant_birth_date }}\n"
        "3. Адрес: {{ participant_address }}\n"
        "4. Паспорт: {{ participant_passport }}\n\nПо существу подозрения показал следующее:\n",
    ),
}

class TemplateInitializer:
    """Создаёт стартовую структуру каталогов и базовые шаблоны процессуальных документов .docx."""

    @classmethod
    def ensure_default_templates(cls) -> None:
        """Инициализирует папки и базовые шаблоны .docx при первом запуске приложения."""
        AppConfig.TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
        for sub in CASE_SUBFOLDERS:
            (AppConfig.TEMPLATES_DIR / sub).mkdir(parents=True, exist_ok=True)

        for rel_path, (title, body) in STARTER_TEMPLATES.items():
            f_path = AppConfig.TEMPLATES_DIR / rel_path
            if f_path.exists():
                continue
            f_path.parent.mkdir(parents=True, exist_ok=True)
            doc = Document()
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run(title).bold = True
            doc.add_paragraph(body)
            doc.save(str(f_path))
