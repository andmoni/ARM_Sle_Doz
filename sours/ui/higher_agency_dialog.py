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
    QDialog, QVBoxLayout, QTabWidget, QWidget, QFormLayout, QLineEdit,
    QSpinBox, QPushButton, QFileDialog, QMessageBox
)

from sours.core.database_manager import DatabaseManager
from sours.models.user import User
from sours.services.higher_agency_service import HigherAgencySyncService

class HigherAgencyDialog(QDialog):
    """Окно передачи базы дел в вышестоящий орган и приёма пакетов из подчинённых подразделений."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.setWindowTitle("📡 Обмен базами данных с вышестоящим следственным органом")
        self.resize(640, 420)
        self._init_ui()

    def _init_ui(self):
        """Создаёт 3 вкладки обмена: шифрованный пакет (.armpkg), приём пакета и прямая передача в PostgreSQL."""
        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        # 1. Выгрузка зашифрованного пакета (.armpkg)
        t1 = QWidget()
        f1 = QFormLayout(t1)
        self.exp_pwd = QLineEdit()
        self.exp_pwd.setEchoMode(QLineEdit.Password)
        self.exp_pwd.setPlaceholderText("Установите пароль защиты пакета (не менее 4 символов)...")
        btn_exp = QPushButton("📦 Сформировать зашифрованный пакет (.armpkg)")
        btn_exp.setObjectName("primaryBtn")
        btn_exp.clicked.connect(self._export_pkg)
        f1.addRow("Пароль пакета *:", self.exp_pwd)
        f1.addRow("", btn_exp)
        tabs.addTab(t1, "1. Выгрузить пакет в вышестоящий орган")

        # 2. Приём пакета (.armpkg) от подразделения
        t2 = QWidget()
        f2 = QFormLayout(t2)
        self.imp_pwd = QLineEdit()
        self.imp_pwd.setEchoMode(QLineEdit.Password)
        self.imp_pwd.setPlaceholderText("Введите пароль, переданный подразделением...")
        btn_imp = QPushButton("📥 Загрузить и объединить пакет (.armpkg)")
        btn_imp.setObjectName("successBtn")
        btn_imp.clicked.connect(self._import_pkg)
        f2.addRow("Пароль пакета *:", self.imp_pwd)
        f2.addRow("", btn_imp)
        tabs.addTab(t2, "2. Принять пакет из подразделения")

        # 3. Прямая передача на сервер PostgreSQL управления
        t3 = QWidget()
        f3 = QFormLayout(t3)
        self.pg_host = QLineEdit("127.0.0.1")
        self.pg_port = QSpinBox()
        self.pg_port.setRange(1, 65535)
        self.pg_port.setValue(5432)
        self.pg_db = QLineEdit("arm_central_db")
        self.pg_user = QLineEdit("arm_user")
        self.pg_pass = QLineEdit()
        self.pg_pass.setEchoMode(QLineEdit.Password)
        btn_push = QPushButton("🚀 Передать данные на сервер управления")
        btn_push.setObjectName("primaryBtn")
        btn_push.clicked.connect(self._push_pg)

        f3.addRow("IP / Хост сервера:", self.pg_host)
        f3.addRow("Порт:", self.pg_port)
        f3.addRow("База данных управления:", self.pg_db)
        f3.addRow("Пользователь:", self.pg_user)
        f3.addRow("Пароль:", self.pg_pass)
        f3.addRow("", btn_push)
        tabs.addTab(t3, "3. Прямая передача по сети (PostgreSQL)")

        layout.addWidget(tabs)

    def _export_pkg(self):
        """Формирует зашифрованный пакет .armpkg."""
        pwd = self.exp_pwd.text()
        if len(pwd) < 4:
            QMessageBox.warning(self, "Проверка", "Пароль пакета должен содержать не менее 4 символов.")
            return
        fname = f"arm_department_export_{datetime.now().strftime('%Y%m%d_%H%M')}.armpkg"
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить пакет для вышестоящего органа", fname, "ARM Package (*.armpkg)")
        if path:
            out, cnts = HigherAgencySyncService.export_encrypted_package(self.session, self.current_user, Path(path), pwd)
            QMessageBox.information(
                self, "Пакет сформирован",
                f"Зашифрованный пакет сохранён:\n{out}\nВыгружено УД: {cnts.get('criminal_cases', 0)}, КУСП: {cnts.get('inspection_materials', 0)}."
            )

    def _import_pkg(self):
        """Загружает пакет .armpkg от подчинённого подразделения."""
        pwd = self.imp_pwd.text()
        if not pwd:
            QMessageBox.warning(self, "Проверка", "Введите пароль пакета.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Выберите пакет подразделения", "", "ARM Package (*.armpkg)")
        if not path:
            return
        try:
            meta, cnts = HigherAgencySyncService.import_encrypted_package(self.session, self.current_user, Path(path), pwd)
            QMessageBox.information(
                self, "Пакет принят",
                f"Данные от «{meta['sender_department_name']}» успешно загружены.\n"
                f"Принято УД: {cnts.get('criminal_cases', 0)}, КУСП: {cnts.get('inspection_materials', 0)}."
            )
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка приёма пакета", str(exc))

    def _push_pg(self):
        """Отправляет срез данных на удалённый сервер PostgreSQL."""
        url = (
            f"postgresql+psycopg2://{self.pg_user.text().strip()}:{self.pg_pass.text()}"
            f"@{self.pg_host.text().strip()}:{self.pg_port.value()}/{self.pg_db.text().strip()}"
        )
        try:
            cnts = HigherAgencySyncService.push_to_postgres_server(self.session, self.current_user, url)
            QMessageBox.information(self, "Передача выполнена", f"На сервер вышестоящего органа передано записей: {sum(cnts.values())}.")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка подключения", str(exc))
