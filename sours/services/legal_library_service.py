#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import shutil
import zipfile
from pathlib import Path
from typing import List, Dict

from sours.core.app_config import AppConfig

LIBRARY_SECTIONS = [
    "1. Кодексы РФ",
    "2. Федеральные законы и приказы",
    "3. Постановления Пленума ВС РФ",
    "4. Обзоры судебной и следственной практики",
    "5. Методические рекомендации",
    "6. Образцы формулировок обвинения",
]

class LegalLibraryService:
    """Управление встроенной правовой библиотекой, текстовым поиском и пакетами обновления (.armlib)."""

    @classmethod
    def ensure_library_structure(cls) -> None:
        """Создаёт 6 стандартных разделов правовой библиотеки и базовые памятки."""
        AppConfig.LEGAL_LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
        for sec in LIBRARY_SECTIONS:
            (AppConfig.LEGAL_LIBRARY_DIR / sec).mkdir(parents=True, exist_ok=True)

        readme_f = AppConfig.LEGAL_LIBRARY_DIR / "1. Кодексы РФ" / "Памятка_по_срокам_УПК_РФ.txt"
        if not readme_f.exists():
            readme_f.write_text(
                "ОСНОВНЫЕ ПРОЦЕССУАЛЬНЫЕ СРОКИ УПК РФ:\n"
                "• Проверка сообщения о преступлении (ст. 144 УПК РФ): 3 суток (продление до 10 и 30 суток).\n"
                "• Предварительное следствие (ст. 162 УПК РФ): 2 месяца.\n"
                "• Дознание (ст. 223 УПК РФ): 30 суток (в сокращённой форме по ст. 226.6 УПК РФ — 15 суток).\n"
                "• Подача ходатайства о продлении стражи в суд (ч. 8 ст. 109 УПК РФ): не позднее чем за 7 суток.\n",
                encoding="utf-8",
            )

    @classmethod
    def search_documents(cls, query: str = "", section: str = "all") -> List[Dict[str, str]]:
        """Выполняет поиск документов по названию и содержимому в правовой библиотеке."""
        cls.ensure_library_structure()
        q = (query or "").strip().lower()
        root = AppConfig.LEGAL_LIBRARY_DIR if section == "all" else (AppConfig.LEGAL_LIBRARY_DIR / section)
        if not root.exists():
            return []

        results: List[Dict[str, str]] = []
        for f in sorted(root.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in (".txt", ".md", ".docx"):
                continue
            rel_sec = f.parent.relative_to(AppConfig.LEGAL_LIBRARY_DIR).as_posix()
            text_preview = ""
            if f.suffix.lower() in (".txt", ".md"):
                text_preview = f.read_text(encoding="utf-8", errors="ignore")
            if q and q not in f.stem.lower() and q not in text_preview.lower():
                continue
            results.append({
                "title": f.stem,
                "section": rel_sec,
                "path": str(f),
                "ext": f.suffix.lower(),
            })
        return results

    @classmethod
    def import_armlib_package(cls, pkg_path: Path) -> int:
        """Импортирует пакет обновления правовой библиотеки (.armlib / .zip)."""
        cls.ensure_library_structure()
        count = 0
        with zipfile.ZipFile(pkg_path, "r") as zf:
            for member in zf.infolist():
                if member.is_dir():
                    continue
                target = (AppConfig.LEGAL_LIBRARY_DIR / member.filename).resolve()
                if not str(target).startswith(str(AppConfig.LEGAL_LIBRARY_DIR.resolve())):
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as sf, open(target, "wb") as df:
                    shutil.copyfileobj(sf, df)
                count += 1
        return count

