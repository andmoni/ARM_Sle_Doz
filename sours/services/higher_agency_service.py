#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import base64
import hashlib
import json
import os
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Any, List, Tuple
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.core.database_manager import SYNC_MODELS, DatabaseManager
from sours.models.user import User

class HigherAgencySyncService:
    """Пересылка базы дел, материалов КУСП и вещдоков подразделения в вышестоящий орган."""

    @staticmethod
    def _derive_fernet(password: str, salt: bytes) -> Fernet:
        """Вырабатывает криптографический ключ AES-256 (Fernet) из пароля и соли."""
        kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200_000)
        return Fernet(base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8"))))

    @staticmethod
    def _serialize_record(obj: Any) -> Dict[str, Any]:
        """Преобразует ORM-объект в JSON-совместимый словарь атрибутов."""
        mapper = inspect(obj.__class__)
        row = {}
        for col in mapper.column_attrs:
            key = col.key
            if key == "password_hash":
                row[key] = "EXTERNAL_LOCKED"
                continue
            val = getattr(obj, key, None)
            if isinstance(val, datetime):
                row[key] = {"__type__": "datetime", "val": val.isoformat()}
            elif isinstance(val, date):
                row[key] = {"__type__": "date", "val": val.isoformat()}
            else:
                row[key] = val
        return row

    @staticmethod
    def _deserialize_record(row: Dict[str, Any]) -> Dict[str, Any]:
        """Восстанавливает типизированные значения (date / datetime) из словаря."""
        res = {}
        for k, v in row.items():
            if isinstance(v, dict) and "__type__" in v:
                if v["__type__"] == "datetime":
                    res[k] = datetime.fromisoformat(v["val"])
                elif v["__type__"] == "date":
                    res[k] = date.fromisoformat(v["val"])
            else:
                res[k] = v
        return res

    @classmethod
    def export_encrypted_package(
        cls,
        session: Session,
        current_user: User,
        output_path: Path,
        password: str,
    ) -> Tuple[Path, Dict[str, int]]:
        """Формирует зашифрованный пакет (.armpkg, AES-256) для отправки в вышестоящий орган."""
        emp = current_user.employee
        dept = emp.department if emp else None
        tables_dump: Dict[str, List[Dict[str, Any]]] = {}
        stats_counts: Dict[str, int] = {}

        for model in SYNC_MODELS:
            t_name = model.__tablename__
            rows = session.query(model).all()
            tables_dump[t_name] = [cls._serialize_record(r) for r in rows]
            stats_counts[t_name] = len(rows)

        raw_json = json.dumps(tables_dump, ensure_ascii=False).encode("utf-8")
        digest = hashlib.sha256(raw_json).hexdigest()

        envelope = {
            "format": "ARM_HIGHER_AGENCY_PKG_V1",
            "created_at": datetime.utcnow().isoformat(),
            "sender_department_id": dept.id if dept else None,
            "sender_department_name": dept.name if dept else "Подразделение",
            "sender_user": emp.full_name if emp else current_user.login,
            "sha256": digest,
            "tables": tables_dump,
        }

        salt = os.urandom(16)
        fernet = cls._derive_fernet(password, salt)
        encrypted_blob = fernet.encrypt(json.dumps(envelope, ensure_ascii=False).encode("utf-8"))

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(b"ARMPKG01" + salt + encrypted_blob)

        return output_path, stats_counts

    @classmethod
    def import_encrypted_package(
        cls,
        session: Session,
        current_user: User,
        package_path: Path,
        password: str,
    ) -> Tuple[Dict[str, Any], Dict[str, int]]:
        """Расшифровывает и загружает пакет (.armpkg) из подразделения в базу вышестоящего органа."""
        raw_bytes = Path(package_path).read_bytes()
        if not raw_bytes.startswith(b"ARMPKG01") or not (len(raw_bytes) >= 25):
            raise ValueError("Неверный формат файла пакета (.armpkg).")

        salt = raw_bytes[8:24]
        fernet = cls._derive_fernet(password, salt)
        try:
            decrypted_json = fernet.decrypt(raw_bytes[24:]).decode("utf-8")
        except Exception as exc:
            raise ValueError("Неверный пароль или повреждён зашифрованный пакет.") from exc

        envelope = json.loads(decrypted_json)
        tables_dump = envelope.get("tables") or {}
        expected_hash = envelope.get("sha256")
        actual_hash = hashlib.sha256(json.dumps(tables_dump, ensure_ascii=False).encode("utf-8")).hexdigest()
        if expected_hash and actual_hash != expected_hash:
            raise ValueError("Контрольная сумма SHA-256 пакета не совпадает — данные повреждены.")

        imported_counts: Dict[str, int] = {}
        for model in SYNC_MODELS:
            t_name = model.__tablename__
            rows = tables_dump.get(t_name) or []
            count = 0
            for raw_row in rows:
                data = cls._deserialize_record(raw_row)
                obj_id = data.get("id")
                existing = session.query(model).filter(model.id == obj_id).first() if obj_id else None
                if existing:
                    for k, v in data.items():
                        if k == "id" or (k == "password_hash" and v == "EXTERNAL_LOCKED"):
                            continue
                        setattr(existing, k, v)
                else:
                    session.add(model(**data))
                count += 1
            imported_counts[t_name] = count

        session.flush()
        AuditLogger.log_action(
            session,
            action="IMPORT_HIGHER_AGENCY_PKG",
            employee_id=current_user.employee_id,
            entity_type="higher_agency_pkg",
            entity_id=envelope.get("sender_department_id") or "pkg",
            details=f"Принят пакет из «{envelope.get('sender_department_name')}» (записей: {sum(imported_counts.values())})",
        )
        session.commit()
        return {
            "sender_department_name": envelope.get("sender_department_name", "Подразделение"),
            "sender_user": envelope.get("sender_user", ""),
            "created_at": envelope.get("created_at", ""),
        }, imported_counts

    @classmethod
    def push_to_postgres_server(cls, source_session: Session, current_user: User, pg_url: str) -> Dict[str, int]:
        """Передаёт текущие данные подразделения напрямую на сервер PostgreSQL вышестоящего органа."""
        remote_db = DatabaseManager(pg_url)
        remote_db.init_db()
        remote_session = remote_db.get_session()
        pushed_counts: Dict[str, int] = {}

        try:
            for model in SYNC_MODELS:
                t_name = model.__tablename__
                rows = source_session.query(model).all()
                count = 0
                for src_obj in rows:
                    deserialized = cls._deserialize_record(cls._serialize_record(src_obj))
                    obj_id = deserialized.get("id")
                    existing = remote_session.query(model).filter(model.id == obj_id).first() if obj_id else None
                    if existing:
                        for k, v in deserialized.items():
                            if k == "id" or (k == "password_hash" and v == "EXTERNAL_LOCKED"):
                                continue
                            setattr(existing, k, v)
                    else:
                        remote_session.add(model(**deserialized))
                    count += 1
                pushed_counts[t_name] = count

            remote_session.commit()
            AuditLogger.log_action(
                source_session,
                action="PUSH_TO_HIGHER_PG",
                employee_id=current_user.employee_id,
                entity_type="postgres_sync",
                entity_id="remote_pg",
                details=f"Выгружено записей на сервер PostgreSQL: {sum(pushed_counts.values())}",
            )
            source_session.commit()
            return pushed_counts
        except Exception:
            remote_session.rollback()
            raise
        finally:
            remote_session.close()
