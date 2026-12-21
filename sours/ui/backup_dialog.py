#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import datetime
from pathlib import Path
from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox

from sours.models.user import User
from sours.services.backup_service import BackupService
from sours.ui.backup_dialog_ui import Ui_BackupDialog

class BackupDialog(QDialog):
    """Окно создания и восстановления зашифрованных резервных копий локальной БД (.armbak, AES-256)."""

    def __init__(self, current_user: User, parent=None):
        """Инициализирует диалог резервного копирования с проверкой прав на восстановление БД."""
        super().__init__(parent)
        self.ui = Ui_BackupDialog()
        self.ui.setupUi(self)
        self.current_user = current_user

        # Восстановление базы данных разрешено только руководителю подразделения и администратору
        self.ui.btn_imp.setEnabled(self.current_user.role in ("chief", "admin"))
        self.ui.btn_exp.clicked.connect(self._create_backup)
        self.ui.btn_imp.clicked.connect(self._restore_backup)

    def _create_backup(self):
        """Запрашивает путь сохранения и формирует шифрованный архив .armbak."""
        pwd = self.ui.exp_pass.text()
        if len(pwd) < 4:
            QMessageBox.warning(self, "Проверка", "Пароль архива должен содержать не менее 4 символов.")
            return
        default_name = f"arm_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.armbak"
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить резервную копию", default_name, "ARM Backup (*.armbak)")
        if path:
            out = BackupService.create_encrypted_backup(Path(path), pwd)
            QMessageBox.information(self, "Резервная копия создана", f"Зашифрованный архив сохранён:\n{out}")

    def _restore_backup(self):
        """Восстанавливает локальную БД SQLite из выбранного зашифрованного файла .armbak."""
        pwd = self.ui.imp_pass.text()
        if not pwd:
            QMessageBox.warning(self, "Проверка", "Введите пароль от резервной копии.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Выберите файл резервной копии", "", "ARM Backup (*.armbak)")
        if not path:
            return
        try:
            BackupService.restore_encrypted_backup(Path(path), pwd)
            QMessageBox.information(self, "Восстановление выполнено", "Локальная база данных успешно восстановлена.")
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка восстановления", str(exc))
