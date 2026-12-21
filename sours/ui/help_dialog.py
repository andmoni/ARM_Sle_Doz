#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import QDialog, QMessageBox

from sours.core.app_config import AppConfig
from sours.core.error_tracker import ErrorTracker
from sours.ui.help_dialog_ui import Ui_HelpDialog

class HelpDialog(QDialog):
    """Окно справки: встроенное руководство пользователя (Markdown) и форма обратной связи."""

    def __init__(self, initial_tab: int = 0, parent=None):
        """Загружает текст руководства пользователя из USER_MANUAL.md и настраивает форму обратной связи."""
        super().__init__(parent)
        self.ui = Ui_HelpDialog()
        self.ui.setupUi(self)
        self.setWindowTitle(f"Помощь — {AppConfig.APP_TITLE} v{AppConfig.APP_VERSION}")

        # Загружаем руководство пользователя из корневого каталога программы
        man_path = AppConfig.BASE_DIR / "USER_MANUAL.md"
        if man_path.exists():
            self.ui.browser.setMarkdown(man_path.read_text(encoding="utf-8"))
        else:
            self.ui.browser.setPlainText(
                f"{AppConfig.APP_TITLE} (версия {AppConfig.APP_VERSION})\n"
                "Файл руководства пользователя USER_MANUAL.md не найден в корневом каталоге программы."
            )

        self.ui.info_lbl.setText(
            f"<b>Техническая поддержка и предложения по развитию:</b><br>"
            f"Разработчик: <b>andrej</b> | E-mail: <a href='mailto:{AppConfig.DEVELOPER_EMAIL}'>{AppConfig.DEVELOPER_EMAIL}</a><br>"
            f"Файл журнала ошибок: <code>{ErrorTracker.LOG_FILE}</code>"
        )
        self.ui.btn_send.clicked.connect(self._send_feedback)

        if 0 <= initial_tab < self.ui.tabs.count():
            self.ui.tabs.setCurrentIndex(initial_tab)

    def _send_feedback(self):
        """Формирует обращение в почтовый клиент с приложением последних записей из errors.log."""
        user_txt = f"Тема: {self.ui.subj_ed.text().strip()}\n\n{self.ui.msg_ed.toPlainText().strip()}"
        log_tail = ""
        if ErrorTracker.LOG_FILE.exists():
            log_tail = ErrorTracker.LOG_FILE.read_text(encoding="utf-8", errors="ignore")[-2500:]
        if not ErrorTracker.send_report_to_developer(log_tail, user_comment=user_txt):
            QMessageBox.information(
                self, "Отправка сообщения", f"Направьте обращение на адрес: {AppConfig.DEVELOPER_EMAIL}"
            )
