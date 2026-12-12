#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import hashlib
import hmac
import os
from typing import Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.models.user import User
from sours.models.employee import Employee

class AuthService:
    """Сервис аутентификации, хэширования паролей (PBKDF2-SHA256) и регистрации пользователей."""

    ITERATIONS = 150_000

    @classmethod
    def hash_password(cls, password: str) -> str:
        """Формирует стойкий хэш пароля с индивидуальной 16-байтной солью."""
        salt = os.urandom(16)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, cls.ITERATIONS)
        return f"pbkdf2_sha256${cls.ITERATIONS}${salt.hex()}${dk.hex()}"

    @classmethod
    def verify_password(cls, password: str, stored_hash: str) -> bool:
        """Проверяет соответствие введённого пароля сохранённому хэшу."""
        if not stored_hash or stored_hash == "EXTERNAL_LOCKED":
            return False
        try:
            _, iters_s, salt_hex, dk_hex = stored_hash.split("$", 3)
            dk = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                bytes.fromhex(salt_hex),
                int(iters_s),
            )
            return hmac.compare_digest(dk.hex(), dk_hex)
        except Exception:
            return False

    @classmethod
    def ensure_default_admin(cls, session: Session) -> None:
        """Создаёт встроенную учётную запись администратора (admin / admin) при первом запуске."""
        existing = session.query(User).filter(User.login == "admin").first()
        if existing:
            return
        emp = Employee(
            last_name="Администратор",
            first_name="Системы",
            rank="",
            position="Администратор безопасности",
            is_head=True,
            can_approve=True,
        )
        session.add(emp)
        session.flush()

        admin_user = User(
            login="admin",
            password_hash=cls.hash_password("admin"),
            role="admin",
            is_active=True,
            employee_id=emp.id,
        )
        session.add(admin_user)
        session.commit()

    @classmethod
    def authenticate(cls, session: Session, login: str, password: str) -> Tuple[Optional[User], str]:
        """Выполняет проверку логина, пароля и активности учётной записи."""
        clean_login = (login or "").strip()
        if not clean_login or not password:
            return None, "Введите логин и пароль."

        user = session.query(User).filter(
            User.login == clean_login,
            User.is_deleted.is_(False),
        ).first()
        if not user:
            return None, "Пользователь с указанным логином не найден."
        if not cls.verify_password(password, user.password_hash):
            return None, "Неверный пароль."
        if not user.is_active:
            return None, "Учётная запись ожидает подтверждения и активации администратором."
        return user, "OK"

    @classmethod
    def register_user(
        cls,
        session: Session,
        login: str,
        password: str,
        role: str,
        new_emp_data: Dict[str, Any],
    ) -> Tuple[bool, str]:
        """Регистрирует нового сотрудника и его учётную запись (ожидает активации администратором)."""
        clean_login = (login or "").strip()
        if len(clean_login) < 3:
            return False, "Логин должен содержать не менее 3 символов."
        if len(password or "") < 4:
            return False, "Пароль должен содержать не менее 4 символов."

        exists = session.query(User).filter(User.login == clean_login).first()
        if exists:
            return False, f"Логин «{clean_login}» уже занят."

        emp = Employee(**new_emp_data)
        session.add(emp)
        session.flush()

        user = User(
            login=clean_login,
            password_hash=cls.hash_password(password),
            role=role,
            is_active=False,
            employee_id=emp.id,
        )
        session.add(user)
        session.flush()
        AuditLogger.log_create(session, emp, emp.id)
        AuditLogger.log_create(session, user, emp.id)
        session.commit()
        return True, "Заявка на регистрацию принята. Обратитесь к администратору для активации учётной записи."
