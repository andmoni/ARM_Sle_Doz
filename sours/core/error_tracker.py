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
import platform
import traceback
import urllib.parse
from datetime import datetime
from pathlib import Path
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtCore import QUrl
from PyQt5.QtWidgets import QMessageBox, QApplication

from sours.core.app_config import AppConfig

class ErrorTracker:
    """Глобальный перехватчик необработанных исключений, запись журнала ошибок и отправка отчёта разработчику."""

    DEVELOPER_EMAIL = "andmoni@yandex.ru"
    LOG_FILE: Path = AppConfig.DATA_DIR / "errors.log"

    @classmethod
    def install(cls) -> None:
        """Устанавливает глобальный перехватчик исключений sys.excepthook."""
        sys.excepthook = cls.handle_exception

    @classmethod
    def log_error(cls, exc_type, exc_value, exc_tb) -> str:
        """Записывает трассировку сбоя и параметры ОС в файл data/errors.log."""
        AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        sys_info = (
            f"Приложение: {AppConfig.APP_TITLE} v{AppConfig.APP_VERSION}\n"
            f"ОС: {platform.system()} {platform.release()} ({platform.machine()})\n"
            f"Python: {platform.python_version()}\n"
            f"Время сбоя: {ts}\n"
        )
        report = f"{'=' * 60}\n{sys_info}{'-' * 60}\n{tb_text}\n"
        with open(cls.LOG_FILE, "a", encoding="utf-8") as f:
            f.write(report)
        return report

    @classmethod
    def send_report_to_developer(cls, report_text: str, user_comment: str = "") -> bool:
        """Открывает почтовый клиент с готовым письмом об ошибке на адрес разработчика."""
        subject = f"[{AppConfig.APP_TITLE} v{AppConfig.APP_VERSION}] Отчёт об ошибке"
        body_parts = [f"Комментарий пользователя:\n{user_comment.strip()}\n"] if user_comment.strip() else []
        body_parts.append(report_text[:3500])
        mailto_url = (
            f"mailto:{cls.DEVELOPER_EMAIL}"
            f"?subject={urllib.parse.quote(subject)}"
            f"&body={urllib.parse.quote(chr(10).join(body_parts))}"
        )
        return QDesktopServices.openUrl(QUrl(mailto_url))

    @classmethod
    def handle_exception(cls, exc_type, exc_value, exc_tb) -> None:
        """Обрабатывает критическое исключение и отображает диалог отправки отчёта."""
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        report = cls.log_error(exc_type, exc_value, exc_tb)
        if QApplication.instance() is None:
            sys.stderr.write(report)
            return
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Critical)
        msg.setWindowTitle("Непредвиденная ошибка программы")
        msg.setText(f"Произошла программная ошибка:\n{exc_value}\n\nЖурнал записан в:\n{cls.LOG_FILE}")
        msg.setDetailedText(report)
        btn_send = msg.addButton("📧 Отправить отчёт разработчику (andmoni@yandex.ru)", QMessageBox.AcceptRole)
        msg.addButton("Закрыть", QMessageBox.RejectRole)
        msg.exec_()
        if msg.clickedButton() == btn_send:
            cls.send_report_to_developer(report)
