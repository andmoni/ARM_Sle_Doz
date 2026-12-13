#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import date
from typing import Optional
from PyQt5.QtWidgets import QDialog, QMessageBox
from PyQt5.QtCore import QDate
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.models.criminal_case import CriminalCase
from sours.models.case_inventory import CaseInventory
from sours.services.inventory_service import InventoryService
from sours.ui.inventory_dialog_ui import Ui_InventoryItemDialog
from sours.ui.ui_helpers import attach_completer

class InventoryItemDialog(QDialog):
    """Диалог добавления позиции во внутреннюю опись дела с полнотекстовым комплитером наименований."""

    def __init__(self, session: Session, case: CriminalCase, employee_id: Optional[str], parent=None):
        """Инициализирует диалог описи и подключает комплитер типовых наименований документов."""
        super().__init__(parent)
        self.ui = Ui_InventoryItemDialog()
        self.ui.setupUi(self)
        self.session = session
        self.case = case
        self.employee_id = employee_id
        self.setWindowTitle(f"Добавление документа во внутреннюю опись УД № {case.case_number}")

        # Загружаем справочник наименований документов и подключаем поиск по подстроке
        titles = InventoryService.get_document_titles()
        self.ui.title_cb.addItems([""] + titles)
        attach_completer(self.ui.title_cb.lineEdit(), titles)

        self.ui.dt_ed.setDate(QDate.currentDate())
        self.ui.pages_sp.setRange(1, 250)
        self.ui.pages_sp.setValue(1)
        self.ui.pages_sp.setSuffix(" л.")
        self.ui.ok_b.clicked.connect(self._save)

    def _save(self):
        """Сохраняет позицию внутренней описи и автоматически пересчитывает тома и листы."""
        title = self.ui.title_cb.currentText().strip()
        if not title:
            QMessageBox.warning(self, "Проверка", "Укажите или выберите наименование документа.")
            return

        pages = self.ui.pages_sp.value()
        vol, order, p_start = InventoryService.get_next_position(self.session, self.case.id, pages)
        qd = self.ui.dt_ed.date()

        item = CaseInventory(
            case_id=self.case.id,
            volume_number=vol,
            order_number=order,
            document_title=title,
            document_date=date(qd.year(), qd.month(), qd.day()),
            chronometry_time=self.ui.time_ed.text().strip() or None,
            pages_count=pages,
            page_start=p_start,
            page_end=p_start + pages - 1,
            evidence_text=self.ui.ev_ed.toPlainText().strip() or None,
        )
        self.session.add(item)
        self.session.flush()
        InventoryService.recalculate_all_volumes(self.session, self.case.id)
        AuditLogger.log_create(self.session, item, self.employee_id, self.case.id)
        self.session.commit()
        self.accept()
