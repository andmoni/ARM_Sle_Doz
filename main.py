#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 14.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import sys
import warnings

# Подавляем штатное предупреждение sip PyQt5 на свежих интерпретаторах Python
warnings.filterwarnings("ignore", category=DeprecationWarning, message=".*sipPyTypeDict.*")

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QObject, QEvent, QTimer, Qt

# Включаем поддержку масштабирования High-DPI до инициализации QApplication
QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

from sours.core.database_manager import DatabaseManager
from sours.core.error_tracker import ErrorTracker
from sours.core.settings_service import SettingsService
from sours.services.auth_service import AuthService
from sours.services.departments_seeder import DepartmentsSeeder
from sours.services.legal_library_service import LegalLibraryService
from sours.services.template_initializer import TemplateInitializer
from sours.ui.app_icon_builder import AppIconBuilder
from sours.ui.auth_window import AuthWindow
from sours.ui.main_window import MainWindow
from sours.ui.styles import APP_STYLESHEET

class InactivityFilter(QObject):
    """Фильтр событий ввода для автоматической блокировки сеанса при длительном бездействии."""

    def __init__(self, timeout_ms: int, on_timeout_callback, parent=None):
        """Инициализирует таймер контроля активности пользователя."""
        super().__init__(parent)
        self.on_timeout_callback = on_timeout_callback
        self.timer = QTimer(self)
        self.timer.setInterval(max(60_000, timeout_ms))
        self.timer.timeout.connect(self._handle_timeout)
        self.timer.start()

    def eventFilter(self, obj, event):
        """Сбрасывает таймер бездействия при любом движении мыши или нажатии клавиши."""
        if event.type() in (QEvent.MouseMove, QEvent.MouseButtonPress, QEvent.KeyPress, QEvent.Wheel):
            self.timer.start()
        return super().eventFilter(obj, event)

    def _handle_timeout(self):
        """Останавливает таймер и вызывает блокировку экрана при истечении времени ожидания."""
        self.timer.stop()
        if callable(self.on_timeout_callback):
            self.on_timeout_callback()

def bootstrap_storage() -> None:
    """Инициализирует локальную БД SQLite, ведомственные справочники и стартовые шаблоны."""
    db_mgr = DatabaseManager.instance()
    db_mgr.init_local_db()
    session = db_mgr.get_session()
    try:
        DepartmentsSeeder.seed_defaults(session)
        AuthService.ensure_default_admin(session)
    finally:
        session.close()
    TemplateInitializer.ensure_default_templates()
    LegalLibraryService.ensure_library_structure()

def main() -> int:
    """Главная точка входа в программный комплекс АРМ Следователя (Дознавателя)."""
    ErrorTracker.install()
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLESHEET)
    app.setWindowIcon(AppIconBuilder.get_app_icon())

    bootstrap_storage()

    while True:
        auth_dlg = AuthWindow()
        if auth_dlg.exec_() != AuthWindow.Accepted or not auth_dlg.authenticated_user:
            break

        main_win = MainWindow(auth_dlg.authenticated_user, offline_mode=auth_dlg.offline_mode)
        idle_min = int(SettingsService.load().get("inactivity_lock_minutes", 15))
        idle_filter = InactivityFilter(idle_min * 60_000, main_win._relogin, parent=main_win)
        app.installEventFilter(idle_filter)

        main_win.show()
        app.exec_()
        app.removeEventFilter(idle_filter)

        if not main_win.relogin_requested:
            break

    return 0

if __name__ == "__main__":
    sys.exit(main())
