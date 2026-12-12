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
from datetime import datetime
from pathlib import Path
from typing import Tuple

from sours.core.app_config import AppConfig

class TemplatePackService:
    """Сервис экспорта и импорта пакетов шаблонов процессуальных документов (.zip)."""

    @classmethod
    def export_templates_zip(cls, output_zip: Path) -> Tuple[Path, int]:
        """Упаковывает все шаблоны .docx из каталога templates/ в ZIP-архив."""
        AppConfig.TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
        output_zip.parent.mkdir(parents=True, exist_ok=True)

        count = 0
        with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(AppConfig.TEMPLATES_DIR.rglob("*.docx")):
                if f.is_file():
                    rel = f.relative_to(AppConfig.TEMPLATES_DIR).as_posix()
                    zf.write(f, arcname=rel)
                    count += 1
        return output_zip, count

    @classmethod
    def import_templates_zip(cls, archive_path: Path, backup_existing: bool = True) -> int:
        """Импортирует шаблоны .docx из ZIP-архива с созданием резервной копии текущих шаблонов."""
        src = Path(archive_path)
        if not src.exists():
            raise FileNotFoundError(f"Файл архива не найден: {src}")

        AppConfig.TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
        if backup_existing and any(AppConfig.TEMPLATES_DIR.rglob("*.docx")):
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            bkp_dir = AppConfig.DATA_DIR / f"templates_backup_{ts}"
            shutil.copytree(str(AppConfig.TEMPLATES_DIR), str(bkp_dir), dirs_exist_ok=True)

        imported = 0
        with zipfile.ZipFile(src, "r") as zf:
            for member in zf.infolist():
                if member.is_dir() or not member.filename.lower().endswith(".docx"):
                    continue
                target_path = (AppConfig.TEMPLATES_DIR / member.filename).resolve()
                if not str(target_path).startswith(str(AppConfig.TEMPLATES_DIR.resolve())):
                    continue
                target_path.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src_f, open(target_path, "wb") as dst_f:
                    shutil.copyfileobj(src_f, dst_f)
                imported += 1
        return imported

