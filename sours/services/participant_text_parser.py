#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import re
from datetime import datetime
from typing import Dict, Any

class ParticipantTextParser:
    """Парсер анкетных данных из неструктурированного текста справок ИБД-Ф и Роспаспорта."""

    @classmethod
    def parse_raw_text(cls, raw_text: str) -> Dict[str, Any]:
        """Извлекает ФИО, пол, дату рождения, паспорт, адреса и телефоны из вставленного текста."""
        txt = (raw_text or "").strip()
        if not txt:
            return {}

        res: Dict[str, Any] = {}

        # ФИО (три слова с заглавной буквы подряд)
        m_fio = re.search(r"\b([А-ЯЁ][а-яё\-]+)\s+([А-ЯЁ][а-яё\-]+)\s+([А-ЯЁ][а-яё\-]+)\b", txt)
        if m_fio:
            res["full_name"] = f"{m_fio.group(1)} {m_fio.group(2)} {m_fio.group(3)}"
            patronymic = m_fio.group(3).lower()
            if patronymic.endswith(("вна", "чна", "шна")):
                res["gender"] = "F"
            elif patronymic.endswith(("вич", "мич", "тич")):
                res["gender"] = "M"

        # Дата рождения
        m_bd = re.search(r"(?:д\.?р\.?|рожд\.?|рождения)?\s*(\d{2}\.\d{2}\.\d{4})", txt, re.IGNORECASE)
        if m_bd:
            try:
                res["birth_date"] = datetime.strptime(m_bd.group(1), "%d.%m.%Y").date()
            except ValueError:
                pass

        # Паспорт РФ (серия и номер)
        m_pass = re.search(r"паспорт[:\s№]*(\d{2}\s?\d{2}\s*[№#]?\s*\d{6}[^;\n]*)", txt, re.IGNORECASE)
        if m_pass:
            res["identity_document"] = f"Паспорт гражданина РФ {m_pass.group(1).strip()}"

        # Адрес регистрации
        m_reg = re.search(r"(?:зарегистрирован[а]?|прописан[а]?|адрес регистрации)[:\s]+([^;\n]+)", txt, re.IGNORECASE)
        if m_reg:
            res["registration_address"] = m_reg.group(1).strip(" ,.")

        # Фактический адрес
        m_act = re.search(r"(?:проживает|фактический адрес)[:\s]+([^;\n]+)", txt, re.IGNORECASE)
        if m_act:
            res["actual_address"] = m_act.group(1).strip(" ,.")

        # Телефоны
        phones = re.findall(r"(?:\+7|8)[\s\-\(]?\d{3}[\s\-\)]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}", txt)
        if phones:
            res["mobile_phones"] = ", ".join(dict.fromkeys(p.strip() for p in phones))

        return res
