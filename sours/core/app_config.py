#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import sys
from pathlib import Path

class AppConfig:
    """Глобальная конфигурация путей, версии и констант АРМ Следователя (Дознавателя)."""

    APP_TITLE = "АРМ Следователя (Дознавателя)"
    APP_VERSION = "1.0.1"
    DEVELOPER_EMAIL = "andmoni@yandex.ru"

    BASE_DIR = (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parents[2]
    )
    DATA_DIR = BASE_DIR / "data"
    TEMPLATES_DIR = BASE_DIR / "templates"
    LEGAL_LIBRARY_DIR = BASE_DIR / "legal_library"
    ASSETS_DIR = BASE_DIR / "assets"

    LOCAL_DB_PATH = DATA_DIR / "arm_local.db"
    LOCAL_DB_URL = f"sqlite:///{LOCAL_DB_PATH.as_posix()}"
    DEFAULT_PG_URL = "postgresql+psycopg2://arm_user:arm_pass@127.0.0.1:5432/arm_db"

    INACTIVITY_LOCK_MINUTES = 15

    @classmethod
    def ensure_directories(cls) -> None:
        """Создаёт обязательные служебные каталоги приложения при запуске."""
        for folder in (cls.DATA_DIR, cls.TEMPLATES_DIR, cls.LEGAL_LIBRARY_DIR, cls.ASSETS_DIR):
            folder.mkdir(parents=True, exist_ok=True)
