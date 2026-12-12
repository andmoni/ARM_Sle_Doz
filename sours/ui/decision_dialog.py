#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import date, timedelta
from typing import Optional, Dict, Any
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QDateEdit, QSpinBox, QLineEdit,
    QTextEdit, QPushButton
)
from PyQt5.QtCore import QDate

from sours.core.labels_ru import LabelsRu
from sours.models.criminal_case import CriminalCase
from sours.services.deadline_calculator import DeadlineCalculator

class DecisionDialog(QDialog):
    """Диалог регистрации процессуального решения по УД (продление, ст. 208 УПК, возобновление с правкой суток)."""

    def __init__(self, case: CriminalCase, parent=None):
        super().__init__(parent)
        self.case = case
        self.result_data: Optional[Dict[str, Any]] = None
        self.setWindowTitle(f"Процессуальное решение по УД № {case.case_number}")
        self.resize(540, 340)
        self._init_ui()

    def _init_ui(self):
        """Создаёт форму выбора вида решения, основания, срока в месяцах/сутках и ручной правки даты."""
        f = QFormLayout(self)

        self.type_cb = QComboBox()
        codes = (
            "extend", "extend_inquiry", "suspend", "resume",
            "return_additional", "send_to_court", "terminate", "transfer"
        )
        for c in codes:
            self.type_cb.addItem(LabelsRu.decision_type(c), c)
        self.type_cb.currentIndexChanged.connect(self._on_type_changed)

        self.dt_ed = QDateEdit(QDate.currentDate())
        self.dt_ed.setCalendarPopup(True)
        self.dt_ed.dateChanged.connect(self._recalc_deadline)

        self.clause_cb = QComboBox()
        for cl in ("1", "2", "3", "3.1", "4"):
            self.clause_cb.addItem(LabelsRu.suspension_clause(cl), cl)

        self.months_sp = QSpinBox()
        self.months_sp.setRange(0, 60)
        self.months_sp.setValue(3)
        self.months_sp.setSuffix(" мес. от ВУД")
        self.months_sp.valueChanged.connect(self._recalc_deadline)

        self.days_sp = QSpinBox()
        self.days_sp.setRange(1, 30)
        self.days_sp.setValue(30)
        self.days_sp.setSuffix(" сут.")
        self.days_sp.valueChanged.connect(self._recalc_deadline)

        self.new_dl_ed = QDateEdit(QDate.currentDate().addMonths(1))
        self.new_dl_ed.setCalendarPopup(True)

        self.art_ed = QLineEdit("ст. 162 УПК РФ")
        self.note_ed = QTextEdit()
        self.note_ed.setMaximumHeight(70)

        ok_b = QPushButton("💾 Зафиксировать решение")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(self._save)

        f.addRow("Вид решения *:", self.type_cb)
        f.addRow("Дата вынесения:", self.dt_ed)
        f.addRow("Пункт ст. 208 УПК РФ:", self.clause_cb)
        f.addRow("Общий срок (месяцев):", self.months_sp)
        f.addRow("Срок (суток, 1–30):", self.days_sp)
        f.addRow("Установленный срок до:", self.new_dl_ed)
        f.addRow("Норма УПК РФ:", self.art_ed)
        f.addRow("Примечание:", self.note_ed)
        f.addRow("", ok_b)
        self._on_type_changed()

    def _on_type_changed(self):
        """Настраивает видимость полей месяцев, суток и пункта приостановления в зависимости от решения."""
        dt = self.type_cb.currentData()
        self.clause_cb.setEnabled(dt == "suspend")
        self.months_sp.setEnabled(dt == "extend")
        self.days_sp.setEnabled(dt in ("extend_inquiry", "resume", "return_additional"))
        self.new_dl_ed.setEnabled(dt in ("extend", "extend_inquiry", "resume", "return_additional"))
        self._recalc_deadline()

    def _recalc_deadline(self):
        """Автоматически вычисляет предлагаемую дату окончания срока (с возможностью ручной правки)."""
        dt = self.type_cb.currentData()
        qd = self.dt_ed.date()
        dec_d = date(qd.year(), qd.month(), qd.day())
        init_d = self.case.initiation_datetime.date()

        if dt == "extend":
            calc_d = DeadlineCalculator.add_months(init_d, self.months_sp.value())
            self.new_dl_ed.setDate(QDate(calc_d.year, calc_d.month, calc_d.day))
        elif dt in ("extend_inquiry", "resume", "return_additional"):
            calc_d = dec_d + timedelta(days=self.days_sp.value())
            self.new_dl_ed.setDate(QDate(calc_d.year, calc_d.month, calc_d.day))

    def _save(self):
        """Возвращает словарь параметров принятого процессуального решения."""
        dt = self.type_cb.currentData()
        qd = self.dt_ed.date()
        qd_dl = self.new_dl_ed.date()
        self.result_data = {
            "decision_type": dt,
            "decision_date": date(qd.year(), qd.month(), qd.day()),
            "grounds_article": self.art_ed.text().strip() or None,
            "suspension_clause": self.clause_cb.currentData() if dt == "suspend" else None,
            "total_months": self.months_sp.value() if dt == "extend" else None,
            "extra_days": self.days_sp.value() if dt in ("extend_inquiry", "resume", "return_additional") else None,
            "new_deadline_date": date(qd_dl.year(), qd_dl.month(), qd_dl.day()) if self.new_dl_ed.isEnabled() else None,
            "notes": self.note_ed.toPlainText().strip() or None,
        }
        self.accept()

