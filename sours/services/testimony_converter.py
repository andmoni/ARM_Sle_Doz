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

class TestimonyConverter:
    """Морфологический конвертер показаний допрашиваемого из 1-го лица в 3-е лицо (для протокола допроса)."""

    @classmethod
    def convert_to_third_person(cls, text: str, gender: str = "M") -> str:
        """Переводит текст показаний от 1-го лица ('я', 'мой', 'пришёл') в 3-е лицо ('он/она')."""
        if not text or not text.strip():
            return ""

        is_fem = (gender or "M").upper() == "F"
        nom = "она" if is_fem else "он"
        gen_acc = "её" if is_fem else "его"
        dat = "ей" if is_fem else "ему"
        inst = "ей" if is_fem else "им"
        prep = "ней" if is_fem else "нём"
        poss_m = "её" if is_fem else "его"

        replacements = [
            (r"\bЯ\b", nom.capitalize()),
            (r"\bя\b", nom),
            (r"\bМеня\b", gen_acc.capitalize()),
            (r"\bменя\b", gen_acc),
            (r"\bМне\b", dat.capitalize()),
            (r"\bмне\b", dat),
            (r"\bМной\b", inst.capitalize()),
            (r"\bмной\b", inst),
            (r"\bМною\b", inst.capitalize()),
            (r"\bмною\b", inst),
            (r"\bобо мне\b", f"о {prep}"),
            (r"\bОбо мне\b", f"О {prep}"),
            (r"\b(мой|моя|моё|мои|моего|моей|моему|моим|моих|моими)\b", poss_m),
            (r"\b(Мой|Моя|Моё|Мои|Моего|Моей|Моему|Моим|Моих|Моими)\b", poss_m.capitalize()),
            (r"\b([а-яё]{3,})лся\b", r"\1лась" if is_fem else r"\1лся"),
            (r"\b([а-яё]{3,})ла\b", r"\1ла" if is_fem else r"\1л"),
        ]

        result = text
        for pattern, repl in replacements:
            result = re.sub(pattern, repl, result)
        return result
