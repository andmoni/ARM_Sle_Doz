#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 15.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import date
from typing import Optional
from PyQt5.QtWidgets import QDialog, QMessageBox
from PyQt5.QtCore import QDate
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.core.labels_ru import LabelsRu
from sours.models.criminal_case import CriminalCase
from sours.models.inspection_material import InspectionMaterial
from sours.models.case_inventory import CaseInventory
from sours.services.inventory_service import InventoryService
from sours.ui.inventory_dialog_ui import Ui_InventoryItemDialog
from sours.ui.ui_helpers import attach_completer

class InventoryItemDialog(QDialog):
    """Диалог добавления и редактирования позиции описи (УД / КУСП) с конструктором доказательств и справки."""

    def __init__(
        self,
        session: Session,
        case: Optional[CriminalCase],
        employee_id: Optional[str],
        edit_item: Optional[CaseInventory] = None,
        material: Optional[InspectionMaterial] = None,
        parent=None,
    ):
        """Инициализирует диалог описи, подключает комплитер наименований и автозаполнение доказательств."""
        super().__init__(parent)
        self.ui = Ui_InventoryItemDialog()
        self.ui.setupUi(self)
        self.session = session
        self.case = case
        self.material = material
        self.employee_id = employee_id
        self.edit_item = edit_item

        target_num = f"УД № {case.case_number}" if case else (f"КУСП № {material.kusp_number}" if material else "")
        action_lbl = "Редактирование документа описи" if edit_item else "Добавление документа в опись"
        self.setWindowTitle(f"{action_lbl} ({target_num})")

        self._bind_controls()
        if edit_item:
            self._load_item(edit_item)

    def _bind_controls(self):
        """Заполняет справочник наименований, список участников дела/КУСП и привязывает сигналы автоподстановки."""
        titles = InventoryService.get_document_titles()
        self.ui.title_cb.addItems([""] + titles)
        attach_completer(self.ui.title_cb.lineEdit(), titles)

        self.ui.part_cb.addItem("— Без привязки к участнику —", None)
        owner = self.case or self.material
        if owner and getattr(owner, "participants", None):
            for p in owner.participants:
                if not p.is_deleted:
                    self.ui.part_cb.addItem(f"{p.full_name} ({LabelsRu.participant_role(p.role_type)})", p)

        self.ui.dt_ed.setDate(QDate.currentDate())
        self.ui.pages_sp.setRange(1, 250)
        self.ui.pages_sp.setValue(1)
        self.ui.pages_sp.setSuffix(" л.")

        # Скрываем флажок нового тома в режиме материала КУСП (однотомная проверка)
        if self.material and not self.case:
            self.ui.new_vol_chk.setVisible(False)

        # Автозаполнение доказательства и справки при выборе/вводе наименования документа
        self.ui.title_cb.lineEdit().editingFinished.connect(self._on_name_editing_finished)
        self.ui.title_cb.activated.connect(lambda _: self._on_name_editing_finished())
        self.ui.part_cb.currentIndexChanged.connect(lambda _: self._on_name_editing_finished())
        self.ui.ok_b.clicked.connect(self._save)

    def _load_item(self, it: CaseInventory):
        """Загружает атрибуты редактируемой позиции описи в поля диалога."""
        self.ui.title_cb.setCurrentText(it.document_title)
        if it.participant_id:
            for idx in range(self.ui.part_cb.count()):
                p_obj = self.ui.part_cb.itemData(idx)
                if p_obj and p_obj.id == it.participant_id:
                    self.ui.part_cb.setCurrentIndex(idx)
                    break
        if it.document_date:
            self.ui.dt_ed.setDate(QDate(it.document_date.year, it.document_date.month, it.document_date.day))
        self.ui.time_ed.setText(it.chronometry_time or "")
        self.ui.pages_sp.setValue(max(1, int(it.pages_count or 1)))
        self.ui.new_vol_chk.setChecked(bool(getattr(it, "force_new_volume", False)))
        self.ui.ev_ed.setPlainText(it.evidence_text or "")
        self.ui.ref_ed.setPlainText(it.reference_text or "")

    def _on_name_editing_finished(self):
        """Подставляет заготовку доказательства и справки по наименованию документа, если поля ещё пусты."""
        if self.ui.ev_ed.toPlainText().strip() or self.ui.ref_ed.toPlainText().strip():
            return

        qd = self.ui.dt_ed.date()
        doc_d = date(qd.year(), qd.month(), qd.day())
        part_obj = self.ui.part_cb.currentData()

        res = InventoryService.suggest_proof_and_reference(
            raw_title=self.ui.title_cb.currentText(),
            doc_date=doc_d,
            case=self.case or self.material,
            participant=part_obj,
        )
        if res.get("evidence_text"):
            self.ui.ev_ed.setPlainText(res["evidence_text"])
        if res.get("reference_text"):
            self.ui.ref_ed.setPlainText(res["reference_text"])

        # Если из названия протокола допроса выделено ФИО, автоматически подбираем участника в списке
        extracted = (res.get("extracted_fio") or "").lower()
        if extracted and not part_obj:
            for idx in range(1, self.ui.part_cb.count()):
                p_item = self.ui.part_cb.itemData(idx)
                if p_item and extracted in p_item.full_name.lower():
                    self.ui.part_cb.setCurrentIndex(idx)
                    break

    def _save(self):
        """Сохраняет новую или отредактированную позицию описи и пересчитывает нумерацию томов и листов."""
        title = self.ui.title_cb.currentText().strip()
        if not title:
            QMessageBox.warning(self, "Проверка", "Укажите или выберите наименование документа.")
            return

        pages = self.ui.pages_sp.value()
        qd = self.ui.dt_ed.date()
        doc_d = date(qd.year(), qd.month(), qd.day())
        part_obj = self.ui.part_cb.currentData()
        case_id = self.case.id if self.case else None
        mat_id = self.material.id if (self.material and not self.case) else None

        if self.edit_item is None:
            vol, order, p_start = InventoryService.get_next_position(
                self.session, case_id, pages, material_id=mat_id
            )
            item = CaseInventory(
                case_id=case_id,
                material_id=mat_id,
                volume_number=vol,
                order_number=order,
                force_new_volume=self.ui.new_vol_chk.isChecked() if case_id else False,
                document_title=title,
                document_date=doc_d,
                chronometry_time=self.ui.time_ed.text().strip() or None,
                pages_count=pages,
                page_start=p_start,
                page_end=p_start + pages - 1,
                participant_id=part_obj.id if part_obj else None,
                evidence_text=self.ui.ev_ed.toPlainText().strip() or None,
                reference_text=self.ui.ref_ed.toPlainText().strip() or None,
            )
            self.session.add(item)
            self.session.flush()
            InventoryService.recalculate_all_volumes(self.session, case_id=case_id, material_id=mat_id)
            AuditLogger.log_create(self.session, item, self.employee_id, case_id)
        else:
            self.edit_item.document_title = title
            self.edit_item.document_date = doc_d
            self.edit_item.chronometry_time = self.ui.time_ed.text().strip() or None
            self.edit_item.pages_count = pages
            self.edit_item.force_new_volume = self.ui.new_vol_chk.isChecked() if case_id else False
            self.edit_item.participant_id = part_obj.id if part_obj else None
            self.edit_item.evidence_text = self.ui.ev_ed.toPlainText().strip() or None
            self.edit_item.reference_text = self.ui.ref_ed.toPlainText().strip() or None
            InventoryService.recalculate_all_volumes(self.session, case_id=case_id, material_id=mat_id)
            AuditLogger.log_update(self.session, self.edit_item, self.employee_id, case_id)

        self.session.commit()
        self.accept()
