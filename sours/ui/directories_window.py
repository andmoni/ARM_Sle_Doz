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
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget, QTreeWidget,
    QTreeWidgetItem, QPushButton, QLineEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QFormLayout, QComboBox, QMessageBox
)
from PyQt5.QtGui import QColor, QBrush, QFont
from PyQt5.QtCore import Qt

from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.department import Department
from sours.services.departments_seeder import DepartmentsSeeder

class DirectoriesWindow(QDialog):
    """Окно справочников: дерево ведомств, модерация учётных записей, статьи УК РФ и наименования описи."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.setWindowTitle("Справочники и администрирование системы")
        self.resize(1120, 680)
        self._init_ui()
        self._reload_dept_tree()
        self._reload_users()

    def _init_ui(self):
        """Создаёт вкладки дерева подразделений, модерации пользователей и редакторов JSON-справочников."""
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()

        # 1. Иерархическое дерево органов и подразделений
        t1 = QWidget()
        v1 = QVBoxLayout(t1)
        b1 = QHBoxLayout()

        self.dept_search = QLineEdit()
        self.dept_search.setPlaceholderText("Поиск органа по наименованию или региону...")
        self.dept_search.textChanged.connect(self._reload_dept_tree)

        btn_add_d = QPushButton("➕ Добавить подразделение")
        btn_add_d.setObjectName("primaryBtn")
        btn_add_d.clicked.connect(self._add_department)

        btn_seed = QPushButton("🇷🇺 Загрузить органы всех 89 регионов РФ")
        btn_seed.setEnabled(self.current_user.role == "admin")
        btn_seed.clicked.connect(self._seed_all_regions)

        b1.addWidget(self.dept_search, stretch=1)
        b1.addWidget(btn_add_d)
        b1.addWidget(btn_seed)
        v1.addLayout(b1)

        self.dept_tree = QTreeWidget()
        self.dept_tree.setHeaderLabels(["Наименование органа / подразделения", "Ведомство", "Адрес дислокации"])
        self.dept_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        v1.addWidget(self.dept_tree)
        self.tabs.addTab(t1, "🏛️ Структура органов и подразделений")

        # 2. Пользователи и активация (для руководителя и администратора)
        t2 = QWidget()
        v2 = QVBoxLayout(t2)
        b2 = QHBoxLayout()
        btn_act = QPushButton("✅ Активировать / Заблокировать учётную запись")
        btn_act.setObjectName("successBtn")
        btn_act.setEnabled(self.current_user.role in ("chief", "admin"))
        btn_act.clicked.connect(self._toggle_user_active)
        b2.addWidget(btn_act)
        b2.addStretch()
        v2.addLayout(b2)

        self.users_tbl = QTableWidget(0, 6)
        self.users_tbl.setHorizontalHeaderLabels(["Логин", "ФИО сотрудника", "Должность", "Подразделение", "Роль", "Статус"])
        self.users_tbl.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.users_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.users_tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        v2.addWidget(self.users_tbl)
        self.tabs.addTab(t2, "👥 Сотрудники и учётные записи")

        # 3. Справочники УК РФ и внутренней описи
        t3 = QWidget()
        v3 = QVBoxLayout(t3)
        btn_uk = QPushButton("⚖️ Открыть редактор справочника статей УК РФ (7-значный код СССССЧЧ)")
        btn_uk.clicked.connect(self._open_uk_editor)
        btn_titles = QPushButton("📋 Открыть редактор справочника наименований документов описи (383 шаблона)")
        btn_titles.clicked.connect(self._open_titles_editor)
        v3.addWidget(btn_uk, alignment=Qt.AlignLeft)
        v3.addWidget(btn_titles, alignment=Qt.AlignLeft)
        v3.addStretch()
        self.tabs.addTab(t3, "📖 Классификаторы УК РФ и описи")

        layout.addWidget(self.tabs)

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
        self.dept_tree.clear()
        visible_depts = DepartmentsSeeder.get_visible_departments(self.session, self.current_user)
        q_low = self.dept_search.text().strip().lower()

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
            children = sorted(by_parent.get(parent_id, []), key=_sort_key)
            for d in children:
                node = QTreeWidgetItem([d.name, LabelsRu.agency_type(d.agency_type), d.address or "—"])
                if d.id == my_dept_id:
                    f = QFont()
                    f.setBold(True)
                    node.setFont(0, f)
                    node.setBackground(0, QBrush(QColor("#DBEAFE")))

                if parent_item is None:
                    self.dept_tree.addTopLevelItem(node)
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
        """Открывает диалог добавления нового подразделения в справочник."""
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
        """Загружает в справочник региональные органы по всем 89 субъектам РФ."""
        cnt = DepartmentsSeeder.seed_all_russia_departments(self.session)
        self._reload_dept_tree()
        QMessageBox.information(self, "Справочник обновлён", f"Добавлено новых органов и подразделений: {cnt}.")

    def _reload_users(self):
        """Загружает список учётных записей сотрудников с русскими наименованиями ролей и статусов."""
        users = self.session.query(User).filter(User.is_deleted.is_(False)).order_by(User.login.asc()).all()
        self.users_tbl.setRowCount(len(users))
        for r, u in enumerate(users):
            it0 = QTableWidgetItem(u.login)
            it0.setData(Qt.UserRole, u.id)
            emp = u.employee
            self.users_tbl.setItem(r, 0, it0)
            self.users_tbl.setItem(r, 1, QTableWidgetItem(emp.full_name if emp else "—"))
            self.users_tbl.setItem(r, 2, QTableWidgetItem(emp.position if emp else "—"))
            self.users_tbl.setItem(r, 3, QTableWidgetItem(emp.department.name if (emp and emp.department) else "—"))
            self.users_tbl.setItem(r, 4, QTableWidgetItem(LabelsRu.user_role(u.role)))
            self.users_tbl.setItem(r, 5, QTableWidgetItem("Активен" if u.is_active else "Ожидает активации"))

    def _toggle_user_active(self):
        """Активирует или блокирует выбранную учётную запись сотрудника."""
        row = self.users_tbl.currentRow()
        if row < 0:
            return
        uid = self.users_tbl.item(row, 0).data(Qt.UserRole)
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

