#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 17.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import QDialog, QMessageBox

from sours.core.database_manager import DatabaseManager
from sours.models.department import Department
from sours.services.auth_service import AuthService
from sours.services.departments_seeder import DepartmentsSeeder
from sours.ui.auth_window_ui import Ui_AuthWindow
from sours.ui.ui_helpers import attach_completer
from sours.ui.app_icon_builder import AppIconBuilder

# Перечни званий по ведомственной принадлежности для умного комплитера
JUSTICE_RANKS = [
    "младший лейтенант юстиции", "лейтенант юстиции", "старший лейтенант юстиции",
    "капитан юстиции", "майор юстиции", "подполковник юстиции", "полковник юстиции",
    "генерал-майор юстиции", "генерал-лейтенант юстиции", "генерал-полковник юстиции",
]

POLICE_RANKS = [
    "младший лейтенант полиции", "лейтенант полиции", "старший лейтенант полиции",
    "капитан полиции", "майор полиции", "подполковник полиции", "полковник полиции",
]

INTERNAL_RANKS = [
    "младший лейтенант внутренней службы", "лейтенант внутренней службы",
    "старший лейтенант внутренней службы", "капитан внутренней службы",
    "майор внутренней службы", "подполковник внутренней службы", "полковник внутренней службы",
]

MILITARY_RANKS = [
    "младший лейтенант", "лейтенант", "старший лейтенант",
    "капитан", "майор", "подполковник", "полковник",
    "генерал-майор", "генерал-лейтенант", "генерал-полковник",
]

