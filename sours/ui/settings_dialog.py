#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from pathlib import Path
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QTabWidget, QWidget,
    QLineEdit, QPushButton, QComboBox, QDoubleSpinBox, QSpinBox, QCheckBox,
    QGroupBox, QFileDialog, QMessageBox
)

from sours.core.database_manager import DatabaseManager
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.department import Department
from sours.services.template_pack_service import TemplatePackService
from sours.services.update_service import UpdateService

class SettingsDialog(QDialog):
    """Окно глобальных настроек: параметры .docx, прокуратура и суд, подключение PostgreSQL, обновления и шаблоны."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.db_mgr = DatabaseManager.instance()
        self.session = self.db_mgr.get_session()
        self.setWindowTitle("Настройки программы и рабочего места")
        self.resize(760, 560)
        self._init_ui()
        self._load_values()

    def _init_ui(self):
        """Создаёт 3 вкладки настроек: Документы/Прокуратура/Суд, Сервер БД/Обновления и Пакет шаблонов."""
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()

        # Вкладка 1: Параметры для создаваемых документов, Прокуратура и Суд
        t1 = QWidget()
        v1 = QVBoxLayout(t1)
        f1 = QFormLayout()

        dir_row = QHBoxLayout()
        self.exp_ed = QLineEdit()
        btn_dir = QPushButton("📁 Обзор...")
        btn_dir.clicked.connect(self._choose_export_dir)
        dir_row.addWidget(self.exp_ed, stretch=1)
        dir_row.addWidget(btn_dir)

        self.page_cb = QComboBox()
        self.page_cb.addItems(["A4", "A5", "Letter"])
        self.orient_cb = QComboBox()
        self.orient_cb.addItem("Книжная", "portrait")
        self.orient_cb.addItem("Альбомная", "landscape")

        margins_row = QHBoxLayout()
        self.m_left = QDoubleSpinBox()
        self.m_right = QDoubleSpinBox()
        self.m_top = QDoubleSpinBox()
        self.m_bottom = QDoubleSpinBox()
        for sp in (self.m_left, self.m_right, self.m_top, self.m_bottom):
            sp.setRange(5.0, 60.0)
            sp.setSuffix(" мм")
        margins_row.addWidget(self.m_left)
        margins_row.addWidget(self.m_right)
        margins_row.addWidget(self.m_top)
        margins_row.addWidget(self.m_bottom)

        font_row = QHBoxLayout()
        self.font_cb = QComboBox()
        self.font_cb.setEditable(True)
        self.font_cb.addItems(["Times New Roman", "Liberation Serif", "PT Astra Serif", "Arial"])
        self.font_sz = QSpinBox()
        self.font_sz.setRange(10, 20)
        self.font_sz.setSuffix(" пт")
        font_row.addWidget(self.font_cb, stretch=1)
        font_row.addWidget(self.font_sz)

        f1.addRow("Папка для сохранения дел:", dir_row)
        f1.addRow("Формат листа:", self.page_cb)
        f1.addRow("Ориентация страницы:", self.orient_cb)
        f1.addRow("Поля (Л / П / В / Н):", margins_row)
        f1.addRow("Шрифт и кегль:", font_row)
        v1.addLayout(f1)

        grp_pc = QGroupBox("Закреплённые надзирающая прокуратура и суд первой инстанции")
        f_pc = QFormLayout(grp_pc)
        self.proc_cb = QComboBox()
        self.proc_fio_ed = QLineEdit()
        self.proc_fio_ed.setPlaceholderText("Прокурору района советнику юстиции Иванову И.И.")
        self.court_cb = QComboBox()
        self.court_fio_ed = QLineEdit()
        self.court_fio_ed.setPlaceholderText("Председателю районного суда Петрову П.П.")

        self.proc_cb.addItem("— Не выбрана —", None)
        for d in self.session.query(Department).filter(
            Department.is_deleted.is_(False), Department.agency_type == "prosecutor"
        ).order_by(Department.name.asc()).all():
            self.proc_cb.addItem(d.name, d.id)

        self.court_cb.addItem("— Не выбран —", None)
        for d in self.session.query(Department).filter(
            Department.is_deleted.is_(False), Department.agency_type == "court"
        ).order_by(Department.name.asc()).all():
            self.court_cb.addItem(d.name, d.id)

        f_pc.addRow("Надзирающая прокуратура:", self.proc_cb)
        f_pc.addRow("Прокурор (кому):", self.proc_fio_ed)
        f_pc.addRow("Суд первой инстанции:", self.court_cb)
        f_pc.addRow("Председатель суда:", self.court_fio_ed)
        v1.addWidget(grp_pc)

        self.tabs.addTab(t1, "1. Параметры для создаваемых документов")

        # Вкладка 2: Сервер БД PostgreSQL и обновления ПО
        t2 = QWidget()
        f2 = QFormLayout(t2)

        self.pg_host = QLineEdit()
        self.pg_port = QSpinBox()
        self.pg_port.setRange(1, 65535)
        self.pg_db = QLineEdit()
        self.pg_user = QLineEdit()
        self.pg_pass = QLineEdit()
        self.pg_pass.setEchoMode(QLineEdit.Password)

        btn_test_pg = QPushButton("🔌 Проверить и синхронизировать с PostgreSQL")
        btn_test_pg.clicked.connect(self._test_and_sync_pg)

        self.upd_type = QComboBox()
        self.upd_type.addItem("HTTP / HTTPS сервер ведомства", "http")
        self.upd_type.addItem("Общая сетевая папка (UNC / SMB)", "unc")
        self.upd_path = QLineEdit()
        self.upd_auto = QCheckBox("Проверять наличие обновлений при входе в сетевом режиме")

        btn_chk_upd = QPushButton("🔄 Проверить обновления сейчас")
        btn_chk_upd.clicked.connect(self._check_updates_now)

        f2.addRow("Хост PostgreSQL:", self.pg_host)
        f2.addRow("Порт:", self.pg_port)
        f2.addRow("База данных:", self.pg_db)
        f2.addRow("Пользователь БД:", self.pg_user)
        f2.addRow("Пароль БД:", self.pg_pass)
        f2.addRow("", btn_test_pg)
        f2.addRow("Источник обновлений:", self.upd_type)
        f2.addRow("Адрес / путь обновлений:", self.upd_path)
        f2.addRow("", self.upd_auto)
        f2.addRow("", btn_chk_upd)
        self.tabs.addTab(t2, "2. Сервер БД и обновления")

        # Вкладка 3: Пакет шаблонов .docx
        t3 = QWidget()
        v3 = QVBoxLayout(t3)
        btn_exp_tpl = QPushButton("📦 Выгрузить все шаблоны .docx в архив (.zip)")
        btn_exp_tpl.clicked.connect(self._export_templates)
        btn_imp_tpl = QPushButton("📥 Загрузить пакет шаблонов из архива (.zip)")
        btn_imp_tpl.clicked.connect(self._import_templates)
        v3.addWidget(btn_exp_tpl)
        v3.addWidget(btn_imp_tpl)
        v3.addStretch()
        self.tabs.addTab(t3, "3. Пакет шаблонов документов")

        layout.addWidget(self.tabs)

        btns = QHBoxLayout()
        btn_reset = QPushButton("Сбросить по умолчанию")
        btn_reset.clicked.connect(self._reset_defaults)
        btn_save = QPushButton("💾 Сохранить настройки")
        btn_save.setObjectName("successBtn")
        btn_save.clicked.connect(self._save)
        btns.addWidget(btn_reset)
        btns.addStretch()
        btns.addWidget(btn_save)
        layout.addLayout(btns)

    def _load_values(self):
        """Загружает текущие параметры из app_settings.json и карточки сотрудника."""
        s = SettingsService.load()
        self.exp_ed.setText(s.get("export_dir", ""))
        self.page_cb.setCurrentText(s.get("page_size", "A4"))
        idx_o = self.orient_cb.findData(s.get("orientation", "portrait"))
        if idx_o >= 0:
            self.orient_cb.setCurrentIndex(idx_o)
        self.m_left.setValue(float(s.get("margin_left_mm", 30.0)))
        self.m_right.setValue(float(s.get("margin_right_mm", 15.0)))
        self.m_top.setValue(float(s.get("margin_top_mm", 20.0)))
        self.m_bottom.setValue(float(s.get("margin_bottom_mm", 20.0)))
        self.font_cb.setCurrentText(s.get("font_name", "Times New Roman"))
        self.font_sz.setValue(int(s.get("font_size_pt", 14)))

        self.pg_host.setText(s.get("pg_host", "127.0.0.1"))
        self.pg_port.setValue(int(s.get("pg_port", 5432)))
        self.pg_db.setText(s.get("pg_db", "arm_db"))
        self.pg_user.setText(s.get("pg_user", "arm_user"))
        self.pg_pass.setText(s.get("pg_password", "arm_pass"))

        idx_u = self.upd_type.findData(s.get("update_source_type", "http"))
        if idx_u >= 0:
            self.upd_type.setCurrentIndex(idx_u)
        self.upd_path.setText(s.get("update_source_path", ""))
        self.upd_auto.setChecked(bool(s.get("auto_check_updates", True)))

        emp = self.current_user.employee
        if emp:
            if emp.prosecutor_department_id:
                idx_p = self.proc_cb.findData(emp.prosecutor_department_id)
                if idx_p >= 0:
                    self.proc_cb.setCurrentIndex(idx_p)
            self.proc_fio_ed.setText(emp.prosecutor_fio or "")
            if emp.court_department_id:
                idx_c = self.court_cb.findData(emp.court_department_id)
                if idx_c >= 0:
                    self.court_cb.setCurrentIndex(idx_c)
            self.court_fio_ed.setText(emp.court_head_fio or "")

    def _choose_export_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Выберите папку для сохранения дел", self.exp_ed.text())
        if d:
            self.exp_ed.setText(d)

    def _save(self):
        """Сохраняет параметры оформления, сервера БД, обновлений и привязки прокуратуры/суда."""
        SettingsService.save({
            "export_dir": self.exp_ed.text().strip(),
            "page_size": self.page_cb.currentText(),
            "orientation": self.orient_cb.currentData(),
            "margin_left_mm": self.m_left.value(),
            "margin_right_mm": self.m_right.value(),
            "margin_top_mm": self.m_top.value(),
            "margin_bottom_mm": self.m_bottom.value(),
            "font_name": self.font_cb.currentText().strip(),
            "font_size_pt": self.font_sz.value(),
            "pg_host": self.pg_host.text().strip(),
            "pg_port": self.pg_port.value(),
            "pg_db": self.pg_db.text().strip(),
            "pg_user": self.pg_user.text().strip(),
            "pg_password": self.pg_pass.text(),
            "update_source_type": self.upd_type.currentData(),
            "update_source_path": self.upd_path.text().strip(),
            "auto_check_updates": self.upd_auto.isChecked(),
        })
        self.db_mgr.reconfigure_server(SettingsService.get_postgres_url())

        emp = self.current_user.employee
        if emp:
            emp.prosecutor_department_id = self.proc_cb.currentData()
            emp.prosecutor_fio = self.proc_fio_ed.text().strip() or None
            emp.court_department_id = self.court_cb.currentData()
            emp.court_head_fio = self.court_fio_ed.text().strip() or None
            self.session.merge(emp)
            self.session.commit()

        QMessageBox.information(self, "Настройки", "Настройки успешно сохранены.")
        self.accept()

    def _reset_defaults(self):
        SettingsService.reset_defaults()
        self._load_values()

    def _test_and_sync_pg(self):
        self._save()
        ok, msg = self.db_mgr.sync_databases()
        QMessageBox.information(self, "Синхронизация PostgreSQL", msg) if ok else QMessageBox.warning(self, "Ошибка подключения", msg)

    def _check_updates_now(self):
        has_u, msg, _ = UpdateService.check_for_updates()
        QMessageBox.information(self, "Проверка обновлений", msg)

    def _export_templates(self):
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить пакет шаблонов", "templates_pack.zip", "ZIP (*.zip)")
        if path:
            out, cnt = TemplatePackService.export_templates_zip(Path(path))
            QMessageBox.information(self, "Экспорт шаблонов", f"Выгружено шаблонов: {cnt}\nФайл: {out}")

    def _import_templates(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите архив шаблонов", "", "ZIP (*.zip)")
        if path:
            cnt = TemplatePackService.import_templates_zip(Path(path))
            QMessageBox.information(self, "Импорт шаблонов", f"Импортировано шаблонов: {cnt}.")
