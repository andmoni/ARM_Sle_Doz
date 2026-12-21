#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from pathlib import Path
from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox

from sours.core.database_manager import DatabaseManager
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.department import Department
from sours.services.template_pack_service import TemplatePackService
from sours.services.update_service import UpdateService
from sours.ui.settings_dialog_ui import Ui_SettingsDialog

class SettingsDialog(QDialog):
    """Окно глобальных настроек: параметры .docx, прокуратура и суд, подключение PostgreSQL и шаблоны."""

    def __init__(self, current_user: User, parent=None):
        """Инициализирует окно настроек, заполняет справочники прокуратуры/суда и загружает текущие значения."""
        super().__init__(parent)
        self.ui = Ui_SettingsDialog()
        self.ui.setupUi(self)
        self.current_user = current_user
        self.db_mgr = DatabaseManager.instance()
        self.session = self.db_mgr.get_session()

        self._bind_controls()
        self._load_values()

    def _bind_controls(self):
        """Настраивает диапазоны полей ввода, списки органов и привязывает обработчики кнопок."""
        self.ui.page_cb.addItems(["A4", "A5", "Letter"])
        self.ui.orient_cb.addItem("Книжная", "portrait")
        self.ui.orient_cb.addItem("Альбомная", "landscape")

        # Ограничения полей страницы (в миллиметрах)
        for sp in (self.ui.m_left, self.ui.m_right, self.ui.m_top, self.ui.m_bottom):
            sp.setRange(5.0, 60.0)
            sp.setSuffix(" мм")

        self.ui.font_cb.addItems(["Times New Roman", "Liberation Serif", "PT Astra Serif", "Arial"])
        self.ui.font_sz.setRange(10, 20)
        self.ui.font_sz.setSuffix(" пт")

        # Загружаем перечень органов прокуратуры для автоподстановки в шапки постановлений
        self.ui.proc_cb.addItem("— Не выбрана —", None)
        for d in self.session.query(Department).filter(
            Department.is_deleted.is_(False), Department.agency_type == "prosecutor"
        ).order_by(Department.name.asc()).all():
            self.ui.proc_cb.addItem(d.name, d.id)

        # Загружаем перечень судов первой инстанции для ходатайств по ст. 108, 165 УПК РФ
        self.ui.court_cb.addItem("— Не выбран —", None)
        for d in self.session.query(Department).filter(
            Department.is_deleted.is_(False), Department.agency_type == "court"
        ).order_by(Department.name.asc()).all():
            self.ui.court_cb.addItem(d.name, d.id)

        self.ui.pg_port.setRange(1, 65535)
        self.ui.upd_type.addItem("HTTP / HTTPS сервер ведомства", "http")
        self.ui.upd_type.addItem("Общая сетевая папка (UNC / SMB)", "unc")

        self.ui.btn_dir.clicked.connect(self._choose_export_dir)
        self.ui.btn_test_pg.clicked.connect(self._test_and_sync_pg)
        self.ui.btn_chk_upd.clicked.connect(self._check_updates_now)
        self.ui.btn_exp_tpl.clicked.connect(self._export_templates)
        self.ui.btn_imp_tpl.clicked.connect(self._import_templates)
        self.ui.btn_reset.clicked.connect(self._reset_defaults)
        self.ui.btn_save.clicked.connect(self._save)

    def _load_values(self):
        """Загружает текущие параметры из app_settings.json и карточки текущего сотрудника."""
        s = SettingsService.load()
        self.ui.exp_ed.setText(s.get("export_dir", ""))
        self.ui.page_cb.setCurrentText(s.get("page_size", "A4"))
        idx_o = self.ui.orient_cb.findData(s.get("orientation", "portrait"))
        if idx_o >= 0:
            self.ui.orient_cb.setCurrentIndex(idx_o)
        self.ui.m_left.setValue(float(s.get("margin_left_mm", 30.0)))
        self.ui.m_right.setValue(float(s.get("margin_right_mm", 15.0)))
        self.ui.m_top.setValue(float(s.get("margin_top_mm", 20.0)))
        self.ui.m_bottom.setValue(float(s.get("margin_bottom_mm", 20.0)))
        self.ui.font_cb.setCurrentText(s.get("font_name", "Times New Roman"))
        self.ui.font_sz.setValue(int(s.get("font_size_pt", 14)))

        # Параметры подключения к серверу PostgreSQL и источнику обновлений
        self.ui.pg_host.setText(s.get("pg_host", "127.0.0.1"))
        self.ui.pg_port.setValue(int(s.get("pg_port", 5432)))
        self.ui.pg_db.setText(s.get("pg_db", "arm_db"))
        self.ui.pg_user.setText(s.get("pg_user", "arm_user"))
        self.ui.pg_pass.setText(s.get("pg_password", "arm_pass"))

        idx_u = self.ui.upd_type.findData(s.get("update_source_type", "http"))
        if idx_u >= 0:
            self.ui.upd_type.setCurrentIndex(idx_u)
        self.ui.upd_path.setText(s.get("update_source_path", ""))
        self.ui.upd_auto.setChecked(bool(s.get("auto_check_updates", True)))

        # Закреплённые за сотрудником надзирающая прокуратура и суд первой инстанции
        emp = self.current_user.employee
        if emp:
            if emp.prosecutor_department_id:
                idx_p = self.ui.proc_cb.findData(emp.prosecutor_department_id)
                if idx_p >= 0:
                    self.ui.proc_cb.setCurrentIndex(idx_p)
            self.ui.proc_fio_ed.setText(emp.prosecutor_fio or "")
            if emp.court_department_id:
                idx_c = self.ui.court_cb.findData(emp.court_department_id)
                if idx_c >= 0:
                    self.ui.court_cb.setCurrentIndex(idx_c)
            self.ui.court_fio_ed.setText(emp.court_head_fio or "")

    def _choose_export_dir(self):
        """Открывает системный диалог выбора каталога для сохранения папок уголовных дел и КУСП."""
        d = QFileDialog.getExistingDirectory(self, "Выберите папку для сохранения дел", self.ui.exp_ed.text())
        if d:
            self.ui.exp_ed.setText(d)

    def _save(self):
        """Сохраняет параметры оформления, сервера БД, обновлений и реквизиты прокуратуры/суда."""
        SettingsService.save({
            "export_dir": self.ui.exp_ed.text().strip(),
            "page_size": self.ui.page_cb.currentText(),
            "orientation": self.ui.orient_cb.currentData(),
            "margin_left_mm": self.ui.m_left.value(),
            "margin_right_mm": self.ui.m_right.value(),
            "margin_top_mm": self.ui.m_top.value(),
            "margin_bottom_mm": self.ui.m_bottom.value(),
            "font_name": self.ui.font_cb.currentText().strip(),
            "font_size_pt": self.ui.font_sz.value(),
            "pg_host": self.ui.pg_host.text().strip(),
            "pg_port": self.ui.pg_port.value(),
            "pg_db": self.ui.pg_db.text().strip(),
            "pg_user": self.ui.pg_user.text().strip(),
            "pg_password": self.ui.pg_pass.text(),
            "update_source_type": self.ui.upd_type.currentData(),
            "update_source_path": self.ui.upd_path.text().strip(),
            "auto_check_updates": self.ui.upd_auto.isChecked(),
        })
        self.db_mgr.reconfigure_server(SettingsService.get_postgres_url())

        emp = self.current_user.employee
        if emp:
            emp.prosecutor_department_id = self.ui.proc_cb.currentData()
            emp.prosecutor_fio = self.ui.proc_fio_ed.text().strip() or None
            emp.court_department_id = self.ui.court_cb.currentData()
            emp.court_head_fio = self.ui.court_fio_ed.text().strip() or None
            self.session.merge(emp)
            self.session.commit()

        QMessageBox.information(self, "Настройки", "Настройки успешно сохранены.")
        self.accept()

    def _reset_defaults(self):
        """Сбрасывает настройки оформления документов и подключения к значениям по умолчанию."""
        SettingsService.reset_defaults()
        self._load_values()

    def _test_and_sync_pg(self):
        """Проверяет соединение с сервером PostgreSQL и запускает двустороннюю синхронизацию баз."""
        self._save()
        ok, msg = self.db_mgr.sync_databases()
        QMessageBox.information(self, "Синхронизация PostgreSQL", msg) if ok else QMessageBox.warning(self, "Ошибка подключения", msg)

    def _check_updates_now(self):
        """Выполняет внеплановую проверку наличия новой версии ПО в источнике обновлений."""
        _, msg, _ = UpdateService.check_for_updates()
        QMessageBox.information(self, "Проверка обновлений", msg)

    def _export_templates(self):
        """Выгружает все актуальные шаблоны .docx из каталога templates/ в ZIP-архив."""
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить пакет шаблонов", "templates_pack.zip", "ZIP (*.zip)")
        if path:
            out, cnt = TemplatePackService.export_templates_zip(Path(path))
            QMessageBox.information(self, "Экспорт шаблонов", f"Выгружено шаблонов: {cnt}\nФайл: {out}")

    def _import_templates(self):
        """Загружает пакет шаблонов .docx из ZIP-архива с резервным копированием текущих файлов."""
        path, _ = QFileDialog.getOpenFileName(self, "Выберите архив шаблонов", "", "ZIP (*.zip)")
        if path:
            cnt = TemplatePackService.import_templates_zip(Path(path))
            QMessageBox.information(self, "Импорт шаблонов", f"Импортировано шаблонов: {cnt}.")
