#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import shutil
from datetime import datetime
from pathlib import Path

from sours.core.app_config import AppConfig
from sours.core.crypto_helper import CryptoHelper
from sours.core.database_manager import DatabaseManager

class BackupService:
    """Сервис создания и восстановления шифрованных резервных копий локальной БД (.armbak, AES-256)."""

    MAGIC = b"ARMBAK01"

    @classmethod
    def create_encrypted_backup(cls, output_path: Path, password: str) -> Path:
        """Создаёт зашифрованный архив локальной БД SQLite (.armbak)."""
        if not AppConfig.LOCAL_DB_PATH.exists():
            raise FileNotFoundError("Файл локальной базы данных arm_local.db не найден.")

        encrypted_blob = CryptoHelper.encrypt_bytes(
            AppConfig.LOCAL_DB_PATH.read_bytes(), password, cls.MAGIC
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(encrypted_blob)
        return output_path

    @classmethod
    def restore_encrypted_backup(cls, backup_path: Path, password: str) -> None:
        """Расшифровывает архив .armbak и восстанавливает локальную базу данных со страховочной копией."""
        decrypted_db = CryptoHelper.decrypt_bytes(
            Path(backup_path).read_bytes(),
            password,
            cls.MAGIC,
            "Неверный пароль архива или повреждённый файл.",
        )
        if not decrypted_db.startswith(b"SQLite format 3"):
            raise ValueError("Расшифрованные данные не являются корректной базой SQLite.")

        db_mgr = DatabaseManager.instance()
        db_mgr.local_engine.dispose()

        if AppConfig.LOCAL_DB_PATH.exists():
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            safety_copy = AppConfig.DATA_DIR / f"arm_local_before_restore_{ts}.db"
            shutil.copy2(str(AppConfig.LOCAL_DB_PATH), str(safety_copy))

        AppConfig.LOCAL_DB_PATH.write_bytes(decrypted_db)
        db_mgr.init_local_db()
