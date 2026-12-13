#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import platform
import sys
import traceback
from datetime import datetime
from urllib.parse import quote
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtCore import QUrl
from PyQt5.QtWidgets import QMessageBox

from sours.core.app_config import AppConfig

class ErrorTracker:
    """Глобальный перехватчик необработанных исключений с записью в data/errors.log и отправкой отчёта."""

    LOG_FILE = AppConfig.DATA_DIR / "errors.log"

    @classmethod
    def install(cls) -> None:
        """Устанавливает системный перехватчик необработанных исключений sys.excepthook."""
        AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
        sys.excepthook = cls._handle_exception

    @classmethod
    def install_global_hook(cls) -> None:
        """Совместимый псевдоним метода установки глобального перехватчика исключений."""
        cls.install()

    @classmethod
    def _handle_exception(cls, exc_type, exc_value, exc_tb) -> None:
        """Записывает трассировку ошибки в errors.log и предлагает пользователю отправить отчёт."""
        if issubclass(exc_type, (KeyboardInterrupt, RecursionError)):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return

        tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        env_info = (
            f"=== ОШИБКА [{stamp}] ===\n"
            f"Версия ПО: {AppConfig.APP_TITLE} v{AppConfig.APP_VERSION}\n"
            f"ОС: {platform.system()} {platform.release()} ({platform.machine()})\n"
            f"Python: {platform.python_version()}\n"
            f"{tb_text}\n"
        )
        try:
            with open(cls.LOG_FILE, "a", encoding="utf-8") as fh:
                fh.write(env_info)
        except Exception:
            pass

        try:
            ans = QMessageBox.critical(
                None,
                "Системная ошибка приложения",
                f"Произошла непредвиденная ошибка:\n{exc_value}\n\n"
                f"Подробный отчёт записан в файл:\n{cls.LOG_FILE}\n\n"
                "Сформировать письмо разработчику с текстом ошибки?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if ans == QMessageBox.Yes:
                cls.send_report_to_developer(env_info)
        except Exception:
            sys.__excepthook__(exc_type, exc_value, exc_tb)

    @classmethod
    def send_report_to_developer(cls, log_snippet: str, user_comment: str = "") -> bool:
        """Открывает почтовый клиент по умолчанию с заполненным письмом на адрес разработчика."""
        subject = quote(f"[{AppConfig.APP_TITLE} v{AppConfig.APP_VERSION}] Сообщение об ошибке / обращение")
        body_raw = f"{user_comment}\n\n--- Диагностическая информация ---\n{log_snippet[:1800]}"
        body = quote(body_raw)
        mailto_url = QUrl(f"mailto:{AppConfig.DEVELOPER_EMAIL}?subject={subject}&body={body}")
        return QDesktopServices.openUrl(mailto_url)
