#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QTabWidget, QWidget, QTextBrowser, QFormLayout,
    QLabel, QLineEdit, QTextEdit, QPushButton, QMessageBox
)

from sours.core.app_config import AppConfig
from sours.core.error_tracker import ErrorTracker

class HelpDialog(QDialog):
    """Окно справки: встроенное руководство пользователя (Markdown) и форма обратной связи с разработчиком."""

    def __init__(self, initial_tab: int = 0, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Помощь — {AppConfig.APP_TITLE} v{AppConfig.APP_VERSION}")
        self.resize(900, 620)
        self._init_ui(initial_tab)

    def _init_ui(self, initial_tab: int):
        """Создаёт вкладки 'Руководство пользователя' и 'Связь с разработчиком'."""
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()

        # Вкладка 1: Руководство пользователя из USER_MANUAL.md
        t1 = QWidget()
        v1 = QVBoxLayout(t1)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        man_path = AppConfig.BASE_DIR / "USER_MANUAL.md"
        if man_path.exists():
            self.browser.setMarkdown(man_path.read_text(encoding="utf-8"))
        else:
            self.browser.setPlainText(
                f"{AppConfig.APP_TITLE} (версия {AppConfig.APP_VERSION})\n"
                "Файл руководства пользователя USER_MANUAL.md не найден в корневом каталоге программы."
            )
        v1.addWidget(self.browser)
        self.tabs.addTab(t1, "📖 Руководство пользователя")

        # Вкладка 2: Связь с разработчиком
        t2 = QWidget()
        f2 = QFormLayout(t2)

        info_lbl = QLabel(
            f"<b>Техническая поддержка и предложения по развитию:</b><br>"
            f"Разработчик: <b>andrej</b> | E-mail: <a href='mailto:{AppConfig.DEVELOPER_EMAIL}'>{AppConfig.DEVELOPER_EMAIL}</a><br>"
            f"Файл журнала ошибок: <code>{ErrorTracker.LOG_FILE}</code>"
        )
        info_lbl.setOpenExternalLinks(True)

        self.subj_ed = QLineEdit()
        self.subj_ed.setPlaceholderText("Краткая тема обращения или описание ситуации...")
        self.msg_ed = QTextEdit()
        self.msg_ed.setPlaceholderText("Опишите вопрос, предложение по доработке или шаги воспроизведения ошибки...")

        btn_send = QPushButton("📧 Сформировать письмо разработчику")
        btn_send.setObjectName("primaryBtn")
        btn_send.clicked.connect(self._send_feedback)

        f2.addRow(info_lbl)
        f2.addRow("Тема обращения:", self.subj_ed)
        f2.addRow("Текст сообщения:", self.msg_ed)
        f2.addRow("", btn_send)
        self.tabs.addTab(t2, "📧 Связь с разработчиком")

        layout.addWidget(self.tabs)
        if 0 <= initial_tab < self.tabs.count():
            self.tabs.setCurrentIndex(initial_tab)

    def _send_feedback(self):
        """Открывает почтовый клиент с текстом обращения и последними записями из errors.log."""
        user_txt = f"Тема: {self.subj_ed.text().strip()}\n\n{self.msg_ed.toPlainText().strip()}"
        log_tail = ""
        if ErrorTracker.LOG_FILE.exists():
            log_tail = ErrorTracker.LOG_FILE.read_text(encoding="utf-8", errors="ignore")[-2500:]
        if not ErrorTracker.send_report_to_developer(log_tail, user_comment=user_txt):
            QMessageBox.information(
                self,
                "Отправка сообщения",
                f"Направьте обращение на адрес: {AppConfig.DEVELOPER_EMAIL}",
            )
