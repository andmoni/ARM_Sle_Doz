#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import os
import platform
import subprocess
from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QTextEdit, QPushButton, QMessageBox

from sours.core.app_config import AppConfig
from sours.services.update_service import UpdateService

class UpdateDialog(QDialog):
    """Окно проверки, загрузки и запуска установки обновлений АРМ Следователя."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.manifest = {}
        self.setWindowTitle(f"Обновление программы — {AppConfig.APP_TITLE} v{AppConfig.APP_VERSION}")
        self.resize(620, 360)
        self._init_ui()
        self._check()

    def _init_ui(self):
        """Создаёт информационное поле статуса, описание изменений и кнопки загрузки пакета."""
        layout = QVBoxLayout(self)
        self.status_lbl = QLabel("Проверка наличия обновлений...")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet("font-weight: bold; padding: 8px; background-color: #EFF6FF; border-radius: 5px;")

        self.changelog_ed = QTextEdit()
        self.changelog_ed.setReadOnly(True)

        self.btn_install = QPushButton("⬇️ Скачать и запустить установку обновления")
        self.btn_install.setObjectName("successBtn")
        self.btn_install.setEnabled(False)
        self.btn_install.clicked.connect(self._download_and_run)

        layout.addWidget(self.status_lbl)
        layout.addWidget(QLabel("Список изменений в выпуске:"))
        layout.addWidget(self.changelog_ed, stretch=1)
        layout.addWidget(self.btn_install)

    def _check(self):
        """Запрашивает манифест обновлений с сервера ведомства."""
        has_upd, msg, manifest = UpdateService.check_for_updates()
        self.manifest = manifest
        self.status_lbl.setText(msg)
        self.changelog_ed.setPlainText(manifest.get("changelog", "Сведения об изменениях отсутствуют."))
        self.btn_install.setEnabled(has_upd)

    def _download_and_run(self):
        """Скачивает установочный пакет обновления и запускает инсталлятор."""
        try:
            pkg_path = UpdateService.download_update_package(self.manifest)
            QMessageBox.information(self, "Загрузка завершена", f"Пакет сохранён:\n{pkg_path}\nСейчас будет запущена установка.")
            if platform.system().lower().startswith("win"):
                os.startfile(str(pkg_path))
            else:
                subprocess.Popen(["xdg-open", str(pkg_path)])
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка обновления", str(exc))
