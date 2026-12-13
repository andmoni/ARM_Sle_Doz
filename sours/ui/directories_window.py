#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import re
from PyQt5.QtWidgets import (
    QDialog, QTreeWidgetItem, QTableWidgetItem, QHeaderView,
    QFormLayout, QLineEdit, QComboBox, QPushButton, QMessageBox
)
from PyQt5.QtGui import QColor, QBrush, QFont
from PyQt5.QtCore import Qt

from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.department import Department
from sours.services.departments_seeder import DepartmentsSeeder
from sours.ui.directories_window_ui import Ui_DirectoriesWindow
from sours.ui.ui_helpers import configure_table

class DirectoriesWindow(QDialog):
    """Окно справочников: дерево ведомств, модерация учётных записей, статьи УК РФ и наименования описи."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.ui = Ui_DirectoriesWindow()
        self.ui.setupUi(self)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()

        self._bind_controls()
        self._reload_dept_tree()
        self._reload_users()

    def _bind_controls(self):
        """Настраивает дерево ведомств, таблицу пользователей и сигналы скомпилированной формы."""
        self.ui.dept_search.textChanged.connect(self._reload_dept_tree)
        self.ui.btn_add_d.clicked.connect(self._add_department)
        self.ui.btn_seed.setEnabled(self.current_user.role == "admin")
        self.ui.btn_seed.clicked.connect(self._seed_all_regions)

        self.ui.dept_tree.setHeaderLabels(["Наименование органа / подразделения", "Ведомство", "Адрес дислокации"])
        self.ui.dept_tree.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.ui.dept_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)

        self.ui.btn_act.setEnabled(self.current_user.role in ("chief", "admin"))
        self.ui.btn_act.clicked.connect(self._toggle_user_active)

        configure_table(
            self.ui.users_tbl,
            ["Логин", "ФИО сотрудника", "Должность", "Подразделение", "Роль", "Статус"],
            stretch_col=3,
        )

        self.ui.btn_uk.clicked.connect(self._open_uk_editor)
        self.ui.btn_titles.clicked.connect(self._open_titles_editor)

    @staticmethod
    def _extract_region_token(dept: Department | None) -> str:
        """Извлекает наименование субъекта РФ или код региона из карточки подразделения."""
        if not dept:
            return ""
        text = f"{dept.name or ''} {dept.address or ''}"
        m_code = re.search(r"Регион\s+(\d{2})", text)
        if m_code:
            return f"Регион {m_code.group(1)}"
        m_sub = re.search(
            r"((?:Республика|край|область|г\.|округ)[^,;\)\n]{2,40}|[А-ЯЁ][а-яё\-]+\s+(?:край|область|Республика))",
            text,
        )
        return m_sub.group(1).strip().lower() if m_sub else ""

    def _reload_dept_tree(self):
        """Строит дерево органов: ветка службы сотрудника развёрнута, органы его региона выведены первыми."""
        self.ui.dept_tree.clear()
        visible_depts = DepartmentsSeeder.get_visible_departments(self.session, self.current_user)
        q_low = self.ui.dept_search.text().strip().lower()

        emp = self.current_user.employee
        my_dept = emp.department if emp else None
        my_dept_id = my_dept.id if my_dept else None
        my_parent_id = my_dept.parent_department_id if my_dept else None
        my_agency = my_dept.agency_type if my_dept else ""
        my_region = self._extract_region_token(my_dept)

        by_parent: dict[str | None, list[Department]] = {}
        for d in visible_depts:
            if q_low and q_low not in d.name.lower() and q_low not in (d.address or "").lower():
                if d.parent_department_id is not None:
                    continue
            by_parent.setdefault(d.parent_department_id, []).append(d)

        def _sort_key(d: Department):
            is_my_region = 0
            if my_region:
                hay = f"{d.name or ''} {d.address or ''}".lower()
                if my_region.lower() in hay or d.id in (my_dept_id, my_parent_id):
                    is_my_region = -1
            return (is_my_region, d.name or "")

        def _attach_nodes(parent_id: str | None, parent_item: QTreeWidgetItem | None):
            for d in sorted(by_parent.get(parent_id, []), key=_sort_key):
                node = QTreeWidgetItem([d.name, LabelsRu.agency_type(d.agency_type), d.address or "—"])
                if d.id == my_dept_id:
                    f = QFont()
                    f.setBold(True)
                    node.setFont(0, f)
                    node.setBackground(0, QBrush(QColor("#DBEAFE")))

                if parent_item is None:
                    self.ui.dept_tree.addTopLevelItem(node)
                    is_my_branch = (
                        d.agency_type == my_agency
                        or (my_agency in ("ovd_investigation", "ovd_inquiry") and d.agency_type in ("ovd_investigation", "ovd_inquiry"))
                        or bool(q_low)
                    )
                    node.setExpanded(is_my_branch)
                else:
                    parent_item.addChild(node)
                    if d.id in (my_dept_id, my_parent_id) or bool(q_low):
                        node.setExpanded(True)

                _attach_nodes(d.id, node)

        _attach_nodes(None, None)

    def _add_department(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Добавление нового органа / подразделения")
        dlg.resize(500, 230)
        f = QFormLayout(dlg)
        name_ed = QLineEdit()
        short_ed = QLineEdit()
        ag_cb = QComboBox()
        for ag_code in ("ovd_investigation", "ovd_inquiry", "sk_rf", "fsb", "fssp", "mchs", "prosecutor", "court"):
            ag_cb.addItem(LabelsRu.agency_type(ag_code), ag_code)
        addr_ed = QLineEdit()
        ok_b = QPushButton("💾 Сохранить")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Полное наименование *:", name_ed)
        f.addRow("Краткое наименование:", short_ed)
        f.addRow("Ведомство:", ag_cb)
        f.addRow("Адрес:", addr_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and name_ed.text().strip():
            fn = name_ed.text().strip()
            self.session.add(Department(
                name=fn,
                short_name=short_ed.text().strip() or fn[:120],
                agency_type=ag_cb.currentData(),
                address=addr_ed.text().strip() or None,
            ))
            self.session.commit()
            self._reload_dept_tree()

    def _seed_all_regions(self):
        cnt = DepartmentsSeeder.seed_all_russia_departments(self.session)
        self._reload_dept_tree()
        QMessageBox.information(self, "Справочник обновлён", f"Добавлено новых органов и подразделений: {cnt}.")

    def _reload_users(self):
        users = self.session.query(User).filter(User.is_deleted.is_(False)).order_by(User.login.asc()).all()
        self.ui.users_tbl.setRowCount(len(users))
        for r, u in enumerate(users):
            it0 = QTableWidgetItem(u.login)
            it0.setData(Qt.UserRole, u.id)
            emp = u.employee
            self.ui.users_tbl.setItem(r, 0, it0)
            self.ui.users_tbl.setItem(r, 1, QTableWidgetItem(emp.full_name if emp else "—"))
            self.ui.users_tbl.setItem(r, 2, QTableWidgetItem(emp.position if emp else "—"))
            self.ui.users_tbl.setItem(r, 3, QTableWidgetItem(emp.department.name if (emp and emp.department) else "—"))
            self.ui.users_tbl.setItem(r, 4, QTableWidgetItem(LabelsRu.user_role(u.role)))
            self.ui.users_tbl.setItem(r, 5, QTableWidgetItem("Активен" if u.is_active else "Ожидает активации"))

    def _toggle_user_active(self):
        row = self.ui.users_tbl.currentRow()
        if row >= 0:
            uid = self.ui.users_tbl.item(row, 0).data(Qt.UserRole)
            u = self.session.query(User).filter(User.id == uid).first()
            if u and u.login != "admin":
                u.is_active = not u.is_active
                self.session.commit()
                self._reload_users()

    def _open_uk_editor(self):
        from sours.ui.uk_categories_dialog import UkCategoriesDialog
        UkCategoriesDialog(parent=self).exec_()

    def _open_titles_editor(self):
        from sours.ui.document_titles_dialog import DocumentTitlesDialog
        DocumentTitlesDialog(parent=self).exec_()
