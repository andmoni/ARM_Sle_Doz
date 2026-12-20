#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 17.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from pathlib import Path
from PyQt5.QtWidgets import (
    QDialog, QTreeWidgetItem, QTableWidgetItem, QMenu, QFileDialog, QMessageBox
)
from PyQt5.QtGui import QFont, QBrush, QColor
from PyQt5.QtCore import Qt

from sours.core.audit_logger import AuditLogger
from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.employee import Employee
from sours.models.department import Department
from sours.models.criminal_case import CriminalCase
from sours.services.departments_seeder import DepartmentsSeeder
from sours.ui.directories_window_ui import Ui_DirectoriesWindow
from sours.ui.ui_helpers import configure_table

class DirectoriesWindow(QDialog):
    """Окно справочников: иерархическое дерево органов РФ, импорт/экспорт и кадровый учёт."""

    def __init__(self, current_user: User, parent=None):
        """Инициализирует окно справочников и загружает дерево подразделений и список сотрудников."""
        super().__init__(parent)
        self.ui = Ui_DirectoriesWindow()
        self.ui.setupUi(self)

        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()

        DepartmentsSeeder.seed_defaults(self.session)
        self._bind_controls()
        self._reload_departments_tree()
        self._reload_employees()

    def _bind_controls(self):
        """Привязывает обработчики кнопок, поиска, контекстного меню дерева и двойного клика."""
        configure_table(
            self.ui.emp_tbl,
            ["ФИО сотрудника", "Должность", "Звание", "Подразделение", "Логин", "Роль", "Статус УЗ"],
            stretch_col=0,
            selectable_rows=True,
        )

        # Кнопки и события вкладки 1: дерево подразделений
        self.ui.btn_add_dept.clicked.connect(self._add_department)
        self.ui.btn_edit_dept.clicked.connect(self._edit_department)
        self.ui.btn_del_dept.clicked.connect(self._delete_department)
        self.ui.dept_search_ed.textChanged.connect(self._filter_departments_tree)
        self.ui.btn_imp_depts.clicked.connect(self._import_departments)
        self.ui.btn_exp_depts.clicked.connect(self._export_departments)

        self.ui.dept_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.ui.dept_tree.customContextMenuRequested.connect(self._show_tree_context_menu)
        self.ui.dept_tree.itemDoubleClicked.connect(self._on_tree_item_double_clicked)

        # Кнопки вкладки 2: сотрудники и справочник тегов
        self.ui.btn_add_emp.clicked.connect(self._add_employee)
        self.ui.btn_toggle_user.clicked.connect(self._toggle_user_active)
        self.ui.btn_tags.clicked.connect(self._open_template_tags)

        self.ui.btn_doc_titles.clicked.connect(self._open_doc_titles)
        self.ui.btn_uk_cats.clicked.connect(self._open_uk_categories)

    def _reload_departments_tree(self):
        """Строит дерево органов сверху вниз, сворачивает его и раскрывает только ветку текущего сотрудника."""
        self.ui.dept_tree.clear()
        depts = (
            self.session.query(Department)
            .filter(Department.is_deleted.is_(False))
            .order_by(Department.is_root_system.desc(), Department.name.asc())
            .all()
        )

        children_map: dict[str | None, list[Department]] = {}
        for d in depts:
            children_map.setdefault(d.parent_id, []).append(d)

        root_font = QFont()
        root_font.setBold(True)
        items_by_id: dict[str, QTreeWidgetItem] = {}

        def _build_node(dept_obj: Department, parent_widget_item=None):
            chief_txt = dept_obj.chief_employee.full_name if dept_obj.chief_employee else "—"
            contacts = " | ".join(x for x in (dept_obj.postal_address, dept_obj.phone) if x) or "—"
            node = QTreeWidgetItem([
                dept_obj.name,
                dept_obj.short_name or "—",
                chief_txt,
                contacts,
            ])
            node.setData(0, Qt.UserRole, dept_obj.id)
            node.setData(0, Qt.UserRole + 1, bool(dept_obj.is_root_system))

            if dept_obj.is_root_system:
                node.setFont(0, root_font)
                node.setForeground(0, QBrush(QColor("#1E3A8A")))

            if parent_widget_item is None:
                self.ui.dept_tree.addTopLevelItem(node)
            else:
                parent_widget_item.addChild(node)

            items_by_id[dept_obj.id] = node
            for child in children_map.get(dept_obj.id, []):
                _build_node(child, node)

        for root_dept in children_map.get(None, []):
            _build_node(root_dept, None)

        # По умолчанию всё дерево свёрнуто; раскрываем только цепочку ветки текущего сотрудника
        self.ui.dept_tree.collapseAll()
        user_dept_id = (
            self.current_user.employee.department_id
            if (self.current_user and self.current_user.employee) else None
        )
        chain_ids = DepartmentsSeeder.get_ancestor_chain_ids(self.session, user_dept_id)
        for cid in chain_ids:
            tree_it = items_by_id.get(cid)
            if tree_it:
                tree_it.setExpanded(True)
        if chain_ids and chain_ids[-1] in items_by_id:
            target_it = items_by_id[chain_ids[-1]]
            self.ui.dept_tree.setCurrentItem(target_it)
            self.ui.dept_tree.scrollToItem(target_it)

        self.ui.dept_tree.resizeColumnToContents(0)
        self.ui.dept_tree.resizeColumnToContents(1)

    def _filter_departments_tree(self):
        """Фильтрует дерево подразделений по поисковому запросу и раскрывает найденные ветки."""
        q = self.ui.dept_search_ed.text().strip().lower()

        def _filter_node(item: QTreeWidgetItem) -> bool:
            row_text = " ".join(item.text(c).lower() for c in range(4))
            self_match = (q in row_text) if q else True
            child_match = False
            for idx in range(item.childCount()):
                if _filter_node(item.child(idx)):
                    child_match = True
            visible = self_match or child_match
            item.setHidden(not visible)
            if q and child_match:
                item.setExpanded(True)
            return visible

        for i in range(self.ui.dept_tree.topLevelItemCount()):
            _filter_node(self.ui.dept_tree.topLevelItem(i))

        if not q:
            self._reload_departments_tree()

    def _show_tree_context_menu(self, pos):
        """Показывает контекстное меню дерева (на главных ветках доступно только добавление)."""
        item = self.ui.dept_tree.itemAt(pos)
        if not item:
            return
        self.ui.dept_tree.setCurrentItem(item)
        is_root = bool(item.data(0, Qt.UserRole + 1))

        menu = QMenu(self)
        act_add = menu.addAction("➕ Добавить подчинённое подразделение")
        act_edit = None
        act_del = None

        if not is_root:
            menu.addSeparator()
            act_edit = menu.addAction("✏️ Изменить данные подразделения")
            act_del = menu.addAction("🗑️ Удалить подразделение")

        chosen = menu.exec_(self.ui.dept_tree.viewport().mapToGlobal(pos))
        if chosen == act_add:
            self._add_department()
        elif act_edit and chosen == act_edit:
            self._edit_department()
        elif act_del and chosen == act_del:
            self._delete_department()

    def _on_tree_item_double_clicked(self, item: QTreeWidgetItem, _col: int):
        """Открывает карточку редактирования при двойном клике по любой подчинённой ветке."""
        if not item or bool(item.data(0, Qt.UserRole + 1)):
            return
        self._edit_department()

    def _add_department(self):
        """Открывает карточку создания подчинённого подразделения для выбранного узла дерева."""
        curr = self.ui.dept_tree.currentItem()
        parent_id = curr.data(0, Qt.UserRole) if curr else None
        if not parent_id and self.ui.dept_tree.topLevelItemCount() > 0:
            parent_id = self.ui.dept_tree.topLevelItem(0).data(0, Qt.UserRole)

        from sours.ui.department_dialog import DepartmentDialog
        emp_id = self.current_user.employee_id if self.current_user else None
        dlg = DepartmentDialog(self.session, emp_id, default_parent_id=parent_id, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            self._reload_departments_tree()

    def _edit_department(self):
        """Открывает карточку редактирования выбранного подчинённого подразделения."""
        curr = self.ui.dept_tree.currentItem()
        if not curr:
            return
        if bool(curr.data(0, Qt.UserRole + 1)):
            QMessageBox.information(self, "Защита структуры", "Основные корневые ветки органов РФ изменять нельзя.")
            return
        dept_id = curr.data(0, Qt.UserRole)
        dept = self.session.query(Department).filter(Department.id == dept_id).first()
        if not dept:
            return
        from sours.ui.department_dialog import DepartmentDialog
        emp_id = self.current_user.employee_id if self.current_user else None
        dlg = DepartmentDialog(self.session, emp_id, edit_dept=dept, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            self._reload_departments_tree()
            self._reload_employees()

    def _delete_department(self):
        """Удаляет выбранное подразделение после проверки отсутствия дочерних отделов, сотрудников и дел."""
        curr = self.ui.dept_tree.currentItem()
        if not curr:
            return
        if bool(curr.data(0, Qt.UserRole + 1)):
            QMessageBox.warning(self, "Защита структуры", "Основные корневые ветки органов РФ удалять запрещено.")
            return

        dept_id = curr.data(0, Qt.UserRole)
        dept = self.session.query(Department).filter(Department.id == dept_id).first()
        if not dept:
            return

        has_children = self.session.query(Department).filter(
            Department.parent_id == dept.id, Department.is_deleted.is_(False)
        ).count() > 0
        has_emps = self.session.query(Employee).filter(
            Employee.department_id == dept.id, Employee.is_deleted.is_(False)
        ).count() > 0

        has_cases = (
                self.session.query(CriminalCase)
                .join(Employee, CriminalCase.lead_investigator_id == Employee.id)
                .filter(Employee.department_id == dept.id, CriminalCase.is_deleted.is_(False))
                .count()
                > 0
        )

        if has_children or has_emps or has_cases:
            QMessageBox.warning(
                self,
                "Удаление невозможно",
                "Нельзя удалить подразделение, в котором есть подчинённые отделы, сотрудники или уголовные дела.",
            )
            return

        ans = QMessageBox.question(
            self, "Подтверждение удаления", f"Удалить подразделение «{dept.name}»?", QMessageBox.Yes | QMessageBox.No
        )
        if ans == QMessageBox.Yes:
            emp_id = self.current_user.employee_id if self.current_user else None
            AuditLogger.soft_delete(self.session, dept, emp_id)
            self.session.commit()
            self._reload_departments_tree()

    def _export_departments(self):
        """Выгружает справочник подразделений в файл .json или .csv для тиражирования по региону."""
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Экспорт справочника подразделений",
            "departments_region.json",
            "JSON-справочник (*.json);;CSV-таблица (*.csv)",
        )
        if not path_str:
            return
        cnt = DepartmentsSeeder.export_departments(self.session, Path(path_str))
        QMessageBox.information(self, "Экспорт завершён", f"Выгружено подчинённых подразделений: {cnt}")

    def _import_departments(self):
        """Импортирует структуру подразделений региона из файла .json или .csv."""
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "Импорт справочника подразделений",
            "",
            "Справочники подразделений (*.json *.csv)",
        )
        if not path_str:
            return
        cnt = DepartmentsSeeder.import_departments(self.session, Path(path_str))
        self._reload_departments_tree()
        QMessageBox.information(self, "Импорт завершён", f"Загружено / обновлено подразделений: {cnt}")

    def _reload_employees(self):
        """Загружает кадровый список сотрудников и учётных записей на вкладку 2."""
        emps = (
            self.session.query(Employee)
            .filter(Employee.is_deleted.is_(False))
            .order_by(Employee.last_name.asc(), Employee.first_name.asc())
            .all()
        )
        users_by_emp = {
            u.employee_id: u
            for u in self.session.query(User).filter(User.is_deleted.is_(False)).all()
            if u.employee_id
        }
        self.ui.emp_tbl.setRowCount(len(emps))
        for r, e in enumerate(emps):
            u = users_by_emp.get(e.id)
            it_fio = QTableWidgetItem(e.full_name)
            it_fio.setData(Qt.UserRole, e.id)
            dept_lbl = (e.department.short_name or e.department.name) if e.department else "—"
            self.ui.emp_tbl.setItem(r, 0, it_fio)
            self.ui.emp_tbl.setItem(r, 1, QTableWidgetItem(e.position or "—"))
            self.ui.emp_tbl.setItem(r, 2, QTableWidgetItem(e.rank or "—"))
            self.ui.emp_tbl.setItem(r, 3, QTableWidgetItem(dept_lbl))
            self.ui.emp_tbl.setItem(r, 4, QTableWidgetItem(u.login if u else "—"))
            self.ui.emp_tbl.setItem(r, 5, QTableWidgetItem(LabelsRu.user_role(u.role) if u else "—"))
            self.ui.emp_tbl.setItem(r, 6, QTableWidgetItem("Активна" if (u and u.is_active) else "Ожидает активации"))

    def _add_employee(self):
        """Открывает диалог регистрации нового сотрудника из раздела справочников."""
        from sours.ui.auth_window import AuthWindow
        dlg = AuthWindow(parent=self)
        dlg.ui.tabs.setCurrentIndex(1)
        if dlg.exec_() == QDialog.Accepted:
            self._reload_employees()

    def _toggle_user_active(self):
        """Активирует или блокирует учётную запись выбранного сотрудника (доступно руководителю и администратору)."""
        if self.current_user.role not in ("chief", "admin"):
            QMessageBox.warning(self, "Доступ ограничен", "Активировать учётные записи может только руководитель или администратор.")
            return
        row = self.ui.emp_tbl.currentRow()
        if row < 0:
            return
        emp_id = self.ui.emp_tbl.item(row, 0).data(Qt.UserRole)
        user_acc = (
            self.session.query(User)
            .filter(User.employee_id == emp_id, User.is_deleted.is_(False))
            .first()
        )
        if user_acc:
            user_acc.is_active = not bool(user_acc.is_active)
            AuditLogger.log_update(self.session, user_acc, self.current_user.employee_id)
            self.session.commit()
            self._reload_employees()

    def _open_template_tags(self):
        """Открывает справочник тегов (спецслов) для шаблонов документов .docx."""
        from sours.ui.template_tags_dialog import TemplateTagsDialog
        TemplateTagsDialog(parent=self).exec_()

    def _open_doc_titles(self):
        """Открывает справочник типовых наименований документов внутренней описи."""
        from sours.ui.document_titles_dialog import DocumentTitlesDialog
        DocumentTitlesDialog(parent=self).exec_()

    def _open_uk_categories(self):
        """Открывает справочник статей УК РФ, категорий тяжести и подследственности."""
        from sours.ui.uk_categories_dialog import UkCategoriesDialog
        UkCategoriesDialog(parent=self).exec_()
