#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import hashlib
import json
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Any, List, Tuple
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.core.crypto_helper import CryptoHelper
from sours.core.database_manager import SYNC_MODELS, DatabaseManager
from sours.models.user import User

class HigherAgencySyncService:
    """Пересылка базы дел, материалов КУСП и вещдоков подразделения в вышестоящий орган."""

    MAGIC = b"ARMPKG01"

    @staticmethod
    def _serialize_record(obj: Any) -> Dict[str, Any]:
        """Преобразует ORM-объект в JSON-совместимый словарь атрибутов."""
        row = {}
        for col in inspect(obj.__class__).column_attrs:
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
                res[k] = datetime.fromisoformat(v["val"]) if v["__type__"] == "datetime" else date.fromisoformat(v["val"])
            else:
                res[k] = v
        return res

    @classmethod
    def _upsert_tables(cls, target_session: Session, tables_dump: Dict[str, List[Dict[str, Any]]]) -> Dict[str, int]:
        """Выполняет слияние (upsert) записей всех синхронизируемых таблиц в целевую сессию БД."""
        counts: Dict[str, int] = {}
        for model in SYNC_MODELS:
            t_name = model.__tablename__
            rows = tables_dump.get(t_name) or []
            cnt = 0
            for raw_row in rows:
                data = cls._deserialize_record(raw_row)
                obj_id = data.get("id")
                existing = target_session.query(model).filter(model.id == obj_id).first() if obj_id else None
                if existing:
                    for k, v in data.items():
                        if k == "id" or (k == "password_hash" and v == "EXTERNAL_LOCKED"):
                            continue
                        setattr(existing, k, v)
                else:
                    target_session.add(model(**data))
                cnt += 1
            counts[t_name] = cnt
        return counts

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
        tables_dump = {
            m.__tablename__: [cls._serialize_record(r) for r in session.query(m).all()]
            for m in SYNC_MODELS
        }
        stats_counts = {k: len(v) for k, v in tables_dump.items()}
        digest = hashlib.sha256(json.dumps(tables_dump, ensure_ascii=False).encode("utf-8")).hexdigest()

        envelope = {
            "format": "ARM_HIGHER_AGENCY_PKG_V1",
            "created_at": datetime.utcnow().isoformat(),
            "sender_department_id": dept.id if dept else None,
            "sender_department_name": dept.name if dept else "Подразделение",
            "sender_user": emp.full_name if emp else current_user.login,
            "sha256": digest,
            "tables": tables_dump,
        }
        encrypted_blob = CryptoHelper.encrypt_bytes(
            json.dumps(envelope, ensure_ascii=False).encode("utf-8"), password, cls.MAGIC
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(encrypted_blob)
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
        decrypted = CryptoHelper.decrypt_bytes(
            Path(package_path).read_bytes(),
            password,
            cls.MAGIC,
            "Неверный пароль или повреждён зашифрованный пакет.",
        ).decode("utf-8")

        envelope = json.loads(decrypted)
        tables_dump = envelope.get("tables") or {}
        expected_hash = envelope.get("sha256")
        actual_hash = hashlib.sha256(json.dumps(tables_dump, ensure_ascii=False).encode("utf-8")).hexdigest()
        if expected_hash and actual_hash != expected_hash:
            raise ValueError("Контрольная сумма SHA-256 пакета не совпадает — данные повреждены.")

        imported_counts = cls._upsert_tables(session, tables_dump)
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
        try:
            tables_dump = {
                m.__tablename__: [cls._serialize_record(r) for r in source_session.query(m).all()]
                for m in SYNC_MODELS
            }
            pushed_counts = cls._upsert_tables(remote_session, tables_dump)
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
