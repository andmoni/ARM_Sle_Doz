#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import json
import re
from datetime import date
from typing import Dict, Any, List, Tuple, Optional

from sours.core.app_config import AppConfig

UK_RULES_PATH = AppConfig.DATA_DIR / "uk_categories.json"

SEVERITY_LABELS = {
    "small": "Небольшой тяжести (до 3 лет)",
    "medium": "Средней тяжести (до 5 / 10 лет)",
    "grave": "Тяжкое (до 10 / 15 лет)",
    "especially_grave": "Особо тяжкое (свыше 10 / 15 лет)",
}

AGENCY_LABELS = {
    "sk_rf": "Следственный комитет РФ (ст. 151 ч. 2 п. 1 УПК РФ)",
    "ovd_investigation": "Следствие ОВД / МВД (ст. 151 ч. 2 п. 3 УПК РФ)",
    "ovd_inquiry": "Дознание ОВД / МВД (ст. 151 ч. 3 п. 1 УПК РФ)",
    "fsb": "Органы ФСБ России (ст. 151 ч. 2 п. 2 УПК РФ)",
    "fssp": "Дознание ФССП России (ст. 151 ч. 3 п. 4 УПК РФ)",
    "mchs": "Дознание ГПН МЧС России (ст. 151 ч. 3 п. 6 УПК РФ)",
}

DEFAULT_UK_RULES: Dict[str, Dict[str, str]] = {
    "105:1": {"severity": "especially_grave", "agency": "sk_rf", "title": "Убийство"},
    "105:2": {"severity": "especially_grave", "agency": "sk_rf", "title": "Убийство при отягчающих обстоятельствах"},
    "109:1": {"severity": "small", "agency": "sk_rf", "title": "Причинение смерти по неосторожности"},
    "111:1": {"severity": "grave", "agency": "ovd_investigation", "title": "Умышленное причинение тяжкого вреда здоровью"},
    "111:4": {"severity": "especially_grave", "agency": "sk_rf", "title": "Умышленное причинение тяжкого вреда, повлекшее смерть"},
    "112:1": {"severity": "small", "agency": "ovd_inquiry", "title": "Умышленное причинение средней тяжести вреда здоровью"},
    "115:1": {"severity": "small", "agency": "ovd_inquiry", "title": "Умышленное причинение лёгкого вреда здоровью"},
    "119:1": {"severity": "small", "agency": "ovd_inquiry", "title": "Угроза убийством или причинением тяжкого вреда здоровью"},
    "131:1": {"severity": "grave", "agency": "sk_rf", "title": "Изнасилование"},
    "157:1": {"severity": "small", "agency": "fssp", "title": "Неуплата средств на содержание детей или нетрудоспособных родителей"},
    "158:1": {"severity": "small", "agency": "ovd_inquiry", "title": "Кража"},
    "158:2": {"severity": "medium", "agency": "ovd_investigation", "title": "Кража с причинением значительного ущерба / группой лиц"},
    "158:3": {"severity": "grave", "agency": "ovd_investigation", "title": "Кража с незаконным проникновением в жилище / с банковского счёта"},
    "158:4": {"severity": "grave", "agency": "ovd_investigation", "title": "Кража в особо крупном размере / организованной группой"},
    "159:1": {"severity": "small", "agency": "ovd_inquiry", "title": "Мошенничество"},
    "159:2": {"severity": "medium", "agency": "ovd_investigation", "title": "Мошенничество с причинением значительного ущерба"},
    "159:3": {"severity": "grave", "agency": "ovd_investigation", "title": "Мошенничество в крупном размере / с использованием служебного положения"},
    "159:4": {"severity": "grave", "agency": "ovd_investigation", "title": "Мошенничество в особо крупном размере / организованной группой"},
    "161:1": {"severity": "medium", "agency": "ovd_inquiry", "title": "Грабёж"},
    "161:2": {"severity": "grave", "agency": "ovd_investigation", "title": "Грабёж с применением насилия / с проникновением / в крупном размере"},
    "162:1": {"severity": "grave", "agency": "ovd_investigation", "title": "Разбой"},
    "162:2": {"severity": "grave", "agency": "ovd_investigation", "title": "Разбой группой лиц / с применением оружия"},
    "166:1": {"severity": "medium", "agency": "ovd_inquiry", "title": "Неправомерное завладение автомобилем (угон)"},
    "167:2": {"severity": "medium", "agency": "mchs", "title": "Умышленное уничтожение или повреждение имущества путём поджога"},
    "219:1": {"severity": "small", "agency": "mchs", "title": "Нарушение требований пожарной безопасности"},
    "228:1": {"severity": "small", "agency": "ovd_inquiry", "title": "Незаконное хранение наркотических средств в значительном размере"},
    "228:2": {"severity": "grave", "agency": "ovd_investigation", "title": "Незаконное хранение наркотических средств в крупном размере"},
    "228.1:1": {"severity": "grave", "agency": "ovd_investigation", "title": "Незаконный сбыт наркотических средств"},
    "228.1:4": {"severity": "especially_grave", "agency": "ovd_investigation", "title": "Незаконный сбыт наркотических средств в крупном размере"},
    "264:1": {"severity": "small", "agency": "ovd_investigation", "title": "Нарушение ПДД, повлекшее причинение тяжкого вреда здоровью"},
    "264:3": {"severity": "medium", "agency": "ovd_investigation", "title": "Нарушение ПДД, повлекшее по неосторожности смерть человека"},
    "264.1:1": {"severity": "small", "agency": "ovd_inquiry", "title": "Управление транспортом в состоянии опьянения лицом, подвергнутым наказанию"},
    "285:1": {"severity": "medium", "agency": "sk_rf", "title": "Злоупотребление должностными полномочиями"},
    "290:1": {"severity": "small", "agency": "sk_rf", "title": "Получение взятки"},
    "318:1": {"severity": "medium", "agency": "sk_rf", "title": "Применение насилия в отношении представителя власти"},
    "327:1": {"severity": "small", "agency": "ovd_inquiry", "title": "Подделка официального документа"},
}

