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

from sours.core.database_manager import DatabaseManager
from sours.models.user import User
from sours.services.higher_agency_service import HigherAgencySyncService
from sours.ui.higher_agency_dialog_ui import Ui_HigherAgencyDialog

class HigherAgencyDialog(QDialog):
    """Окно передачи базы дел в вышестоящий орган и приёма пакетов из подчинённых подразделений."""

    def __init__(self, current_user: User, parent=None):
        """Инициализирует форму обмена данными с вышестоящим следственным органом."""
        super().__init__(parent)
        self.ui = Ui_HigherAgencyDialog()
        self.ui.setupUi(self)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()

        # Настраиваем диапазон порта PostgreSQL и привязываем обработчики кнопок
        self.ui.pg_port.setRange(1, 65535)
        self.ui.pg_port.setValue(5432)
        self.ui.btn_exp.clicked.connect(self._export_pkg)
        self.ui.btn_imp.clicked.connect(self._import_pkg)
        self.ui.btn_push.clicked.connect(self._push_pg)

    def _export_pkg(self):
        """Формирует зашифрованный пакет .armpkg (AES-256) для отправки в управление."""
        pwd = self.ui.exp_pwd.text()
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
        """Расшифровывает и объединяет пакет .armpkg от подчинённого подразделения."""
        pwd = self.ui.imp_pwd.text()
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
        """Передаёт срез данных подразделения напрямую на удалённый сервер PostgreSQL управления."""
        url = (
            f"postgresql+psycopg2://{self.ui.pg_user.text().strip()}:{self.ui.pg_pass.text()}"
            f"@{self.ui.pg_host.text().strip()}:{self.ui.pg_port.value()}/{self.ui.pg_db.text().strip()}"
        )
        try:
            cnts = HigherAgencySyncService.push_to_postgres_server(self.session, self.current_user, url)
            QMessageBox.information(self, "Передача выполнена", f"На сервер вышестоящего органа передано записей: {sum(cnts.values())}.")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка подключения", str(exc))

