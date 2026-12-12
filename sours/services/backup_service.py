#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import base64
import os
import shutil
from datetime import datetime
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from sours.core.app_config import AppConfig
from sours.core.database_manager import DatabaseManager

class BackupService:
    """Сервис создания и восстановления шифрованных резервных копий локальной БД (.armbak, AES-256)."""

    @staticmethod
    def _derive_key(password: str, salt: bytes) -> Fernet:
        """Вырабатывает ключ AES-256 (Fernet) из пароля и соли."""
        kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200_000)
        return Fernet(base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8"))))

    @classmethod
    def create_encrypted_backup(cls, output_path: Path, password: str) -> Path:
        """Создаёт зашифрованный архив локальной БД SQLite (.armbak)."""
        if not AppConfig.LOCAL_DB_PATH.exists():
            raise FileNotFoundError("Файл локальной базы данных arm_local.db не найден.")

        raw_db = AppConfig.LOCAL_DB_PATH.read_bytes()
        salt = os.urandom(16)
        cipher = cls._derive_key(password, salt)
        encrypted = cipher.encrypt(raw_db)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"ARMBAK01" + salt + encrypted)
        return output_path

    @classmethod
    def restore_encrypted_backup(cls, backup_path: Path, password: str) -> None:
        """Расшифровывает архив .armbak и восстанавливает локальную базу данных со страховочной копией."""
        blob = Path(backup_path).read_bytes()
        if not blob.startswith(b"ARMBAK01") or len(blob) < 25:
            raise ValueError("Некорректный формат файла резервной копии (.armbak).")

        salt = blob[8:24]
        cipher = cls._derive_key(password, salt)
        try:
            decrypted_db = cipher.decrypt(blob[24:])
        except Exception as exc:
            raise ValueError("Неверный пароль архива или повреждённый файл.") from exc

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
