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
from datetime import datetime, date
from typing import Any, Optional
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from sours.models.audit_log import AuditLog
from sours.models.employee import Employee

class AuditLogger:
    """Сквозной журнал аудита информационной безопасности (создание, изменение и мягкое удаление записей)."""

    @staticmethod
    def _employee_snapshot(session: Session, employee_id: Optional[str]) -> str:
        """Формирует текстовый слепок должности, звания и ФИО сотрудника."""
        if not employee_id:
            return "Система"
        emp = session.query(Employee).filter(Employee.id == employee_id).first()
        if not emp:
            return f"ID:{employee_id}"
        return f"{emp.position} {emp.rank or ''} {emp.full_name}".strip()

    @staticmethod
    def _serialize_val(val: Any) -> Any:
        """Приводит даты и системные типы к JSON-совместимому формату."""
        if isinstance(val, (datetime, date)):
            return val.isoformat()
        return val

    @classmethod
    def log_create(
        cls,
        session: Session,
        obj: Any,
        employee_id: Optional[str],
        case_id: Optional[str] = None,
    ) -> None:
        """Фиксирует операцию создания новой сущности в базе данных."""
        mapper = inspect(obj.__class__)
        data = {
            c.key: cls._serialize_val(getattr(obj, c.key, None))
            for c in mapper.column_attrs
            if c.key not in ("password_hash", "created_at", "updated_at")
        }
        entry = AuditLog(
            entity_name=obj.__tablename__,
            entity_id=str(getattr(obj, "id", "")),
            case_id=case_id or getattr(obj, "case_id", None),
            action_type="CREATE",
            changed_by_id=employee_id,
            changed_by_snapshot=cls._employee_snapshot(session, employee_id),
            changes_diff=json.dumps(data, ensure_ascii=False),
        )
        session.add(entry)

    @classmethod
    def log_update(
        cls,
        session: Session,
        obj: Any,
        employee_id: Optional[str],
        case_id: Optional[str] = None,
    ) -> None:
        """Фиксирует изменённые поля сущности (старое -> новое значение)."""
        state = inspect(obj)
        diff = {}
        for attr in state.attrs:
            if attr.key in ("password_hash", "updated_at"):
                continue
            hist = attr.history
            if hist.has_changes():
                old_v = hist.deleted[0] if hist.deleted else None
                new_v = hist.added[0] if hist.added else getattr(obj, attr.key, None)
                if old_v != new_v:
                    diff[attr.key] = {
                        "old": cls._serialize_val(old_v),
                        "new": cls._serialize_val(new_v),
                    }
        if not diff:
            return
        entry = AuditLog(
            entity_name=obj.__tablename__,
            entity_id=str(getattr(obj, "id", "")),
            case_id=case_id or getattr(obj, "case_id", None),
            action_type="UPDATE",
            changed_by_id=employee_id,
            changed_by_snapshot=cls._employee_snapshot(session, employee_id),
            changes_diff=json.dumps(diff, ensure_ascii=False),
        )
        session.add(entry)

    @classmethod
    def soft_delete(
        cls,
        session: Session,
        obj: Any,
        employee_id: Optional[str],
        case_id: Optional[str] = None,
    ) -> None:
        """Помечает запись удалённой (is_deleted=True) и сохраняет событие в журнале аудита."""
        obj.is_deleted = True
        entry = AuditLog(
            entity_name=obj.__tablename__,
            entity_id=str(getattr(obj, "id", "")),
            case_id=case_id or getattr(obj, "case_id", None),
            action_type="DELETE",
            changed_by_id=employee_id,
            changed_by_snapshot=cls._employee_snapshot(session, employee_id),
            changes_diff=json.dumps({"is_deleted": True}, ensure_ascii=False),
        )
        session.add(entry)

    @classmethod
    def log_action(
        cls,
        session: Session,
        action: str,
        employee_id: Optional[str],
        entity_type: str,
        entity_id: str,
        details: str,
        case_id: Optional[str] = None,
    ) -> None:
        """Регистрирует произвольное прикладное событие (синхронизация, генерация пакета и др.)."""
        entry = AuditLog(
            entity_name=entity_type,
            entity_id=str(entity_id),
            case_id=case_id,
            action_type=action,
            changed_by_id=employee_id,
            changed_by_snapshot=cls._employee_snapshot(session, employee_id),
            changes_diff=details,
        )
        session.add(entry)
