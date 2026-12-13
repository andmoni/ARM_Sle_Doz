#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import QDialog, QFormLayout, QLineEdit, QComboBox, QPushButton, QMessageBox

from sours.core.app_config import AppConfig
from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.department import Department
from sours.services.auth_service import AuthService
from sours.ui.auth_window_ui import Ui_AuthWindow
from sours.ui.ui_helpers import attach_completer

class AuthWindow(QDialog):
    """Окно авторизации и регистрации сотрудников с живым поиском подразделений и званий."""

    def __init__(self, parent=None):
        """Инициализирует форму входа/регистрации, загружает список подразделений и званий."""
        super().__init__(parent)
        self.ui = Ui_AuthWindow()
        self.ui.setupUi(self)

        self.db_mgr = DatabaseManager.instance()
        self.session = self.db_mgr.get_session()
        self.authenticated_user = None
        self.offline_mode = True
        self._dept_map: dict[str, str] = {}
        self._dept_agencies: dict[str, str] = {}

        self.setMinimumWidth(640)
        self.setWindowTitle(f"{AppConfig.APP_TITLE} v{AppConfig.APP_VERSION} — Вход в систему")
        self.ui.title_lbl.setText(f"⚖️ {AppConfig.APP_TITLE} (версия {AppConfig.APP_VERSION})")
        self.ui.title_lbl.setStyleSheet("font-size: 16px; font-weight: bold; color: #1E3A8A; padding: 6px;")

        self._bind_controls()
        self._reload_departments()
        self._update_rank_completer()

    def _bind_controls(self):
        """Привязывает обработчики сигналов скомпилированной формы входа и регистрации."""
        self.ui.pass_ed.returnPressed.connect(self._do_login)
        self.ui.btn_login.clicked.connect(self._do_login)
        self.ui.btn_reg.clicked.connect(self._do_register)
        self.ui.btn_new_dept.clicked.connect(self._open_create_department)

        for r_code in ("investigator", "inquirer", "chief"):
            self.ui.reg_role.addItem(LabelsRu.user_role(r_code), r_code)

        self.ui.dept_cb.setInsertPolicy(QComboBox.NoInsert)
        self.ui.dept_cb.lineEdit().setPlaceholderText("Начните вводить название следственного отдела / ОД...")
        self.ui.reg_role.currentIndexChanged.connect(self._update_rank_completer)
        self.ui.dept_cb.currentIndexChanged.connect(self._update_rank_completer)

    def _update_rank_completer(self):
        """Подбирает список специальных званий (юстиции / полиции / вн. службы) под роль и отдел."""
        role_code = self.ui.reg_role.currentData() or "investigator"
        dept_id = self._dept_map.get(self.ui.dept_cb.currentText().strip()) or self.ui.dept_cb.currentData()
        ag_type = self._dept_agencies.get(dept_id, "")
        ranks = LabelsRu.get_ranks_for_role(role_code, ag_type)
        attach_completer(self.ui.reg_rank, ranks)

    def _reload_departments(self, select_id: str | None = None):
        """Загружает подразделения предварительного следствия и дознания для выбора при регистрации."""
        depts = self.session.query(Department).filter(
            Department.is_deleted.is_(False),
            Department.agency_type.notin_(("prosecutor", "court")),
        ).order_by(Department.name.asc()).all()

        self._dept_map.clear()
        self._dept_agencies.clear()
        self.ui.dept_cb.clear()
        names = []
        for d in depts:
            label = f"{d.name} ({LabelsRu.agency_type(d.agency_type)})"
            self._dept_map[label] = d.id
            self._dept_agencies[d.id] = d.agency_type
            self.ui.dept_cb.addItem(label, d.id)
            names.append(label)

        attach_completer(self.ui.dept_cb.lineEdit(), names)
        if select_id:
            idx = self.ui.dept_cb.findData(select_id)
            if idx >= 0:
                self.ui.dept_cb.setCurrentIndex(idx)
        else:
            self.ui.dept_cb.setCurrentIndex(-1)
            self.ui.dept_cb.lineEdit().clear()

    def _open_create_department(self):
        """Открывает диалог создания нового следственного подразделения / органа дознания."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Создание нового подразделения")
        dlg.resize(520, 240)
        f = QFormLayout(dlg)

        name_ed = QLineEdit(self.ui.dept_cb.currentText().strip())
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
            self._update_rank_completer()

    def _do_login(self):
        """Проверяет учётные данные пользователя и выполняет синхронизацию при сетевом входе."""
        self.offline_mode = self.ui.offline_chk.isChecked()
        if not self.offline_mode:
            ok_s, msg_s = self.db_mgr.sync_databases()
            if not ok_s:
                QMessageBox.warning(self, "Сетевой режим", msg_s)
                self.offline_mode = True

        user, msg = AuthService.authenticate(self.session, self.ui.login_ed.text(), self.ui.pass_ed.text())
        if not user:
            QMessageBox.warning(self, "Ошибка входа", msg)
            return

        self.authenticated_user = user
        self.accept()

    def _do_register(self):
        """Регистрирует нового сотрудника с обязательным выбором существующего подразделения."""
        last_n = self.ui.reg_last.text().strip()
        first_n = self.ui.reg_first.text().strip()
        pos_n = self.ui.reg_pos.text().strip()
        if not last_n or not first_n or not pos_n:
            QMessageBox.warning(self, "Проверка", "Заполните обязательные поля: Фамилия, Имя и Должность.")
            return

        entered_dept = self.ui.dept_cb.currentText().strip()
        dept_id = self._dept_map.get(entered_dept) or self.ui.dept_cb.currentData()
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

        role_code = self.ui.reg_role.currentData()
        ok, msg = AuthService.register_user(
            self.session,
            login=self.ui.reg_login.text(),
            password=self.ui.reg_pass.text(),
            role=role_code,
            new_emp_data={
                "last_name": last_n,
                "first_name": first_n,
                "middle_name": self.ui.reg_mid.text().strip() or None,
                "rank": self.ui.reg_rank.text().strip() or None,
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
        self.ui.tabs.setCurrentIndex(0)
        self.ui.login_ed.setText(self.ui.reg_login.text().strip())
