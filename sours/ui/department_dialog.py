#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 17.12.2026
Last_edit: 20.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import shutil
from pathlib import Path
from typing import Optional
from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox
from sqlalchemy.orm import Session

from sours.core.app_config import AppConfig
from sours.core.audit_logger import AuditLogger
from sours.core.labels_ru import LabelsRu
from sours.models.department import Department
from sours.models.employee import Employee
from sours.ui.department_dialog_ui import Ui_DepartmentDialog

class DepartmentDialog(QDialog):
    """Расширенная карточка подразделения с настройками углового штампа и геральдического знака."""

    def __init__(
        self,
        session: Session,
        employee_id: Optional[str],
        edit_dept: Optional[Department] = None,
        default_parent_id: Optional[str] = None,
        parent=None,
    ):
        """Инициализирует карточку подразделения и заполняет справочники подчинения, кадров, прокуратур и судов."""
        super().__init__(parent)
        self.ui = Ui_DepartmentDialog()
        self.ui.setupUi(self)
        self.session = session
        self.employee_id = employee_id
        self.edit_dept = edit_dept
        self.default_parent_id = default_parent_id

        self.setWindowTitle(
            f"Редактирование подразделения: {edit_dept.short_name or edit_dept.name}"
            if edit_dept else "Добавление подчинённого подразделения / органа"
        )
        self._bind_controls()
        if edit_dept:
            self._load_dept(edit_dept)
        elif default_parent_id:
            idx_p = self.ui.parent_cb.findData(default_parent_id)
            if idx_p >= 0:
                self.ui.parent_cb.setCurrentIndex(idx_p)
                self._sync_agency_from_parent()

    def _bind_controls(self):
        """Заполняет выпадающие списки и привязывает обработчики геральдического знака и сохранения."""
        for code in (
            "sk_rf", "ovd_investigation", "ovd_inquiry", "fsb_investigation",
            "fssp_inquiry", "mchs_inquiry", "prosecutor", "court", "other",
        ):
            self.ui.type_cb.addItem(LabelsRu.agency_type(code), code)

        all_depts = (
            self.session.query(Department)
            .filter(Department.is_deleted.is_(False))
            .order_by(Department.is_root_system.desc(), Department.name.asc())
            .all()
        )
        for d in all_depts:
            if self.edit_dept and d.id == self.edit_dept.id:
                continue
            self.ui.parent_cb.addItem(d.short_name or d.name, d.id)

        self.ui.chief_cb.addItem("— Не назначен —", None)
        emps = (
            self.session.query(Employee)
            .filter(Employee.is_deleted.is_(False))
            .order_by(Employee.last_name.asc(), Employee.first_name.asc())
            .all()
        )
        for e in emps:
            self.ui.chief_cb.addItem(f"{e.full_name} ({e.position})", e.id)

        self.ui.pros_cb.addItem("— Не выбрана (из Настроек) —", None)
        self.ui.court_cb.addItem("— Не выбран (из Настроек) —", None)
        for d in all_depts:
            if d.is_root_system:
                continue
            lbl = d.short_name or d.name
            if d.agency_type == "prosecutor" or "прокурат" in d.name.lower():
                self.ui.pros_cb.addItem(lbl, d.id)
            if d.agency_type == "court" or "суд" in d.name.lower():
                self.ui.court_cb.addItem(lbl, d.id)

        self.ui.parent_cb.currentIndexChanged.connect(self._sync_agency_from_parent)
        self.ui.btn_emb_pick.clicked.connect(self._pick_emblem_file)
        self.ui.btn_emb_clear.clicked.connect(lambda: self.ui.emblem_ed.clear())
        self.ui.ok_b.clicked.connect(self._save)

    def _pick_emblem_file(self):
        """Позволяет выбрать изображение геральдического знака (.png/.jpg) и копирует его в data/emblems/."""
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "Выбор геральдического знака для углового штампа",
            "",
            "Изображения (*.png *.jpg *.jpeg *.bmp)",
        )
        if not path_str:
            return
        src = Path(path_str)
        emblems_dir = AppConfig.DATA_DIR / "emblems"
        emblems_dir.mkdir(parents=True, exist_ok=True)
        dst = emblems_dir / src.name
        if src.resolve() != dst.resolve():
            shutil.copy2(str(src), str(dst))
        self.ui.emblem_ed.setText(f"data/emblems/{dst.name}")

    def _sync_agency_from_parent(self):
        """Наследует тип ведомства от выбранного вышестоящего органа при создании нового отдела."""
        if self.edit_dept is not None:
            return
        pid = self.ui.parent_cb.currentData()
        if not pid:
            return
        p_obj = self.session.query(Department).filter(Department.id == pid).first()
        if p_obj and p_obj.agency_type:
            idx = self.ui.type_cb.findData(p_obj.agency_type)
            if idx >= 0:
                self.ui.type_cb.setCurrentIndex(idx)

    def _load_dept(self, d: Department):
        """Загружает реквизиты подразделения и параметры углового штампа в поля формы."""
        if d.parent_id:
            idx_p = self.ui.parent_cb.findData(d.parent_id)
            if idx_p >= 0:
                self.ui.parent_cb.setCurrentIndex(idx_p)
        self.ui.name_ed.setText(d.name or "")
        self.ui.short_ed.setText(d.short_name or "")
        idx_t = self.ui.type_cb.findData(d.agency_type)
        if idx_t >= 0:
            self.ui.type_cb.setCurrentIndex(idx_t)
        if d.chief_employee_id:
            idx_c = self.ui.chief_cb.findData(d.chief_employee_id)
            if idx_c >= 0:
                self.ui.chief_cb.setCurrentIndex(idx_c)
        if d.prosecutor_dept_id:
            idx_pr = self.ui.pros_cb.findData(d.prosecutor_dept_id)
            if idx_pr >= 0:
                self.ui.pros_cb.setCurrentIndex(idx_pr)
        if d.court_dept_id:
            idx_ct = self.ui.court_cb.findData(d.court_dept_id)
            if idx_ct >= 0:
                self.ui.court_cb.setCurrentIndex(idx_ct)

        self.ui.addr_ed.setText(d.postal_address or "")
        self.ui.phone_ed.setText(d.phone or "")
        self.ui.email_ed.setText(d.email or "")
        self.ui.web_ed.setText(d.website or "")
        self.ui.info_ed.setPlainText(d.extra_info or "")

        self.ui.has_stamp_chk.setChecked(bool(getattr(d, "has_corner_stamp", False)))
        self.ui.emblem_ed.setText(getattr(d, "heraldic_image_path", "") or "")
        self.ui.st_short_chk.setChecked(bool(getattr(d, "stamp_show_short_name", True)))
        self.ui.st_subdiv_chk.setChecked(bool(getattr(d, "stamp_show_subdivision", False)))
        self.ui.st_web_chk.setChecked(bool(getattr(d, "stamp_show_website", True)))
        self.ui.st_email_chk.setChecked(bool(getattr(d, "stamp_show_email", True)))
        self.ui.st_phone_chk.setChecked(bool(getattr(d, "stamp_show_phone", True)))

    def _save(self):
        """Сохраняет подразделение и настройки его углового штампа в базе данных."""
        full_name = self.ui.name_ed.text().strip()
        if not full_name:
            QMessageBox.warning(self, "Проверка", "Укажите полное наименование подразделения.")
            return
        parent_id = self.ui.parent_cb.currentData()
        if not parent_id:
            QMessageBox.warning(self, "Проверка", "Выберите вышестоящий орган в иерархии подчинения.")
            return

        fields_data = {
            "name": full_name,
            "short_name": self.ui.short_ed.text().strip() or full_name,
            "agency_type": self.ui.type_cb.currentData(),
            "parent_id": parent_id,
            "chief_employee_id": self.ui.chief_cb.currentData(),
            "prosecutor_dept_id": self.ui.pros_cb.currentData(),
            "court_dept_id": self.ui.court_cb.currentData(),
            "postal_address": self.ui.addr_ed.text().strip() or None,
            "phone": self.ui.phone_ed.text().strip() or None,
            "email": self.ui.email_ed.text().strip() or None,
            "website": self.ui.web_ed.text().strip() or None,
            "extra_info": self.ui.info_ed.toPlainText().strip() or None,
            "has_corner_stamp": self.ui.has_stamp_chk.isChecked(),
            "heraldic_image_path": self.ui.emblem_ed.text().strip() or None,
            "stamp_show_short_name": self.ui.st_short_chk.isChecked(),
            "stamp_show_subdivision": self.ui.st_subdiv_chk.isChecked(),
            "stamp_show_website": self.ui.st_web_chk.isChecked(),
            "stamp_show_email": self.ui.st_email_chk.isChecked(),
            "stamp_show_phone": self.ui.st_phone_chk.isChecked(),
        }

        if self.edit_dept is None:
            dept = Department(is_root_system=False, **fields_data)
            self.session.add(dept)
            self.session.flush()
            AuditLogger.log_create(self.session, dept, self.employee_id)
        else:
            if self.edit_dept.is_root_system:
                QMessageBox.warning(self, "Защита", "Основные корневые ветки органов РФ изменять запрещено.")
                return
            for k, v in fields_data.items():
                setattr(self.edit_dept, k, v)
            AuditLogger.log_update(self.session, self.edit_dept, self.employee_id)

        self.session.commit()
        self.accept()
