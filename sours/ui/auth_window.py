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
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QTabWidget, QWidget,
    QLabel, QLineEdit, QComboBox, QCheckBox, QPushButton, QCompleter, QMessageBox
)
from PyQt5.QtCore import Qt

from sours.core.app_config import AppConfig
from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.department import Department
from sours.services.auth_service import AuthService

class AuthWindow(QDialog):
    """Окно авторизации и регистрации сотрудников с живым поиском и созданием подразделения."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.db_mgr = DatabaseManager.instance()
        self.session = self.db_mgr.get_session()
        self.authenticated_user = None
        self.offline_mode = True
        self._dept_map: dict[str, str] = {}

        self.setWindowTitle(f"{AppConfig.APP_TITLE} v{AppConfig.APP_VERSION} — Вход в систему")
        self.resize(560, 460)
        self._init_ui()
        self._reload_departments()

    def _init_ui(self):
        """Создаёт вкладки входа и регистрации сотрудника."""
        layout = QVBoxLayout(self)

        title_lbl = QLabel(f"⚖️ {AppConfig.APP_TITLE} (версия {AppConfig.APP_VERSION})")
        title_lbl.setAlignment(Qt.AlignCenter)
        title_lbl.setStyleSheet("font-size: 16px; font-weight: bold; color: #1E3A8A; padding: 6px;")
        layout.addWidget(title_lbl)

        self.tabs = QTabWidget()

        # Вкладка 1: Вход
        t_login = QWidget()
        fl = QFormLayout(t_login)
        self.login_ed = QLineEdit()
        self.login_ed.setPlaceholderText("Введите логин (по умолчанию: admin)")
        self.pass_ed = QLineEdit()
        self.pass_ed.setEchoMode(QLineEdit.Password)
        self.pass_ed.setPlaceholderText("Введите пароль")
        self.pass_ed.returnPressed.connect(self._do_login)

        self.offline_chk = QCheckBox("Автономный режим (локальная база SQLite без подключения к серверу)")
        self.offline_chk.setChecked(True)

        btn_login = QPushButton("🔐 Войти в программу")
        btn_login.setObjectName("primaryBtn")
        btn_login.clicked.connect(self._do_login)

        fl.addRow("Логин:", self.login_ed)
        fl.addRow("Пароль:", self.pass_ed)
        fl.addRow("", self.offline_chk)
        fl.addRow("", btn_login)
        self.tabs.addTab(t_login, "Вход в систему")

        # Вкладка 2: Регистрация сотрудника
        t_reg = QWidget()
        fr = QFormLayout(t_reg)

        self.reg_last = QLineEdit()
        self.reg_first = QLineEdit()
        self.reg_mid = QLineEdit()
        self.reg_rank = QLineEdit()
        self.reg_rank.setPlaceholderText("напр. капитан юстиции")
        self.reg_pos = QLineEdit()
        self.reg_pos.setPlaceholderText("напр. старший следователь")

        self.reg_role = QComboBox()
        for r_code in ("investigator", "inquirer", "chief"):
            self.reg_role.addItem(LabelsRu.user_role(r_code), r_code)

        # Поле выбора подразделения с живой фильтрацией и кнопкой создания
        dept_row = QHBoxLayout()
        self.dept_cb = QComboBox()
        self.dept_cb.setEditable(True)
        self.dept_cb.setInsertPolicy(QComboBox.NoInsert)
        self.dept_cb.lineEdit().setPlaceholderText("Начните вводить название следственного отдела / ОД...")

        btn_new_dept = QPushButton("➕ Создать отдел")
        btn_new_dept.setToolTip("Добавить новое подразделение, если оно отсутствует в списке")
        btn_new_dept.clicked.connect(self._open_create_department)
        dept_row.addWidget(self.dept_cb, stretch=1)
        dept_row.addWidget(btn_new_dept)

        self.reg_login = QLineEdit()
        self.reg_pass = QLineEdit()
        self.reg_pass.setEchoMode(QLineEdit.Password)

        btn_reg = QPushButton("📝 Зарегистрировать сотрудника")
        btn_reg.setObjectName("successBtn")
        btn_reg.clicked.connect(self._do_register)

        fr.addRow("Фамилия *:", self.reg_last)
        fr.addRow("Имя *:", self.reg_first)
        fr.addRow("Отчество:", self.reg_mid)
        fr.addRow("Специальное звание:", self.reg_rank)
        fr.addRow("Должность *:", self.reg_pos)
        fr.addRow("Роль в системе:", self.reg_role)
        fr.addRow("Подразделение *:", dept_row)
        fr.addRow("Логин *:", self.reg_login)
        fr.addRow("Пароль *:", self.reg_pass)
        fr.addRow("", btn_reg)
        self.tabs.addTab(t_reg, "Регистрация сотрудника")

        layout.addWidget(self.tabs)

    def _reload_departments(self, select_id: str | None = None):
        """Загружает подразделения предварительного следствия и дознания (исключая прокуратуры и суды)."""
        depts = self.session.query(Department).filter(
            Department.is_deleted.is_(False),
            Department.agency_type.notin_(("prosecutor", "court")),
        ).order_by(Department.name.asc()).all()

        self._dept_map.clear()
        self.dept_cb.clear()
        names = []
        for d in depts:
            label = f"{d.name} ({LabelsRu.agency_type(d.agency_type)})"
            self._dept_map[label] = d.id
            self.dept_cb.addItem(label, d.id)
            names.append(label)

        comp = QCompleter(names, self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        self.dept_cb.setCompleter(comp)

        if select_id:
            idx = self.dept_cb.findData(select_id)
            if idx >= 0:
                self.dept_cb.setCurrentIndex(idx)
        else:
            self.dept_cb.setCurrentIndex(-1)
            self.dept_cb.lineEdit().clear()

    def _open_create_department(self):
        """Открывает модальный диалог создания нового следственного подразделения / органа дознания."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Создание нового подразделения")
        dlg.resize(500, 230)
        f = QFormLayout(dlg)

        name_ed = QLineEdit(self.dept_cb.currentText().strip())
        short_ed = QLineEdit()
        ag_cb = QComboBox()
        for ag_code in ("ovd_investigation", "ovd_inquiry", "sk_rf", "fsb", "fssp", "mchs"):
            ag_cb.addItem(LabelsRu.agency_type(ag_code), ag_code)
        addr_ed = QLineEdit()

        ok_b = QPushButton("💾 Создать подразделение")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Полное наименование *:", name_ed)
        f.addRow("Краткое наименование:", short_ed)
        f.addRow("Ведомство *:", ag_cb)
        f.addRow("Адрес дислокации:", addr_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and name_ed.text().strip():
            full_n = name_ed.text().strip()
            new_d = Department(
                name=full_n,
                short_name=short_ed.text().strip() or full_n[:120],
                agency_type=ag_cb.currentData(),
                address=addr_ed.text().strip() or None,
            )
            self.session.add(new_d)
            self.session.commit()
            self._reload_departments(select_id=new_d.id)

    def _do_login(self):
        """Проверяет учётные данные пользователя и выполняет синхронизацию при сетевом входе."""
        self.offline_mode = self.offline_chk.isChecked()
        if not self.offline_mode:
            ok_s, msg_s = self.db_mgr.sync_databases()
            if not ok_s:
                QMessageBox.warning(self, "Сетевой режим", msg_s)
                self.offline_mode = True

        user, msg = AuthService.authenticate(self.session, self.login_ed.text(), self.pass_ed.text())
        if not user:
            QMessageBox.warning(self, "Ошибка входа", msg)
            return

        self.authenticated_user = user
        self.accept()

    def _do_register(self):
        """Регистрирует нового сотрудника с обязательным выбором существующего подразделения."""
        last_n = self.reg_last.text().strip()
        first_n = self.reg_first.text().strip()
        pos_n = self.reg_pos.text().strip()
        if not last_n or not first_n or not pos_n:
            QMessageBox.warning(self, "Проверка", "Заполните обязательные поля: Фамилия, Имя и Должность.")
            return

        entered_dept = self.dept_cb.currentText().strip()
        dept_id = self._dept_map.get(entered_dept) or self.dept_cb.currentData()
        if not dept_id:
            ans = QMessageBox.question(
                self,
                "Подразделение не найдено",
                "Указанное подразделение отсутствует в справочнике.\nСоздать новое подразделение сейчас?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if ans == QMessageBox.Yes:
                self._open_create_department()
            return

        role_code = self.reg_role.currentData()
        ok, msg = AuthService.register_user(
            self.session,
            login=self.reg_login.text(),
            password=self.reg_pass.text(),
            role=role_code,
            new_emp_data={
                "last_name": last_n,
                "first_name": first_n,
                "middle_name": self.reg_mid.text().strip() or None,
                "rank": self.reg_rank.text().strip() or None,
                "position": pos_n,
                "department_id": dept_id,
                "is_head": role_code == "chief",
                "can_approve": role_code == "chief",
            },
        )
        if not ok:
            QMessageBox.warning(self, "Ошибка регистрации", msg)
            return

        QMessageBox.information(self, "Регистрация выполнена", msg)
        self.tabs.setCurrentIndex(0)
        self.login_ed.setText(self.reg_login.text().strip())
