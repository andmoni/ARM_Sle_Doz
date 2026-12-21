#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 14.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import json
import re
import shutil
from pathlib import Path
from typing import Dict, Any
from docx.shared import Mm, Pt
from docx.enum.section import WD_ORIENT

from sours.core.app_config import AppConfig

# Стандартные подкаталоги уголовного дела для хранения сформированных процессуальных документов
CASE_SUBFOLDERS = (
    "постановления",
    "протоколы допросов",
    "запросы и поручения",
    "обвинительное заключение",
)

# Параметры приложения по умолчанию (включая оформление документов, БД и настройки конвертера показаний)
DEFAULT_SETTINGS: Dict[str, Any] = {
    "export_dir": str(getattr(AppConfig, "EXPORTS_DIR", AppConfig.BASE_DIR / "exports")),
    "page_size": "A4",
    "orientation": "portrait",
    "margin_left_mm": 30.0,
    "margin_right_mm": 15.0,
    "margin_top_mm": 20.0,
    "margin_bottom_mm": 20.0,
    "font_name": "Times New Roman",
    "font_size_pt": 14,
    "inactivity_lock_minutes": 15,
    "pg_host": "127.0.0.1",
    "pg_port": 5432,
    "pg_db": "arm_db",
    "pg_user": "arm_user",
    "pg_password": "arm_pass",
    "update_source_type": "http",
    "update_source_path": "",
    "auto_check_updates": True,
    # Настройки конвертера показаний (типографика, даты, подсветка замен, единый шрифт)
    "converter_options": {
        "disambiguate_third_person": True,
        "short_dates": True,
        "remove_newlines": True,
        "remove_tabs": True,
        "space_after_punct": True,
        "no_space_before_punct": True,
        "collapse_spaces": True,
        "use_prefix": True,
        "prefix_text": "о том, что ",
        "use_suffix": False,
        "suffix_text": "",
        "highlight_changes": True,
        "highlight_color": "#FEF08A",
        "normalize_font": True,
        "font_family": "Times New Roman",
        "font_size_pt": 13,
    },
}

