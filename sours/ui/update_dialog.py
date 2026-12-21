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
from sours.services.update_service import UpdateService
from sours.ui.update_dialog_ui import Ui_UpdateDialog
from sours.ui.ui_helpers import open_file_in_os

class UpdateDialog(QDialog):
    """Окно проверки, загрузки и запуска установки обновлений АРМ Следователя."""

    def __init__(self, parent=None):
        """Инициализирует диалог обновлений и выполняет запрос манифеста с сервера."""
        super().__init__(parent)
        self.ui = Ui_UpdateDialog()
        self.ui.setupUi(self)
        self.manifest = {}

        self.setWindowTitle(f"Обновление программы — {AppConfig.APP_TITLE} v{AppConfig.APP_VERSION}")
        self.ui.status_lbl.setStyleSheet(
            "font-weight: bold; padding: 8px; background-color: #EFF6FF; border-radius: 5px;"
        )
        self.ui.btn_install.clicked.connect(self._download_and_run)
        self._check()

    def _check(self):
        """Запрашивает манифест обновлений с ведомственного сервера или из сетевой папки."""
        has_upd, msg, manifest = UpdateService.check_for_updates()
        self.manifest = manifest
        self.ui.status_lbl.setText(msg)
        self.ui.changelog_ed.setPlainText(manifest.get("changelog", "Сведения об изменениях отсутствуют."))
        self.ui.btn_install.setEnabled(has_upd)

    def _download_and_run(self):
        """Скачивает пакет обновления, проверяет SHA-256 и запускает программу установки."""
        try:
            pkg_path = UpdateService.download_update_package(self.manifest)
            QMessageBox.information(
                self, "Загрузка завершена", f"Пакет сохранён:\n{pkg_path}\nСейчас будет запущена установка."
            )
            open_file_in_os(pkg_path)
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка обновления", str(exc))
