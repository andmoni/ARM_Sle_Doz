#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import datetime, date, timedelta
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QLabel, QLineEdit, QDateTimeEdit, QDateEdit,
    QComboBox, QTextEdit, QPushButton, QMenu, QSpinBox, QCheckBox,
    QTableWidgetItem, QMessageBox
)
from PyQt5.QtGui import QColor, QBrush, QFont
from PyQt5.QtCore import Qt, QDateTime, QDate

from sours.core.audit_logger import AuditLogger
from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.employee import Employee
from sours.models.inspection_material import InspectionMaterial
from sours.models.work_plan import WorkPlan
from sours.models.case_inventory import CaseInventory
from sours.services.material_service import MaterialService
from sours.services.participant_service import ParticipantAndEvidenceService, STORAGE_CATEGORY_LABELS
from sours.services.inventory_service import InventoryService
from sours.services.docx_helper import DocxHelper
from sours.services.uk_jurisdiction_service import UkJurisdictionService
from sours.ui.material_card_window_ui import Ui_MaterialCardWindow
from sours.ui.ui_helpers import configure_table, open_file_in_os, bind_uk_selectors, attach_completer

class MaterialCardWindow(QDialog):
    """Карточка материала проверки КУСП (ст. 144–148 УПК РФ) с планом проверки и описью документов."""

    def __init__(self, material_id: str | None, current_user: User, parent=None):
        """Инициализирует карточку материала КУСП и загружает сведения при открытии существующего материала."""
        super().__init__(parent)
        self.ui = Ui_MaterialCardWindow()
        self.ui.setupUi(self)

        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.material = (
            self.session.query(InspectionMaterial).filter(InspectionMaterial.id == material_id).first()
            if material_id else None
        )
        self.setWindowTitle(
            f"Материал проверки КУСП № {self.material.kusp_number}" if self.material else "Новый материал проверки КУСП"
        )
        self._bind_controls()
        if self.material:
            self._reload_all()

    def _bind_controls(self):
        """Настраивает таблицы всех 6 вкладок с автошириной заголовков, меню решений и каскад УК РФ."""
        self.ui.banner.setStyleSheet(
            "background-color: #EFF6FF; color: #1E3A8A; padding: 8px 12px; "
            "border: 1px solid #BFDBFE; border-radius: 6px; font-weight: bold;"
        )
        self.ui.plan_progress_lbl.setStyleSheet("font-weight: bold; color: #1E3A8A;")
        self.ui.kusp_dt.setDateTime(QDateTime.currentDateTime())

        self.decision_menu = QMenu(self)
        self.act_ext_10 = self.decision_menu.addAction("⏳ Продлить срок проверки до 10 суток (ч. 3 ст. 144 УПК)")
        self.act_ext_30 = self.decision_menu.addAction("⏳ Продлить срок проверки до 30 суток (ч. 3 ст. 144 УПК)")
        self.decision_menu.addSeparator()
        self.act_cancel_refusal = self.decision_menu.addAction("🔄 Установить срок доп. проверки (отмена отказа в ВУД)")
        self.decision_menu.addSeparator()
        self.act_reassign = self.decision_menu.addAction("👤 Передать другому сотруднику")
        self.act_transfer = self.decision_menu.addAction("📨 Передать по подследственности (п. 3 ч. 1 ст. 145 УПК)")
        self.act_refuse = self.decision_menu.addAction("🚫 Отказать в возбуждении уголовного дела (ст. 148 УПК)")
        self.decision_menu.addSeparator()
        self.act_initiate = self.decision_menu.addAction("📁 Возбудить уголовное дело (ст. 146 УПК)")

        self.act_ext_10.triggered.connect(lambda: self._handle_decision("extend_10"))
        self.act_ext_30.triggered.connect(lambda: self._handle_decision("extend_30"))
        self.act_cancel_refusal.triggered.connect(self._open_cancel_refusal_dialog)
        self.act_reassign.triggered.connect(self._reassign_employee)
        self.act_transfer.triggered.connect(lambda: self._handle_decision("transfer"))
        self.act_refuse.triggered.connect(lambda: self._handle_decision("refuse"))
        self.act_initiate.triggered.connect(self._initiate_case_from_material)
        self.ui.btn_decision.setMenu(self.decision_menu)

        # Настройка таблиц всех вкладок с расчётом ширины заголовков по жирному тексту (+2 px)
        configure_table(self.ui.dec_tbl, ["Дата", "Решение", "Основание", "Новый срок", "Примечание"], stretch_col=4, selectable_rows=False)
        configure_table(self.ui.part_tbl, ["Статус", "ФИО", "Дата рожд.", "Адрес / телефон"], stretch_col=1, selectable_rows=False)
        configure_table(self.ui.insp_tbl, ["Вид осмотра", "Дата и время", "Место и результаты"], stretch_col=2, selectable_rows=False)
        configure_table(self.ui.ev_tbl, ["Предмет", "Категория хранения", "Статус"], stretch_col=0, selectable_rows=False)
        configure_table(self.ui.plan_tbl, ["Вып.", "Запланированная дата и время", "Мероприятие проверки", "Исполнитель"], stretch_col=2)
        configure_table(self.ui.files_tbl, ["Дата изменения", "Файл в папке КУСП", "Размер (байт)"], stretch_col=1, selectable_rows=False)
        configure_table(self.ui.inv_tbl, ["№ п/п", "Наименование документа", "Дата", "Листы", "Примечание"], stretch_col=1)

        self.ui.btn_save.clicked.connect(self._save_material)
        self.ui.btn_p.clicked.connect(self._add_participant)
        self.ui.btn_insp.clicked.connect(self._add_inspection)
        self.ui.btn_ev.clicked.connect(self._add_evidence)

        # Обработчики вкладки '4. План проверки'
        self.ui.btn_add_wp.clicked.connect(lambda: self._open_check_plan_dialog(None))
        self.ui.btn_edit_wp.clicked.connect(self._edit_check_plan_item)
        self.ui.btn_del_wp.clicked.connect(self._delete_check_plan_item)
        self.ui.btn_exp_wp.clicked.connect(self._export_check_plan_docx)
        self.ui.plan_tbl.itemChanged.connect(self._on_plan_check_changed)
        self.ui.plan_tbl.doubleClicked.connect(self._edit_check_plan_item)

        # Обработчики вкладок '5. Файлы материала' и '6. Опись документов'
        self.ui.files_tbl.doubleClicked.connect(self._open_file)
        self.ui.btn_add_inv.clicked.connect(self._add_inventory_item)
        self.ui.btn_up_inv.clicked.connect(lambda: self._move_inventory(-1))
        self.ui.btn_dn_inv.clicked.connect(lambda: self._move_inventory(1))
        self.ui.btn_inv_doc.clicked.connect(self._generate_inventory_docx)
        self.ui.inv_tbl.rows_reordered.connect(self._on_inventory_reordered)

        emp = self.current_user.employee
        ag = emp.department.agency_type if (emp and emp.department) else "ovd_investigation"
        bind_uk_selectors(self.ui.uk_art_cb, self.ui.uk_part_cb, self.ui.uk_all_chk, ag)
        self._update_decision_menu_state()

    def _update_decision_menu_state(self):
        """Блокирует повторное продление до 10 и 30 суток в одном цикле и ограничивает отмену отказа руководителю."""
        is_chief = self.current_user.role in ("chief", "admin")
        if not self.material:
            self.act_ext_10.setEnabled(False)
            self.act_ext_30.setEnabled(False)
            self.act_cancel_refusal.setEnabled(False)
            return
        used = MaterialService.get_current_cycle_extensions(self.material)
        in_active_check = self.material.status in ("in_check", "extended_10", "extended_30")
        self.act_ext_10.setEnabled(in_active_check and ("extend_10" not in used))
        self.act_ext_30.setEnabled(in_active_check and ("extend_30" not in used))
        self.act_cancel_refusal.setEnabled(is_chief and self.material.status == "refused")

    def _reload_all(self):
        """Загружает данные материала КУСП во все 6 вкладок с русскоязычной локализацией."""
        if not self.material:
            return
        self.session.refresh(self.material)
        self.setWindowTitle(f"Материал проверки КУСП № {self.material.kusp_number}")

        st_ru = LabelsRu.material_status(self.material.status)
        dl_s = self.material.check_deadline.strftime("%d.%m.%Y") if self.material.check_deadline else "—"
        self.ui.banner.setText(f"КУСП № {self.material.kusp_number} | Статус: {st_ru} | Срок проверки до: {dl_s}")
        self._update_decision_menu_state()

        self.ui.kusp_ed.setText(self.material.kusp_number)
        self.ui.kusp_dt.setDateTime(QDateTime(self.material.kusp_datetime))
        self.ui.grounds_ed.setText(self.material.check_grounds or "")
        self.ui.app_ed.setText(self.material.applicant or "")
        self.ui.place_ed.setText(self.material.crime_place or "")
        self.ui.uk_pts_ed.setText(self.material.uk_points or "")
        self.ui.sum_ed.setPlainText(self.material.summary or "")

        if self.material.uk_code:
            art, part = UkJurisdictionService.decode_uk_code(self.material.uk_code)
            idx_a = self.ui.uk_art_cb.findData(art)
            if idx_a < 0:
                self.ui.uk_all_chk.setChecked(True)
                idx_a = self.ui.uk_art_cb.findData(art)
            if idx_a >= 0:
                self.ui.uk_art_cb.setCurrentIndex(idx_a)
            idx_p = self.ui.uk_part_cb.findData(part)
            if idx_p >= 0:
                self.ui.uk_part_cb.setCurrentIndex(idx_p)

        # Вкладка 1: процессуальные решения
        decs = sorted([d for d in self.material.decisions if not d.is_deleted], key=lambda x: x.decision_date)
        self.ui.dec_tbl.setRowCount(len(decs))
        for r, d in enumerate(decs):
            self.ui.dec_tbl.setItem(r, 0, QTableWidgetItem(d.decision_date.strftime("%d.%m.%Y")))
            self.ui.dec_tbl.setItem(r, 1, QTableWidgetItem(LabelsRu.decision_type(d.decision_type)))
            self.ui.dec_tbl.setItem(r, 2, QTableWidgetItem(d.grounds_article or "—"))
            self.ui.dec_tbl.setItem(r, 3, QTableWidgetItem(d.new_deadline_date.strftime("%d.%m.%Y") if d.new_deadline_date else "—"))
            self.ui.dec_tbl.setItem(r, 4, QTableWidgetItem(d.notes or ""))

        # Вкладка 2: участники проверки
        parts = [p for p in self.material.participants if not p.is_deleted]
        self.ui.part_tbl.setRowCount(len(parts))
        for r, p in enumerate(parts):
            self.ui.part_tbl.setItem(r, 0, QTableWidgetItem(LabelsRu.participant_role(p.role_type)))
            self.ui.part_tbl.setItem(r, 1, QTableWidgetItem(p.full_name))
            self.ui.part_tbl.setItem(r, 2, QTableWidgetItem(p.birth_date.strftime("%d.%m.%Y") if p.birth_date else "—"))
            self.ui.part_tbl.setItem(r, 3, QTableWidgetItem(f"{p.priority_address} {p.mobile_phones or ''}".strip()))

        # Вкладка 3: осмотры и изъятые предметы
        insps = [i for i in self.material.inspections if not i.is_deleted]
        self.ui.insp_tbl.setRowCount(len(insps))
        for r, i in enumerate(insps):
            self.ui.insp_tbl.setItem(r, 0, QTableWidgetItem(i.inspection_type))
            self.ui.insp_tbl.setItem(r, 1, QTableWidgetItem(i.inspection_datetime.strftime("%d.%m.%Y %H:%M")))
            self.ui.insp_tbl.setItem(r, 2, QTableWidgetItem(f"{i.location} — {i.summary or ''}"))

        evs = [e for e in self.material.evidence if not e.is_deleted]
        self.ui.ev_tbl.setRowCount(len(evs))
        for r, e in enumerate(evs):
            self.ui.ev_tbl.setItem(r, 0, QTableWidgetItem(e.item_name))
            self.ui.ev_tbl.setItem(r, 1, QTableWidgetItem(STORAGE_CATEGORY_LABELS.get(e.storage_category, e.storage_category)))
            self.ui.ev_tbl.setItem(r, 2, QTableWidgetItem(LabelsRu.evidence_status(e.status)))

        # Вкладка 4: план проверки, Вкладка 5: файлы материала, Вкладка 6: опись документов
        self._reload_check_plan()
        self._reload_files()
        self._reload_inventory()

    def _reload_check_plan(self):
        """Заполняет таблицу мероприятий плана проверки по материалу КУСП (вкладка 4)."""
        plans = (
            self.session.query(WorkPlan)
            .filter(WorkPlan.material_id == self.material.id, WorkPlan.is_deleted.is_(False))
            .order_by(WorkPlan.scheduled_datetime.asc())
            .all()
        )
        total = len(plans)
        done = sum(1 for wp in plans if wp.is_completed)
        pct = round((done / total) * 100) if total > 0 else 0
        self.ui.plan_progress_lbl.setText(f"Выполнено: {done} из {total} ({pct}%)")

        self.ui.plan_tbl.blockSignals(True)
        self.ui.plan_tbl.setRowCount(total)
        for r, wp in enumerate(plans):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if wp.is_completed else Qt.Unchecked)
            chk.setData(Qt.UserRole, wp.id)

            title_it = QTableWidgetItem(wp.action_title)
            if wp.is_completed:
                f = QFont()
                f.setStrikeOut(True)
                title_it.setFont(f)
                title_it.setForeground(QBrush(QColor("#64748B")))

            self.ui.plan_tbl.setItem(r, 0, chk)
            self.ui.plan_tbl.setItem(r, 1, QTableWidgetItem(wp.scheduled_datetime.strftime("%d.%m.%Y %H:%M")))
            self.ui.plan_tbl.setItem(r, 2, title_it)
            self.ui.plan_tbl.setItem(r, 3, QTableWidgetItem(wp.assignee.full_name if wp.assignee else "—"))
        self.ui.plan_tbl.blockSignals(False)

    def _reload_files(self):
        """Сканирует папку материала КУСП на диске и выводит список файлов (вкладка 5)."""
        kusp_dir = SettingsService.get_export_dir() / f"КУСП_{SettingsService.sanitize_folder_name(self.material.kusp_number)}"
        kusp_dir.mkdir(parents=True, exist_ok=True)
        files = sorted([f for f in kusp_dir.rglob("*") if f.is_file()], key=lambda x: x.stat().st_mtime, reverse=True)
        self.ui.files_tbl.setRowCount(len(files))
        for r, f in enumerate(files):
            it0 = QTableWidgetItem(datetime.fromtimestamp(f.stat().st_mtime).strftime("%d.%m.%Y %H:%M"))
            it0.setData(Qt.UserRole, str(f))
            self.ui.files_tbl.setItem(r, 0, it0)
            self.ui.files_tbl.setItem(r, 1, QTableWidgetItem(f.name))
            self.ui.files_tbl.setItem(r, 2, QTableWidgetItem(str(f.stat().st_size)))

    def _reload_inventory(self):
        """Заполняет внутреннюю опись документов материала проверки КУСП (вкладка 6)."""
        InventoryService.recalculate_all_volumes(self.session, material_id=self.material.id)
        self.session.commit()
        items = (
            self.session.query(CaseInventory)
            .filter(CaseInventory.material_id == self.material.id, CaseInventory.is_deleted.is_(False))
            .order_by(CaseInventory.volume_number.asc(), CaseInventory.order_number.asc())
            .all()
        )
        self.ui.inv_tbl.setRowCount(len(items))
        for r, it in enumerate(items):
            it0 = QTableWidgetItem(str(it.order_number))
            it0.setData(Qt.UserRole, it.id)
            self.ui.inv_tbl.setItem(r, 0, it0)
            self.ui.inv_tbl.setItem(r, 1, QTableWidgetItem(it.document_title))
            self.ui.inv_tbl.setItem(r, 2, QTableWidgetItem(it.document_date.strftime("%d.%m.%Y") if it.document_date else "—"))
            self.ui.inv_tbl.setItem(r, 3, QTableWidgetItem(f"{it.page_start}-{it.page_end} ({it.pages_count} л.)"))
            self.ui.inv_tbl.setItem(r, 4, QTableWidgetItem(it.reference_text or it.evidence_text or ""))

    def _save_material(self):
        """Создаёт новый материал проверки КУСП или сохраняет изменения в существующем."""
        k_num = self.ui.kusp_ed.text().strip()
        if not k_num:
            QMessageBox.warning(self, "Проверка", "Укажите регистрационный номер КУСП.")
            return
        uk_code = UkJurisdictionService.encode_uk_code(self.ui.uk_art_cb.currentData(), self.ui.uk_part_cb.currentData())
        payload = {
            "kusp_number": k_num,
            "kusp_datetime": self.ui.kusp_dt.dateTime().toPyDateTime(),
            "check_grounds": self.ui.grounds_ed.text().strip(),
            "applicant": self.ui.app_ed.text().strip(),
            "crime_place": self.ui.place_ed.text().strip(),
            "uk_code": uk_code,
            "uk_points": self.ui.uk_pts_ed.text().strip(),
            "summary": self.ui.sum_ed.toPlainText().strip(),
            "assignee_id": self.material.assignee_id if self.material else self.current_user.employee_id,
        }
        self.material = MaterialService.save_material(self.session, self.material, payload, self.current_user.employee_id)
        self._reload_all()
        QMessageBox.information(self, "Сохранено", f"Материал проверки КУСП № {self.material.kusp_number} сохранён.")

    def _require_saved(self) -> bool:
        """Проверяет, что карточка материала КУСП сохранена в базе перед добавлением вложенных записей."""
        if not self.material:
            QMessageBox.warning(self, "Внимание", "Сначала сохраните карточку материала КУСП.")
            return False
        return True

    def _on_plan_check_changed(self, item: QTableWidgetItem):
        """Фиксирует отметку выполнения пункта плана проверки КУСП."""
        if item.column() != 0:
            return
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == item.data(Qt.UserRole)).first()
        if wp:
            wp.is_completed = (item.checkState() == Qt.Checked)
            AuditLogger.log_update(self.session, wp, self.current_user.employee_id)
            self.session.commit()
            self._reload_check_plan()

    def _open_check_plan_dialog(self, wp=None):
        """Открывает диалог создания или редактирования пункта плана проверки КУСП."""
        if not self._require_saved():
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Редактирование пункта плана проверки" if wp else "Новый пункт плана проверки КУСП")
        dlg.resize(540, 250)
        f = QFormLayout(dlg)

        title_ed = QLineEdit(wp.action_title if wp else "")
        dt_ed = QDateTimeEdit(QDateTime(wp.scheduled_datetime) if wp else QDateTime.currentDateTime())
        dt_ed.setCalendarPopup(True)

        emp_cb = QComboBox()
        for e in self.session.query(Employee).filter(Employee.is_deleted.is_(False)).all():
            emp_cb.addItem(f"{e.full_name} ({e.position})", e.id)
        target_eid = wp.assignee_id if wp else (self.material.assignee_id or self.current_user.employee_id)
        if target_eid:
            idx = emp_cb.findData(target_eid)
            if idx >= 0:
                emp_cb.setCurrentIndex(idx)

        done_chk = QCheckBox("Мероприятие выполнено")
        done_chk.setChecked(bool(wp.is_completed) if wp else False)
        ok_b = QPushButton("💾 Сохранить")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Мероприятие *:", title_ed)
        f.addRow("Срок исполнения:", dt_ed)
        f.addRow("Исполнитель:", emp_cb)
        f.addRow("", done_chk)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and title_ed.text().strip():
            if wp is None:
                wp = WorkPlan(
                    material_id=self.material.id,
                    action_title=title_ed.text().strip(),
                    scheduled_datetime=dt_ed.dateTime().toPyDateTime(),
                    duration_minutes=60,
                    assignee_id=emp_cb.currentData(),
                    is_completed=done_chk.isChecked(),
                )
                self.session.add(wp)
                self.session.flush()
                AuditLogger.log_create(self.session, wp, self.current_user.employee_id)
            else:
                wp.action_title = title_ed.text().strip()
                wp.scheduled_datetime = dt_ed.dateTime().toPyDateTime()
                wp.assignee_id = emp_cb.currentData()
                wp.is_completed = done_chk.isChecked()
                AuditLogger.log_update(self.session, wp, self.current_user.employee_id)
            self.session.commit()
            self._reload_check_plan()

    def _edit_check_plan_item(self):
        """Открывает редактирование выделенного пункта плана проверки."""
        row = self.ui.plan_tbl.currentRow()
        if row >= 0:
            wp = self.session.query(WorkPlan).filter(WorkPlan.id == self.ui.plan_tbl.item(row, 0).data(Qt.UserRole)).first()
            if wp:
                self._open_check_plan_dialog(wp)

    def _delete_check_plan_item(self):
        """Удаляет выделенный пункт плана проверки КУСП."""
        row = self.ui.plan_tbl.currentRow()
        if row >= 0:
            wp = self.session.query(WorkPlan).filter(WorkPlan.id == self.ui.plan_tbl.item(row, 0).data(Qt.UserRole)).first()
            if wp:
                AuditLogger.soft_delete(self.session, wp, self.current_user.employee_id)
                self.session.commit()
                self._reload_check_plan()

    def _export_check_plan_docx(self):
        """Выгружает план проверки по материалу КУСП в документ Word (.docx)."""
        if not self._require_saved():
            return
        doc = DocxHelper.create_centered_doc(f"ПЛАН ПРОВЕРКИ\nпо материалу КУСП № {self.material.kusp_number}")
        plans = (
            self.session.query(WorkPlan)
            .filter(WorkPlan.material_id == self.material.id, WorkPlan.is_deleted.is_(False))
            .order_by(WorkPlan.scheduled_datetime.asc())
            .all()
        )
        rows_data = [
            [str(idx), wp.scheduled_datetime.strftime("%d.%m.%Y"), wp.action_title, "Выполнено" if wp.is_completed else "В работе"]
            for idx, wp in enumerate(plans, 1)
        ]
        DocxHelper.add_grid_table(doc, ["№ п/п", "Срок", "Запланированное мероприятие", "Статус"], rows_data)
        kusp_dir = SettingsService.get_export_dir() / f"КУСП_{SettingsService.sanitize_folder_name(self.material.kusp_number)}"
        out_p = kusp_dir / f"План_проверки_КУСП_{SettingsService.sanitize_folder_name(self.material.kusp_number)}.docx"
        DocxHelper.finalize_and_save(doc, out_p, is_table_doc=True)
        self._reload_files()
        QMessageBox.information(self, "План проверки выгружен", f"Файл сохранён:\n{out_p}")
        open_file_in_os(out_p)

    def _add_inventory_item(self):
        """Открывает диалог добавления документа во внутреннюю опись материала КУСП."""
        if not self._require_saved():
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Добавление документа в опись КУСП № {self.material.kusp_number}")
        dlg.resize(600, 280)
        f = QFormLayout(dlg)

        titles = InventoryService.get_document_titles()
        title_cb = QComboBox()
        title_cb.setEditable(True)
        title_cb.addItems([""] + titles)
        attach_completer(title_cb.lineEdit(), titles)

        dt_ed = QDateEdit(QDate.currentDate())
        dt_ed.setCalendarPopup(True)
        pages_sp = QSpinBox()
        pages_sp.setRange(1, 250)
        pages_sp.setValue(1)
        pages_sp.setSuffix(" л.")
        ref_ed = QLineEdit()

        ok_b = QPushButton("💾 Добавить в опись")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Наименование документа *:", title_cb)
        f.addRow("Дата документа:", dt_ed)
        f.addRow("Количество листов *:", pages_sp)
        f.addRow("Примечание:", ref_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and title_cb.currentText().strip():
            pages = pages_sp.value()
            vol, order, p_start = InventoryService.get_next_position(
                self.session, None, pages, material_id=self.material.id
            )
            qd = dt_ed.date()
            item = CaseInventory(
                material_id=self.material.id,
                volume_number=vol,
                order_number=order,
                document_title=title_cb.currentText().strip(),
                document_date=date(qd.year(), qd.month(), qd.day()),
                pages_count=pages,
                page_start=p_start,
                page_end=p_start + pages - 1,
                reference_text=ref_ed.text().strip() or None,
            )
            self.session.add(item)
            self.session.flush()
            AuditLogger.log_create(self.session, item, self.current_user.employee_id)
            self.session.commit()
            self._reload_inventory()

    def _on_inventory_reordered(self, ordered_ids: list):
        """Пересчитывает нумерацию и листы описи материала КУСП после перетаскивания строк."""
        InventoryService.apply_visual_order(self.session, None, ordered_ids, material_id=self.material.id)
        self.session.commit()
        self._reload_inventory()

    def _move_inventory(self, delta: int):
        """Сдвигает выделенную позицию описи материала КУСП вверх или вниз."""
        row = self.ui.inv_tbl.currentRow()
        if row < 0 or not (0 <= row + delta < self.ui.inv_tbl.rowCount()):
            return
        ids = [self.ui.inv_tbl.item(r, 0).data(Qt.UserRole) for r in range(self.ui.inv_tbl.rowCount())]
        ids[row], ids[row + delta] = ids[row + delta], ids[row]
        self._on_inventory_reordered(ids)
        self.ui.inv_tbl.selectRow(row + delta)

    def _generate_inventory_docx(self):
        """Формирует внутреннюю опись документов материала проверки КУСП в формате .docx."""
        if not self._require_saved():
            return
        InventoryService.recalculate_all_volumes(self.session, material_id=self.material.id)
        self.session.commit()
        items = (
            self.session.query(CaseInventory)
            .filter(CaseInventory.material_id == self.material.id, CaseInventory.is_deleted.is_(False))
            .order_by(CaseInventory.order_number.asc())
            .all()
        )
        doc = DocxHelper.create_centered_doc(
            f"ВНУТРЕННЯЯ ОПИСЬ\nдокументов материала проверки КУСП № {self.material.kusp_number}"
        )
        rows_data = [
            [
                str(it.order_number),
                it.document_title,
                it.document_date.strftime("%d.%m.%Y") if it.document_date else "—",
                f"{it.page_start}-{it.page_end}" if it.page_start != it.page_end else str(it.page_start),
                it.reference_text or "",
            ]
            for it in items
        ]
        DocxHelper.add_grid_table(doc, ["№ п/п", "Наименование документа", "Дата", "Листы", "Примечание"], rows_data)
        kusp_dir = SettingsService.get_export_dir() / f"КУСП_{SettingsService.sanitize_folder_name(self.material.kusp_number)}"
        out_p = kusp_dir / f"Опись_КУСП_{SettingsService.sanitize_folder_name(self.material.kusp_number)}.docx"
        DocxHelper.finalize_and_save(doc, out_p, is_table_doc=True)
        self._reload_files()
        QMessageBox.information(self, "Опись сформирована", f"Файл сохранён:\n{out_p}")
        open_file_in_os(out_p)

    def _handle_decision(self, dtype: str):
        """Регистрирует продление срока проверки (10/30 сут.), отказ в ВУД или передачу по подследственности."""
        if not self._require_saved():
            return
        titles = {
            "extend_10": "Продление срока проверки до 10 суток (ч. 3 ст. 144 УПК РФ)",
            "extend_30": "Продление срока проверки до 30 суток (ч. 3 ст. 144 УПК РФ)",
            "refuse": "Отказ в возбуждении уголовного дела (ст. 148 УПК РФ)",
            "transfer": "Передача сообщения по подследственности (п. 3 ч. 1 ст. 145 УПК РФ)",
        }
        dlg = QDialog(self)
        dlg.setWindowTitle(titles.get(dtype, "Процессуальное решение"))
        dlg.resize(480, 220)
        f = QFormLayout(dlg)
        dt_ed = QDateEdit(QDate.currentDate())
        dt_ed.setCalendarPopup(True)
        art_ed = QLineEdit(
            "ч. 3 ст. 144 УПК РФ" if dtype in ("extend_10", "extend_30")
            else ("ст. 148 УПК РФ" if dtype == "refuse" else "п. 3 ч. 1 ст. 145 УПК РФ")
        )
        note_ed = QTextEdit()
        note_ed.setMaximumHeight(80)
        ok_b = QPushButton("💾 Зафиксировать решение")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Дата решения:", dt_ed)
        f.addRow("Норма УПК РФ:", art_ed)
        f.addRow("Основание / примечание:", note_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted:
            qd = dt_ed.date()
            try:
                MaterialService.add_decision(
                    self.session,
                    self.material,
                    {
                        "decision_type": dtype,
                        "decision_date": date(qd.year(), qd.month(), qd.day()),
                        "grounds_article": art_ed.text().strip(),
                        "authorized_by_id": self.current_user.employee_id,
                        "notes": note_ed.toPlainText().strip(),
                    },
                    self.current_user.employee_id,
                )
                self._reload_all()
            except ValueError as exc:
                QMessageBox.warning(self, "Ограничение УПК РФ", str(exc))

    def _open_cancel_refusal_dialog(self):
        """Открывает диалог отмены отказа в ВУД руководителем (ч. 6 ст. 148 УПК РФ)."""
        if not self._require_saved() or self.current_user.role not in ("chief", "admin"):
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Отмена отказа в ВУД и установление срока доп. проверки (ч. 6 ст. 148 УПК РФ)")
        dlg.resize(520, 260)
        f = QFormLayout(dlg)
        cancel_dt = QDateEdit(QDate.currentDate())
        cancel_dt.setCalendarPopup(True)
        days_sp = QSpinBox()
        days_sp.setRange(1, 30)
        days_sp.setValue(10)
        days_sp.setSuffix(" сут.")
        deadline_preview = QLabel()

        def _upd_preview():
            qd = cancel_dt.date().addDays(days_sp.value())
            deadline_preview.setText(f"Новый контрольный срок проверки: до <b>{qd.toString('dd.MM.yyyy')}</b> г.")

        cancel_dt.dateChanged.connect(_upd_preview)
        days_sp.valueChanged.connect(_upd_preview)
        _upd_preview()

        reason_ed = QTextEdit()
        reason_ed.setMaximumHeight(80)
        ok_b = QPushButton("💾 Отменить отказ и сформировать постановление (.docx)")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Дата отмены отказа:", cancel_dt)
        f.addRow("Срок доп. проверки:", days_sp)
        f.addRow("", deadline_preview)
        f.addRow("Указания по проверке:", reason_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted:
            qd = cancel_dt.date()
            c_date = date(qd.year(), qd.month(), qd.day())
            new_dl = c_date + timedelta(days=days_sp.value())
            dec = MaterialService.add_decision(
                self.session,
                self.material,
                {
                    "decision_type": "cancel_refusal",
                    "decision_date": c_date,
                    "grounds_article": "ч. 6 ст. 148 УПК РФ",
                    "authorized_by_id": self.current_user.employee_id,
                    "new_deadline_date": new_dl,
                    "notes": reason_ed.toPlainText().strip(),
                },
                self.current_user.employee_id,
            )
            doc_path = MaterialService.generate_cancel_refusal_docx(
                self.material, dec, self.current_user, days_sp.value()
            )
            self._reload_all()
            QMessageBox.information(
                self, "Постановление сформировано", f"Отказ в ВУД отменён, срок до {new_dl.strftime('%d.%m.%Y')} г.\nФайл:\n{doc_path}"
            )

    def _reassign_employee(self):
        """Передаёт материал проверки КУСП другому сотруднику подразделения."""
        if not self._require_saved():
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Передача материала КУСП другому сотруднику")
        f = QFormLayout(dlg)
        cb = QComboBox()
        for e in self.session.query(Employee).filter(Employee.is_deleted.is_(False)).order_by(Employee.last_name.asc()).all():
            cb.addItem(f"{e.full_name} ({e.position})", e.id)
        ok_b = QPushButton("👤 Передать материал")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Новый исполнитель:", cb)
        f.addRow("", ok_b)
        if dlg.exec_() == QDialog.Accepted and cb.currentData():
            MaterialService.transfer_material_to_employee(self.session, self.material, cb.currentData(), self.current_user)
            self._reload_all()

    def _initiate_case_from_material(self):
        """Возбуждает уголовное дело на основе материала КУСП с проверкой подследственности."""
        if not self._require_saved():
            return
        emp = self.current_user.employee
        user_ag = emp.department.agency_type if (emp and emp.department) else "ovd_investigation"
        parts = [p for p in self.material.participants if not p.is_deleted]
        ok_jur, msg_jur, is_157 = UkJurisdictionService.validate_initiation_jurisdiction(
            user_ag, self.material.uk_code or 1580010, self.material.uk_points, parts, allow_inquirer_override=True
        )
        if not ok_jur:
            QMessageBox.critical(self, "Нарушение подследственности", msg_jur)
            return
        if is_157:
            QMessageBox.warning(self, "Неотложные следственные действия (ст. 157 УПК РФ)", msg_jur)

        dlg = QDialog(self)
        dlg.setWindowTitle("Возбуждение уголовного дела из материала КУСП (ст. 146 УПК РФ)")
        dlg.resize(480, 230)
        f = QFormLayout(dlg)
        num_ed = QLineEdit()
        dt_ed = QDateTimeEdit(QDateTime.currentDateTime())
        dt_ed.setCalendarPopup(True)
        place_ed = QLineEdit(self.material.crime_place or "г. Владивосток")
        form_cb = QComboBox()
        form_cb.addItem("Предварительное следствие", "preliminary_investigation")
        form_cb.addItem("Дознание", "inquiry")
        form_cb.addItem("Дознание в сокращённой форме", "short_inquiry")
        ok_b = QPushButton("📁 Возбудить уголовное дело")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Номер нового УД *:", num_ed)
        f.addRow("Дата и время ВУД:", dt_ed)
        f.addRow("Место вынесения:", place_ed)
        f.addRow("Форма расследования:", form_cb)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and num_ed.text().strip():
            case = MaterialService.convert_material_to_case(
                self.session, self.material, num_ed.text().strip(), dt_ed.dateTime().toPyDateTime(),
                place_ed.text().strip(), form_cb.currentData(), is_157, self.current_user
            )
            self._reload_all()
            from sours.ui.case_card_window import CaseCardWindow
            CaseCardWindow(case.id, self.current_user, parent=self).exec_()

    def _add_participant(self):
        """Открывает диалог добавления участника проверки по материалу КУСП."""
        if self._require_saved():
            from sours.ui.participant_dialog import ParticipantDialog
            dlg = ParticipantDialog(material_mode=True, parent=self)
            if dlg.exec_() == QDialog.Accepted and dlg.result_data:
                ParticipantAndEvidenceService.save_participant(
                    self.session,
                    None,
                    dlg.result_data,
                    self.current_user.employee_id,
                    material_id=self.material.id,
                )
                self._reload_all()

    def _add_inspection(self):
        """Открывает диалог регистрации протокола осмотра места происшествия по материалу КУСП."""
        if self._require_saved():
            from sours.ui.inspection_dialog import InspectionDialog
            dlg = InspectionDialog(parent=self)
            if dlg.exec_() == QDialog.Accepted and dlg.result_data:
                ParticipantAndEvidenceService.add_inspection(
                    self.session,
                    dlg.result_data,
                    self.current_user.employee_id,
                    material_id=self.material.id,
                )
                self._reload_all()

    def _add_evidence(self):
        """Открывает диалог фиксации изъятого предмета по материалу проверки КУСП."""
        if self._require_saved():
            from sours.ui.evidence_registry_window import EvidenceItemDialog
            dlg = EvidenceItemDialog(parent=self)
            if dlg.exec_() == QDialog.Accepted and dlg.result_data:
                ParticipantAndEvidenceService.save_evidence(
                    self.session,
                    None,
                    dlg.result_data,
                    self.current_user.employee_id,
                    material_id=self.material.id,
                )
                self._reload_all()

    def _open_file(self):
        """Открывает выбранный файл из папки материала КУСП в программе по умолчанию ОС."""
        row = self.ui.files_tbl.currentRow()
        if row >= 0:
            open_file_in_os(self.ui.files_tbl.item(row, 0).data(Qt.UserRole))


