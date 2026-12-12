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
import shutil
from pathlib import Path
from typing import Dict, Any, Optional
from docx import Document
from docx.shared import Mm, Pt
from docx.enum.section import WD_ORIENT

from sours.core.app_config import AppConfig

SETTINGS_PATH = AppConfig.DATA_DIR / "app_settings.json"

CASE_SUBFOLDERS = [
    "0.процессуальные решения (срок расследования)",
    "0.процессуальные решения (срок расследования)/возобновления",
    "0.процессуальные решения (срок расследования)/иные",
    "0.процессуальные решения (срок расследования)/прекращение",
    "0.процессуальные решения (срок расследования)/приостановки",
    "0.процессуальные решения (срок расследования)/продления",
    "0.процессуальные решения (срок расследования)/соединения",
    "вещественные доказательства",
    "запросы и поручения",
    "изъятия (выемки, обыска)",
    "несовершеннолетний",
    "осмотры предметов (документов)",
    "потерпевшие",
    "преступники",
    "присоединенные дела",
    "свидетели",
    "ходатайства",
    "экспертизы",
]

class SettingsService:
    """Управление глобальными настройками оформления .docx, рабочей папкой, БД и обновлениями."""

    @staticmethod
    def get_user_desktop_dir() -> Path:
        """Определяет путь к Рабочему столу текущего пользователя ОС."""
        home = Path.home()
        for name in ("Desktop", "Рабочий стол"):
            cand = home / name
            if cand.exists():
                return cand
        return home

    @classmethod
    def get_default_settings(cls) -> Dict[str, Any]:
        """Возвращает словарь настроек приложения по умолчанию."""
        default_export = cls.get_user_desktop_dir() / "АРМ_Следователя_Документы"
        return {
            "export_dir": str(default_export),
            "page_size": "A4",
            "orientation": "portrait",
            "margin_left_mm": 30.0,
            "margin_right_mm": 15.0,
            "margin_top_mm": 20.0,
            "margin_bottom_mm": 20.0,
            "font_name": "Times New Roman",
            "font_size_pt": 14,
            "line_spacing": 1.15,
            "first_line_indent_mm": 12.5,
            "pg_host": "127.0.0.1",
            "pg_port": 5432,
            "pg_db": "arm_db",
            "pg_user": "arm_user",
            "pg_password": "arm_pass",
            "inactivity_lock_minutes": AppConfig.INACTIVITY_LOCK_MINUTES,
            "update_source_type": "http",
            "update_source_path": "http://127.0.0",
            "auto_check_updates": True,
        }

    @classmethod
    def load(cls) -> Dict[str, Any]:
        """Загружает сохранённые настройки из JSON или инициализирует их по умолчанию."""
        cfg = cls.get_default_settings()
        if SETTINGS_PATH.exists():
            try:
                saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    cfg.update(saved)
            except Exception:
                pass
        else:
            AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
            SETTINGS_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        return cfg

    @classmethod
    def save(cls, data: Dict[str, Any]) -> None:
        """Сохраняет переданные параметры в файл настроек app_settings.json."""
        AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
        curr = cls.get_default_settings()
        if SETTINGS_PATH.exists():
            try:
                saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    curr.update(saved)
            except Exception:
                pass
        curr.update(data)
        SETTINGS_PATH.write_text(json.dumps(curr, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def reset_defaults(cls) -> Dict[str, Any]:
        """Сбрасывает настройки к значениям по умолчанию."""
        cfg = cls.get_default_settings()
        cls.save(cfg)
        return cfg

    @classmethod
    def get_export_dir(cls) -> Path:
        """Возвращает путь к рабочей папке уголовных дел и документов."""
        raw = cls.load().get("export_dir")
        p = Path(raw) if raw else (cls.get_user_desktop_dir() / "АРМ_Следователя_Документы")
        p.mkdir(parents=True, exist_ok=True)
        return p

    @classmethod
    def get_postgres_url(cls) -> str:
        """Формирует строку подключения SQLAlchemy к серверу PostgreSQL."""
        s = cls.load()
        host = s.get("pg_host", "127.0.0.1")
        port = s.get("pg_port", 5432)
        db = s.get("pg_db", "arm_db")
        user = s.get("pg_user", "arm_user")
        pwd = s.get("pg_password", "arm_pass")
        if not host:
            return AppConfig.DEFAULT_PG_URL
        return f"postgresql+psycopg2://{user}:{pwd}@{host}:{port}/{db}"

    @staticmethod
    def sanitize_folder_name(name: str) -> str:
        """Очищает имя папки или файла от недопустимых символов файловой системы."""
        cleaned = re.sub(r'[\\/:*?"<>|]+', "_", (name or "").strip())
        return cleaned.strip(". ") or "Без_номера"

    @staticmethod
    def get_root_case(case: Any) -> Any:
        """Возвращает корневое (основное) уголовное дело в цепочке соединений по ст. 153 УПК РФ."""
        visited = set()
        curr = case
        while getattr(curr, "parent_case", None) and curr.parent_case.id not in visited:
            visited.add(curr.id)
            curr = curr.parent_case
        return curr

    @classmethod
    def get_case_export_dir(cls, case: Any) -> Path:
        """Возвращает путь к корневой папке уголовного дела."""
        root_case = cls.get_root_case(case)
        safe_num = cls.sanitize_folder_name(root_case.case_number)
        return cls.get_export_dir() / safe_num

    @classmethod
    def ensure_case_tree(cls, case: Any) -> Path:
        """Создаёт полную иерархию подпапок уголовного дела на диске."""
        root_case = cls.get_root_case(case)
        base = cls.get_case_export_dir(root_case)
        base.mkdir(parents=True, exist_ok=True)
        for sub in CASE_SUBFOLDERS:
            (base / sub).mkdir(parents=True, exist_ok=True)
        return base

    @classmethod
    def copy_joined_case_folder(cls, joined_case: Any, main_case: Any) -> Optional[Path]:
        """Копирует папку присоединённого уголовного дела в каталог основного дела."""
        src_dir = cls.get_export_dir() / cls.sanitize_folder_name(joined_case.case_number)
        if not src_dir.exists():
            return None
        main_dir = cls.ensure_case_tree(main_case)
        dst_dir = main_dir / "присоединенные дела" / cls.sanitize_folder_name(joined_case.case_number)
        shutil.copytree(str(src_dir), str(dst_dir), dirs_exist_ok=True)
        return dst_dir

    @classmethod
    def apply_to_docx(cls, doc: Document, is_table_doc: bool = False) -> None:
        """Применяет глобальные настройки страницы, полей и шрифта к документу Word."""
        s = cls.load()
        page_sizes = {
            "A4": (Mm(210), Mm(297)),
            "A5": (Mm(148), Mm(210)),
            "Letter": (Mm(215.9), Mm(279.4)),
        }
        w_mm, h_mm = page_sizes.get(s.get("page_size", "A4"), (Mm(210), Mm(297)))
        is_landscape = s.get("orientation") == "landscape"

        for sec in doc.sections:
            if is_landscape:
                sec.orientation = WD_ORIENT.LANDSCAPE
                sec.page_width, sec.page_height = h_mm, w_mm
            else:
                sec.orientation = WD_ORIENT.PORTRAIT
                sec.page_width, sec.page_height = w_mm, h_mm
            sec.left_margin = Mm(float(s.get("margin_left_mm", 30.0)))
            sec.right_margin = Mm(float(s.get("margin_right_mm", 15.0)))
            sec.top_margin = Mm(float(s.get("margin_top_mm", 20.0)))
            sec.bottom_margin = Mm(float(s.get("margin_bottom_mm", 20.0)))

        font_name = s.get("font_name", "Times New Roman")
        font_size = Pt(int(s.get("font_size_pt", 14)))
        line_sp = float(s.get("line_spacing", 1.15))
        indent_mm = Mm(float(s.get("first_line_indent_mm", 12.5)))

        for p in doc.paragraphs:
            if not is_table_doc and p.alignment is None:
                p.paragraph_format.first_line_indent = indent_mm
            p.paragraph_format.line_spacing = line_sp
            for run in p.runs:
                run.font.name = font_name
                if run.font.size is None:
                    run.font.size = font_size

        for tbl in doc.tables:
            for row in tbl.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        for run in p.runs:
                            run.font.name = font_name
                            if run.font.size is None:
                                run.font.size = Pt(11)
