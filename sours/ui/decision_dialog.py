#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import date, timedelta
from typing import Optional, Dict, Any
from PyQt5.QtWidgets import QDialog
from PyQt5.QtCore import QDate

from sours.core.labels_ru import LabelsRu
from sours.models.criminal_case import CriminalCase
from sours.services.deadline_calculator import DeadlineCalculator
from sours.ui.decision_dialog_ui import Ui_DecisionDialog

class DecisionDialog(QDialog):
    """Диалог регистрации процессуального решения по УД (продление, ст. 208 УПК, возобновление с правкой суток)."""

    def __init__(self, case: CriminalCase, parent=None):
        """Инициализирует диалог процессуального решения и настраивает авторасчёт контрольных сроков."""
        super().__init__(parent)
        self.ui = Ui_DecisionDialog()
        self.ui.setupUi(self)
        self.case = case
        self.result_data: Optional[Dict[str, Any]] = None
        self.setWindowTitle(f"Процессуальное решение по УД № {case.case_number}")

        # Заполняем перечень процессуальных решений и оснований приостановления по ч. 1 ст. 208 УПК РФ
        for code in (
            "extend", "extend_inquiry", "suspend", "resume",
            "return_additional", "send_to_court", "terminate", "transfer"
        ):
            self.ui.type_cb.addItem(LabelsRu.decision_type(code), code)

        for cl in ("1", "2", "3", "3.1", "4"):
            self.ui.clause_cb.addItem(LabelsRu.suspension_clause(cl), cl)

        self.ui.dt_ed.setDate(QDate.currentDate())
        self.ui.new_dl_ed.setDate(QDate.currentDate().addMonths(1))

        self.ui.months_sp.setRange(0, 60)
        self.ui.months_sp.setValue(3)
        self.ui.months_sp.setSuffix(" мес. от ВУД")

        self.ui.days_sp.setRange(1, 30)
        self.ui.days_sp.setValue(30)
        self.ui.days_sp.setSuffix(" сут.")

        self.ui.type_cb.currentIndexChanged.connect(self._on_type_changed)
        self.ui.dt_ed.dateChanged.connect(self._recalc_deadline)
        self.ui.months_sp.valueChanged.connect(self._recalc_deadline)
        self.ui.days_sp.valueChanged.connect(self._recalc_deadline)
        self.ui.ok_b.clicked.connect(self._save)

        self._on_type_changed()

    def _on_type_changed(self):
        """Активирует или блокирует поля месяцев, суток и пункта ст. 208 УПК в зависимости от вида решения."""
        dt = self.ui.type_cb.currentData()
        self.ui.clause_cb.setEnabled(dt == "suspend")
        self.ui.months_sp.setEnabled(dt == "extend")
        self.ui.days_sp.setEnabled(dt in ("extend_inquiry", "resume", "return_additional"))
        self.ui.new_dl_ed.setEnabled(dt in ("extend", "extend_inquiry", "resume", "return_additional"))
        self._recalc_deadline()

    def _recalc_deadline(self):
        """Вычисляет предлагаемую дату окончания срока (с возможностью ручной коррекции пользователем)."""
        dt = self.ui.type_cb.currentData()
        qd = self.ui.dt_ed.date()
        dec_d = date(qd.year(), qd.month(), qd.day())
        init_d = self.case.initiation_datetime.date()

        if dt == "extend":
            calc_d = DeadlineCalculator.add_months(init_d, self.ui.months_sp.value())
            self.ui.new_dl_ed.setDate(QDate(calc_d.year, calc_d.month, calc_d.day))
        elif dt in ("extend_inquiry", "resume", "return_additional"):
            calc_d = dec_d + timedelta(days=self.ui.days_sp.value())
            self.ui.new_dl_ed.setDate(QDate(calc_d.year, calc_d.month, calc_d.day))

    def _save(self):
        """Формирует словарь параметров принятого процессуального решения и закрывает окно."""
        dt = self.ui.type_cb.currentData()
        qd = self.ui.dt_ed.date()
        qd_dl = self.ui.new_dl_ed.date()
        self.result_data = {
            "decision_type": dt,
            "decision_date": date(qd.year(), qd.month(), qd.day()),
            "grounds_article": self.ui.art_ed.text().strip() or None,
            "suspension_clause": self.ui.clause_cb.currentData() if dt == "suspend" else None,
            "total_months": self.ui.months_sp.value() if dt == "extend" else None,
            "extra_days": self.ui.days_sp.value() if dt in ("extend_inquiry", "resume", "return_additional") else None,
            "new_deadline_date": date(qd_dl.year(), qd_dl.month(), qd_dl.day()) if self.ui.new_dl_ed.isEnabled() else None,
            "notes": self.ui.note_ed.toPlainText().strip() or None,
        }
        self.accept()
