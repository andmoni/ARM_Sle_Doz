#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import date
from typing import Optional
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QLineEdit, QDateEdit, QSpinBox,
    QTextEdit, QPushButton, QCompleter, QMessageBox
)
from PyQt5.QtCore import Qt, QDate
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.models.criminal_case import CriminalCase
from sours.models.case_inventory import CaseInventory
from sours.services.inventory_service import InventoryService

class InventoryItemDialog(QDialog):
    """Диалог добавления позиции во внутреннюю опись дела с полнотекстовым комплитером наименований."""

    def __init__(self, session: Session, case: CriminalCase, employee_id: Optional[str], parent=None):
        super().__init__(parent)
        self.session = session
        self.case = case
        self.employee_id = employee_id
        self.setWindowTitle(f"Добавление документа во внутреннюю опись УД № {case.case_number}")
        self.resize(620, 340)
        self._init_ui()

    def _init_ui(self):
        """Создаёт поля выбора наименования из справочника, даты, числа листов и доказательственного значения."""
        f = QFormLayout(self)

        titles = InventoryService.get_document_titles()
        self.title_cb = QComboBox()
        self.title_cb.setEditable(True)
        self.title_cb.addItems([""] + titles)
        comp = QCompleter(titles, self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        self.title_cb.setCompleter(comp)

        self.dt_ed = QDateEdit(QDate.currentDate())
        self.dt_ed.setCalendarPopup(True)
        self.time_ed = QLineEdit()
        self.time_ed.setPlaceholderText("Время для хронометража (напр. 14:30)")

        self.pages_sp = QSpinBox()
        self.pages_sp.setRange(1, 250)
        self.pages_sp.setValue(1)
        self.pages_sp.setSuffix(" л.")

        self.ev_ed = QTextEdit()
        self.ev_ed.setMaximumHeight(85)
        self.ev_ed.setPlaceholderText("Краткое содержание доказательства (подставляется в обвинительное заключение)...")

        ok_b = QPushButton("💾 Добавить в опись")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(self._save)

        f.addRow("Наименование документа *:", self.title_cb)
        f.addRow("Дата документа:", self.dt_ed)
        f.addRow("Время проведения:", self.time_ed)
        f.addRow("Количество листов *:", self.pages_sp)
        f.addRow("Доказательственное значение:", self.ev_ed)
        f.addRow("", ok_b)

    def _save(self):
        """Сохраняет позицию внутренней описи и пересчитывает тома и номера листов."""
        title = self.title_cb.currentText().strip()
        if not title:
            QMessageBox.warning(self, "Проверка", "Укажите или выберите наименование документа.")
            return

        pages = self.pages_sp.value()
        vol, order, p_start = InventoryService.get_next_position(self.session, self.case.id, pages)
        qd = self.dt_ed.date()

        item = CaseInventory(
            case_id=self.case.id,
            volume_number=vol,
            order_number=order,
            document_title=title,
            document_date=date(qd.year(), qd.month(), qd.day()),
            chronometry_time=self.time_ed.text().strip() or None,
            pages_count=pages,
            page_start=p_start,
            page_end=p_start + pages - 1,
            evidence_text=self.ev_ed.toPlainText().strip() or None,
        )
        self.session.add(item)
        self.session.flush()
        InventoryService.recalculate_all_volumes(self.session, self.case.id)
        AuditLogger.log_create(self.session, item, self.employee_id, self.case.id)
        self.session.commit()
        self.accept()