class SettingsService:
    """Сервис чтения, сохранения и сброса настроек рабочего места в data/app_settings.json."""

    SETTINGS_FILE = AppConfig.DATA_DIR / "app_settings.json"

    @classmethod
    def load(cls) -> Dict[str, Any]:
        """Загружает настройки из JSON-файла, дополняя отсутствующие ключи значениями по умолчанию."""
        AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
        merged = dict(DEFAULT_SETTINGS)
        merged["converter_options"] = dict(DEFAULT_SETTINGS["converter_options"])

        if cls.SETTINGS_FILE.exists():
            try:
                raw = json.loads(cls.SETTINGS_FILE.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    conv_raw = raw.pop("converter_options", None)
                    merged.update(raw)
                    if isinstance(conv_raw, dict):
                        merged["converter_options"].update(conv_raw)
            except Exception:
                pass
        return merged

    @classmethod
    def save(cls, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Обновляет и сохраняет словарь настроек в файл data/app_settings.json."""
        current = cls.load()
        if "converter_options" in updates and isinstance(updates["converter_options"], dict):
            current["converter_options"].update(updates["converter_options"])
            rest = {k: v for k, v in updates.items() if k != "converter_options"}
            current.update(rest)
        else:
            current.update(updates)
        cls.SETTINGS_FILE.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
        return current

    @classmethod
    def reset_defaults(cls) -> Dict[str, Any]:
        """Сбрасывает настройки к исходным значениям по умолчанию."""
        fresh = dict(DEFAULT_SETTINGS)
        fresh["converter_options"] = dict(DEFAULT_SETTINGS["converter_options"])
        cls.SETTINGS_FILE.write_text(json.dumps(fresh, ensure_ascii=False, indent=2), encoding="utf-8")
        return fresh

    @classmethod
    def get_export_dir(cls) -> Path:
        """Возвращает путь к корневому каталогу сохранения дел и материалов КУСП."""
        fallback = getattr(AppConfig, "EXPORTS_DIR", AppConfig.BASE_DIR / "exports")
        p = Path(cls.load().get("export_dir") or fallback)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @classmethod
    def get_postgres_url(cls) -> str:
        """Формирует строку подключения SQLAlchemy к серверу PostgreSQL."""
        s = cls.load()
        return (
            f"postgresql+psycopg2://{s['pg_user']}:{s['pg_password']}"
            f"@{s['pg_host']}:{int(s['pg_port'])}/{s['pg_db']}"
        )

    @staticmethod
    def sanitize_folder_name(raw_name: str) -> str:
        """Очищает номер дела или ФИО от символов, недопустимых в именах каталогов Windows/Linux."""
        cleaned = re.sub(r'[\\/:*?"<>|]+', "_", (raw_name or "").strip())
        return cleaned.strip(" ._") or "Без_номера"

    @classmethod
    def ensure_case_tree(cls, case) -> Path:
        """Создаёт и возвращает структуру подкаталогов уголовного дела на диске."""
        folder_name = f"УД_{cls.sanitize_folder_name(getattr(case, 'case_number', 'Дело'))}"
        root = cls.get_export_dir() / folder_name
        for sub in CASE_SUBFOLDERS:
            (root / sub).mkdir(parents=True, exist_ok=True)
        return root

    @classmethod
    def apply_to_docx(cls, doc, is_table_doc: bool = False) -> None:
        """Применяет параметры страницы, полей, шрифта и кегля к документу Word (для таблиц кегль уменьшается)."""
        s = cls.load()
        page_size = s.get("page_size", "A4")
        orient = s.get("orientation", "portrait")
        m_left = float(s.get("margin_left_mm", 30.0))
        m_right = float(s.get("margin_right_mm", 15.0))
        m_top = float(s.get("margin_top_mm", 20.0))
        m_bottom = float(s.get("margin_bottom_mm", 20.0))
        font_name = s.get("font_name", "Times New Roman")
        base_size = int(s.get("font_size_pt", 14))
        table_size = max(10, base_size - 2) if is_table_doc else base_size

        # Базовые размеры листа (в мм) для книжной ориентации
        dims = {"A4": (210.0, 297.0), "A5": (148.0, 210.0), "Letter": (215.9, 279.4)}
        w_mm, h_mm = dims.get(page_size, (210.0, 297.0))

        for section in doc.sections:
            if orient == "landscape":
                section.orientation = WD_ORIENT.LANDSCAPE
                section.page_width = Mm(h_mm)
                section.page_height = Mm(w_mm)
            else:
                section.orientation = WD_ORIENT.PORTRAIT
                section.page_width = Mm(w_mm)
                section.page_height = Mm(h_mm)

            section.left_margin = Mm(m_left)
            section.right_margin = Mm(m_right)
            section.top_margin = Mm(m_top)
            section.bottom_margin = Mm(m_bottom)

        # Настройка базового стиля Normal
        normal_style = doc.styles["Normal"]
        normal_style.font.name = font_name
        normal_style.font.size = Pt(base_size)

        # Применение выбранного шрифта и кегля ко всем абзацам и таблицам документа
        for p in doc.paragraphs:
            for r in p.runs:
                r.font.name = font_name
                r.font.size = Pt(base_size)

        for tbl in doc.tables:
            for row in tbl.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        for r in p.runs:
                            r.font.name = font_name
                            r.font.size = Pt(table_size)

    @classmethod
    def copy_joined_case_folder(cls, main_case, joined_case) -> None:
        """Копирует документы из каталога присоединённого УД в подкаталог основного дела (ст. 153 УПК РФ)."""

        src_root = cls.ensure_case_tree(joined_case)
        dst_root = cls.ensure_case_tree(main_case)
        joined_tag = cls.sanitize_folder_name(getattr(joined_case, "case_number", "присоединённое"))
        for sub_dir in src_root.iterdir():
            if not sub_dir.is_dir():
                continue
            target_sub = dst_root / sub_dir.name
            target_sub.mkdir(parents=True, exist_ok=True)
            for f in sub_dir.iterdir():
                if f.is_file():
                    dst_file = target_sub / f"[УД_{joined_tag}]_{f.name}"
                    if not dst_file.exists():
                        shutil.copy2(str(f), str(dst_file))
