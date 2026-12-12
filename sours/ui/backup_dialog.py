#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import datetime
from pathlib import Path
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QGroupBox, QFormLayout, QLineEdit, QPushButton,
    QFileDialog, QMessageBox
)

from sours.models.user import User
from sours.services.backup_service import BackupService

class BackupDialog(QDialog):
    """Окно создания и восстановления зашифрованных резервных копий локальной БД (.armbak, AES-256)."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.setWindowTitle("🛡️ Резервное копирование и восстановление базы данных (.armbak)")
        self.resize(560, 320)
        self._init_ui()

    def _init_ui(self):
        """Создаёт секции шифрованного экспорта и восстановления локальной базы SQLite."""
        layout = QVBoxLayout(self)

        grp_exp = QGroupBox("1. Создание зашифрованной резервной копии (AES-256)")
        f1 = QFormLayout(grp_exp)
        self.exp_pass = QLineEdit()
        self.exp_pass.setEchoMode(QLineEdit.Password)
        self.exp_pass.setPlaceholderText("Придумайте пароль для защиты архива...")
        btn_exp = QPushButton("💾 Создать резервную копию (.armbak)")
        btn_exp.setObjectName("primaryBtn")
        btn_exp.clicked.connect(self._create_backup)
        f1.addRow("Пароль архива *:", self.exp_pass)
        f1.addRow("", btn_exp)
        layout.addWidget(grp_exp)

        grp_imp = QGroupBox("2. Восстановление базы данных из архива (.armbak)")
        f2 = QFormLayout(grp_imp)
        self.imp_pass = QLineEdit()
        self.imp_pass.setEchoMode(QLineEdit.Password)
        self.imp_pass.setPlaceholderText("Введите пароль от архива...")
        btn_imp = QPushButton("🔄 Выбрать файл и восстановить БД")
        btn_imp.setObjectName("successBtn")
        btn_imp.setEnabled(self.current_user.role in ("chief", "admin"))
        btn_imp.clicked.connect(self._restore_backup)
        f2.addRow("Пароль архива *:", self.imp_pass)
        f2.addRow("", btn_imp)
        layout.addWidget(grp_imp)

    def _create_backup(self):
        """Запрашивает путь сохранения и формирует шифрованный файл .armbak."""
        pwd = self.exp_pass.text()
        if len(pwd) < 4:
            QMessageBox.warning(self, "Проверка", "Пароль архива должен содержать не менее 4 символов.")
            return
        default_name = f"arm_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.armbak"
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить резервную копию", default_name, "ARM Backup (*.armbak)")
        if path:
            out = BackupService.create_encrypted_backup(Path(path), pwd)
            QMessageBox.information(self, "Резервная копия создана", f"Зашифрованный архив сохранён:\n{out}")

    def _restore_backup(self):
        """Восстанавливает локальную БД SQLite из выбранного файла .armbak."""
        pwd = self.imp_pass.text()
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
