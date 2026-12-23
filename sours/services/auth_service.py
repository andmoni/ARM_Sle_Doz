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
from typing import Optional, Tuple
from sqlalchemy.orm import Session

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
    def register_employee_user(cls, session: Session, data: dict) -> Tuple[bool, str]:
        """Регистрирует сотрудника (с учётной записью или без неё)."""
        raw_login = (data.get("login") or "").strip()
        raw_pwd = data.get("password") or ""
        no_acc = bool(data.get("allow_no_account", False))

        if not no_acc and (not raw_login or not raw_pwd):
            return False, "Заполните логин и пароль."
        if raw_login and not raw_pwd:
            return False, "Укажите пароль для создаваемой учётной записи."
        if raw_login and session.query(User).filter(User.login == raw_login, User.is_deleted.is_(False)).first():
            return False, f"Логин «{raw_login}» уже используется."

        emp_record = Employee(
            last_name=(data.get("last_name") or "").strip() or "Без фамилии",
            first_name=(data.get("first_name") or "").strip(),
            middle_name=(data.get("middle_name") or "").strip(),
            position=(data.get("position") or "следователь").strip(),
            rank=(data.get("rank") or "").strip() or None,
            department_id=data.get("department_id"),
        )
        session.add(emp_record)
        session.flush()

        if raw_login:
            is_enabled = bool(data.get("auto_activate", False))
            acc_record = User(
                login=raw_login,
                password_hash=cls.hash_password(raw_pwd),
                role=data.get("role") or "investigator",
                employee_id=emp_record.id,
                is_active=is_enabled,
            )
            session.add(acc_record)
            session.commit()
            suffix = "Учётная запись активирована." if is_enabled else "Ожидает активации руководителем."
            return True, f"Сотрудник {emp_record.full_name} добавлен. {suffix}"

        session.commit()
        return True, f"Карточка сотрудника {emp_record.full_name} создана без учётной записи."
