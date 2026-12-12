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
import time
from PyQt5.QtWidgets import QApplication, QDialog
from PyQt5.QtCore import QObject, QEvent, QTimer, Qt

from sours.core.app_config import AppConfig
from sours.core.error_tracker import ErrorTracker
from sours.core.settings_service import SettingsService
from sours.core.database_manager import DatabaseManager
from sours.services.auth_service import AuthService
from sours.services.departments_seeder import DepartmentsSeeder
from sours.services.template_initializer import TemplateInitializer
from sours.services.legal_library_service import LegalLibraryService
from sours.ui.styles import APP_STYLESHEET
from sours.ui.app_icon_builder import AppIconBuilder
from sours.ui.auth_window import AuthWindow
from sours.ui.main_window import MainWindow


class InactivityFilter(QObject):
    """Фильтр событий активности пользователя для автоматической блокировки сеанса по бездействию."""

    def __init__(self, timeout_minutes: int, on_timeout_callback, parent=None):
        super().__init__(parent)
        self.timeout_sec = max(1, timeout_minutes) * 60
        self.on_timeout = on_timeout_callback
        self.last_activity = time.monotonic()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._check_idle)
        self.timer.start(15_000)

    def eventFilter(self, obj, event):
        """Фиксирует перемещения мыши, клики и нажатия клавиш для сброса таймера бездействия."""
        if event.type() in (QEvent.MouseMove, QEvent.MouseButtonPress, QEvent.KeyPress, QEvent.Wheel):
            self.last_activity = time.monotonic()
        return super().eventFilter(obj, event)

    def _check_idle(self):
        """Вызывает блокировку экрана при превышении лимита бездействия."""
        if (time.monotonic() - self.last_activity) >= self.timeout_sec:
            self.last_activity = time.monotonic()
            self.on_timeout()


def main() -> int:
    """Точка входа и главный цикл запуска графического интерфейса приложения."""
    ErrorTracker.install()
    AppConfig.ensure_directories()

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName(AppConfig.APP_TITLE)
    app.setApplicationVersion(AppConfig.APP_VERSION)
    app.setStyleSheet(APP_STYLESHEET)
    app.setWindowIcon(AppIconBuilder.get_app_icon())

    db_mgr = DatabaseManager.instance()
    db_mgr.init_local_db()
    session = db_mgr.get_session()
    DepartmentsSeeder.seed_defaults(session)
    AuthService.ensure_default_admin(session)
    TemplateInitializer.ensure_default_templates()
    LegalLibraryService.ensure_library_structure()
    session.close()

    while True:
        auth_dlg = AuthWindow()
        if auth_dlg.exec_() != QDialog.Accepted or not auth_dlg.authenticated_user:
            break

        win = MainWindow(auth_dlg.authenticated_user, offline_mode=auth_dlg.offline_mode)
        idle_mins = int(SettingsService.load().get("inactivity_lock_minutes", AppConfig.INACTIVITY_LOCK_MINUTES))
        idle_filter = InactivityFilter(idle_mins, win._relogin, parent=win)
        app.installEventFilter(idle_filter)

        win.show()
        app.exec_()
        app.removeEventFilter(idle_filter)

        if not win.relogin_requested:
            break

    return 0

if __name__ == "__main__":
    sys.exit(main())