class UkJurisdictionService:
    """Справочник Особенной части УК РФ с 7-значным кодированием (СССССЧЧ) и проверкой подследственности."""

    @staticmethod
    def encode_uk_code(article: Any, part: Any = "0") -> int:
        """Кодирует статью и часть УК РФ в 7-значное целое число формата СССССЧЧ."""
        art_s = str(article or "").strip()
        m_a = re.match(r"^(\d{1,3})(?:\.(\d{1,2}))?$", art_s)
        if not m_a:
            return 0
        main_a = int(m_a.group(1))
        sub_a = int(m_a.group(2) or 0)
        art_block = main_a * 100 + sub_a

        part_s = str(part or "0").strip()
        m_p = re.match(r"^(\d)(?:\.(\d))?$", part_s)
        if m_p:
            main_p = int(m_p.group(1))
            sub_p = int(m_p.group(2) or 0)
            part_block = main_p * 10 + sub_p
        else:
            part_block = 0

        return art_block * 100 + part_block

    @staticmethod
    def decode_uk_code(uk_code: Optional[int]) -> Tuple[str, str]:
        """Декодирует 7-значный код СССССЧЧ обратно в пару ('статья', 'часть')."""
        if not uk_code or uk_code <= 0:
            return "158", "1"
        art_block = uk_code // 100
        part_block = uk_code % 100
        main_a = art_block // 100
        sub_a = art_block % 100
        art_str = f"{main_a}.{sub_a}" if sub_a > 0 else str(main_a)

        main_p = part_block // 10
        sub_p = part_block % 10
        if main_p == 0:
            part_str = "0"
        elif sub_p > 0:
            part_str = f"{main_p}.{sub_p}"
        else:
            part_str = str(main_p)
        return art_str, part_str

    @classmethod
    def format_qualification(cls, uk_code: Optional[int], points: Optional[str] = None) -> str:
        """Формирует процессуальную строку квалификации (напр., 'п. «в» ч. 2 ст. 158 УК РФ')."""
        if not uk_code:
            return "—"
        art, part = cls.decode_uk_code(uk_code)
        chunks = []
        pts = (points or "").strip()
        if pts:
            formatted_pts = ", ".join(f"«{p.strip()}»" for p in re.split(r"[,;]+", pts) if p.strip())
            prefix = "пп." if "," in formatted_pts else "п."
            chunks.append(f"{prefix} {formatted_pts}")
        if part and part != "0":
            chunks.append(f"ч. {part}")
        chunks.append(f"ст. {art} УК РФ")
        return " ".join(chunks)

    @classmethod
    def load_rules(cls) -> Dict[str, Dict[str, str]]:
        """Загружает справочник статей УК РФ из data/uk_categories.json или инициализирует его."""
        rules = dict(DEFAULT_UK_RULES)
        if UK_RULES_PATH.exists():
            try:
                loaded = json.loads(UK_RULES_PATH.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    rules.update(loaded)
            except Exception:
                pass
        else:
            AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
            UK_RULES_PATH.write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8")
        return rules

    @classmethod
    def save_rules(cls, rules: Dict[str, Dict[str, str]]) -> None:
        """Сохраняет обновлённый справочник статей УК РФ в data/uk_categories.json."""
        AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
        UK_RULES_PATH.write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def get_rule_by_code(cls, uk_code: Optional[int]) -> Dict[str, str]:
        """Возвращает карточку статьи/части УК РФ (тяжесть, ведомство, название) по 7-значному коду."""
        art, part = cls.decode_uk_code(uk_code)
        rules = cls.load_rules()
        info = rules.get(f"{art}:{part}") or rules.get(f"{art}:1") or {
            "severity": "medium",
            "agency": "ovd_investigation",
            "title": f"Преступление, предусмотренное ст. {art} УК РФ",
        }
        res = dict(info)
        res["article"] = art
        res["part"] = part
        return res

    @classmethod
    def get_articles_for_agency(cls, user_agency: str, show_all: bool = False) -> List[Dict[str, str]]:
        """Возвращает список статей УК РФ, отфильтрованный по подследственности ведомства сотрудника."""
        rules = cls.load_rules()
        items: List[Dict[str, str]] = []
        for key, info in rules.items():
            art, part = (key.split(":", 1) + ["0"])[:2]
            ag = info.get("agency", "ovd_investigation")
            if not show_all and user_agency and ag != user_agency:
                continue
            items.append({
                "key": key,
                "article": art,
                "part": part,
                "code": cls.encode_uk_code(art, part),
                "severity": info.get("severity", "medium"),
                "agency": ag,
                "title": info.get("title", ""),
            })
        items.sort(key=lambda x: x["code"])
        return items

    @classmethod
    def validate_initiation_jurisdiction(
        cls,
        user_agency: str,
        uk_code: int,
        uk_points: Optional[str],
        participants: List[Any],
        allow_inquirer_override: bool = False,
    ) -> Tuple[bool, str, bool]:
        """Проверяет подследственность при возбуждении УД (ст. 151, 157 УПК РФ)."""
        rule = cls.get_rule_by_code(uk_code)
        target_agency = rule.get("agency", "ovd_investigation")

        has_minor_suspect = False
        for p in participants:
            if getattr(p, "is_deleted", False):
                continue
            if getattr(p, "role_type", "") in ("suspect", "accused") and getattr(p, "birth_date", None):
                bd = p.birth_date
                today = date.today()
                age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
                if age < 18:
                    has_minor_suspect = True
                    break

        if has_minor_suspect and user_agency == "ovd_inquiry":
            target_agency = "ovd_investigation"

        if user_agency == target_agency:
            return True, "OK", False

        target_name = AGENCY_LABELS.get(target_agency, target_agency)
        if allow_inquirer_override and user_agency == "ovd_inquiry":
            return (
                True,
                f"Внимание: состав относится к подследственности органа «{target_name}».\n"
                "Дело возбуждается в порядке ст. 157 УПК РФ с обязательной передачей по подследственности в течение 10 суток.",
                True,
            )

        return (
            False,
            f"Нарушение правил подследственности (ст. 151 УПК РФ): данное преступление подследственно органу «{target_name}».",
            False,
        )