class AuthWindow(QDialog):
    """Окно авторизации, сетевой синхронизации и регистрации сотрудников с каскадным выбором отдела."""

    def __init__(self, parent=None):
        """Инициализирует окно входа и регистрации, настраивает списки ролей, ведомств и званий."""
        super().__init__(parent)
        self.ui = Ui_AuthWindow()
        self.ui.setupUi(self)

        self.session = DatabaseManager.instance().get_session()
        self.authenticated_user = None
        self.offline_mode = True

        self._bind_controls()

    def _bind_controls(self):
        """Подключает обработчики входа, регистрации, каскадного выбора подразделения и автоподбора званий."""

        app_icon = AppIconBuilder.get_app_icon()
        self.setWindowIcon(app_icon)
        self.ui.icon_lbl.setPixmap(app_icon.pixmap(64, 64))
        self.ui.offline_chk.setChecked(True)
        self.ui.btn_login.clicked.connect(self._do_login)

        self.ui.reg_role_cb.addItem("Следователь", "investigator")
        self.ui.reg_role_cb.addItem("Дознаватель", "inquirer")
        self.ui.reg_role_cb.addItem("Руководитель СО / ОД", "chief")

        self._init_register_departments()
        self._update_rank_completer()

        self.ui.reg_role_cb.currentIndexChanged.connect(self._update_rank_completer)
        self.ui.reg_root_cb.currentIndexChanged.connect(self._on_root_agency_changed)
        self.ui.btn_new_dept.clicked.connect(self._create_department_inline)
        self.ui.btn_reg.clicked.connect(self._do_register)

    def _init_register_departments(self):
        """Заполняет отрисованный в форме список головных органов (ведомств) и подчинённых отделов."""
        DepartmentsSeeder.seed_defaults(self.session)
        self.ui.reg_root_cb.clear()
        self.ui.reg_root_cb.addItem("— Все головные органы (ведомства) —", None)

        roots = (
            self.session.query(Department)
            .filter(Department.parent_id.is_(None), Department.is_deleted.is_(False))
            .order_by(Department.name.asc())
            .all()
        )
        for r in roots:
            self.ui.reg_root_cb.addItem(r.short_name or r.name, r.id)

        self._reload_reg_sub_departments()

    def _on_root_agency_changed(self):
        """Обновляет список подчинённых отделов и перечень званий при смене ведомства."""
        self._reload_reg_sub_departments()
        self._update_rank_completer()

    def _reload_reg_sub_departments(self):
        """Заполняет выпадающий список подчинённых подразделений для выбранного головного органа."""
        root_id = self.ui.reg_root_cb.currentData()
        all_depts = (
            self.session.query(Department)
            .filter(Department.is_deleted.is_(False))
            .order_by(Department.name.asc())
            .all()
        )
        by_id = {d.id: d for d in all_depts}

        def _belongs_to_root(dept_obj: Department) -> bool:
            if dept_obj.is_root_system:
                return False
            if not root_id:
                return True
            cur = dept_obj
            visited = set()
            while cur and cur.id not in visited:
                visited.add(cur.id)
                if cur.id == root_id:
                    return True
                cur = by_id.get(cur.parent_id) if cur.parent_id else None
            return False

        self.ui.reg_dept_cb.clear()
        for d in all_depts:
            if not _belongs_to_root(d):
                continue
            parent_short = (
                (by_id[d.parent_id].short_name or by_id[d.parent_id].name)
                if (d.parent_id and d.parent_id in by_id) else ""
            )
            label = f"{d.short_name or d.name} ({parent_short})" if parent_short else (d.short_name or d.name)
            self.ui.reg_dept_cb.addItem(label, d.id)

    def _update_rank_completer(self):
        """Подключает умный комплитер званий (воинских без добавки / юстиции / полиции / внутренней службы)."""
        role = self.ui.reg_role_cb.currentData()
        root_id = self.ui.reg_root_cb.currentData()
        root_txt = self.ui.reg_root_cb.currentText().lower()

        if not root_id:
            ranks = JUSTICE_RANKS + POLICE_RANKS + INTERNAL_RANKS + MILITARY_RANKS
        elif "фсб" in root_txt:
            ranks = MILITARY_RANKS
        elif any(k in root_txt for k in ("фссп", "мчс")):
            ranks = INTERNAL_RANKS
        elif role == "inquirer" and "мвд" in root_txt:
            ranks = POLICE_RANKS
        elif role == "inquirer" and "ск" not in root_txt:
            ranks = POLICE_RANKS + INTERNAL_RANKS
        else:
            ranks = JUSTICE_RANKS

        attach_completer(self.ui.reg_rank_ed, ranks)

    def _create_department_inline(self):
        """Открывает расширенную карточку создания нового подчинённого подразделения."""
        from sours.ui.department_dialog import DepartmentDialog
        default_parent = self.ui.reg_root_cb.currentData()
        dlg = DepartmentDialog(self.session, None, default_parent_id=default_parent, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            self._reload_reg_sub_departments()
            if self.ui.reg_dept_cb.count() > 0:
                self.ui.reg_dept_cb.setCurrentIndex(self.ui.reg_dept_cb.count() - 1)

    def _do_login(self):
        """Проверяет учётные данные пользователя и выполняет подключение к серверу в сетевом режиме."""
        login = self.ui.login_ed.text().strip()
        pwd = self.ui.pass_ed.text()
        if not login or not pwd:
            QMessageBox.warning(self, "Авторизация", "Введите логин и пароль сотрудника.")
            return

        self.offline_mode = self.ui.offline_chk.isChecked()
        if not self.offline_mode:
            db_mgr = DatabaseManager.instance()
            sync_fn = getattr(db_mgr, "sync_with_server", None) or getattr(db_mgr, "reconfigure_server", None)
            if callable(sync_fn):
                try:
                    res = sync_fn()
                    if isinstance(res, tuple) and not res[0]:
                        QMessageBox.warning(
                            self,
                            "Сетевая синхронизация",
                            f"Не удалось связаться с сервером PostgreSQL:\n{res[1]}\n"
                            "Вход будет выполнен по локальной базе данных.",
                        )
                except Exception as exc:
                    QMessageBox.warning(
                        self,
                        "Сетевая синхронизация",
                        f"Ошибка подключения к серверу PostgreSQL:\n{exc}\n"
                        "Вход будет выполнен по локальной базе данных.",
                    )

        user, err = AuthService.authenticate(self.session, login, pwd)
        if not user:
            QMessageBox.critical(self, "Ошибка входа", err)
            return

        self.authenticated_user = user
        self.accept()

    def _do_register(self):
        """Регистрирует нового сотрудника в выбранном подразделении и создаёт учётную запись."""
        fio = self.ui.reg_fio_ed.text().strip()
        login = self.ui.reg_login_ed.text().strip()
        pwd = self.ui.reg_pass_ed.text()
        dept_id = self.ui.reg_dept_cb.currentData()

        if not fio or not login or not pwd:
            QMessageBox.warning(self, "Регистрация", "Заполните ФИО, логин и пароль.")
            return
        if not dept_id:
            QMessageBox.warning(
                self,
                "Регистрация",
                "Выберите подчинённое подразделение (отдел / управление) или создайте его кнопкой «➕ Создать».",
            )
            return

        parts = fio.split()
        last_name = parts[0]
        first_name = parts[1] if len(parts) > 1 else ""
        middle_name = " ".join(parts[2:]) if len(parts) > 2 else ""

        ok, msg = AuthService.register_employee_user(
            self.session,
            {
                "last_name": last_name,
                "first_name": first_name,
                "middle_name": middle_name,
                "position": self.ui.reg_pos_ed.text().strip() or "следователь",
                "rank": self.ui.reg_rank_ed.text().strip(),
                "department_id": dept_id,
                "login": login,
                "password": pwd,
                "role": self.ui.reg_role_cb.currentData(),
            },
        )
        if not ok:
            QMessageBox.warning(self, "Регистрация", msg)
            return

        QMessageBox.information(self, "Регистрация завершена", msg)
        self.ui.tabs.setCurrentIndex(0)
        self.ui.login_ed.setText(login)
