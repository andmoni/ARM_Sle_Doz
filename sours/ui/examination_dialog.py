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
from typing import Optional, Dict, Any
from PyQt5.QtWidgets import QDialog, QMessageBox
from PyQt5.QtCore import QDate

from sours.ui.examination_dialog_ui import Ui_ExaminationDialog

class ExaminationDialog(QDialog):
    """Диалог назначения судебной экспертизы или направления ведомственного запроса с контрольным сроком."""

    def __init__(self, parent=None):
        """Инициализирует диалог назначения экспертизы или запроса с авторасчётом срока +20 суток."""
        super().__init__(parent)
        self.ui = Ui_ExaminationDialog()
        self.ui.setupUi(self)
        self.result_data: Optional[Dict[str, Any]] = None

        self.ui.kind_cb.addItem("Судебная экспертиза (ст. 195 УПК РФ)", "examination")
        self.ui.kind_cb.addItem("Ведомственный запрос (банк, оператор связи, диспансер)", "request")
        self.ui.type_cb.addItems([
            "Судебно-медицинская экспертиза",
            "Дактилоскопическая экспертиза",
            "Трасологическая экспертиза",
            "Товароведческая экспертиза",
            "Компьютерно-техническая экспертиза",
            "Автотехническая экспертиза",
            "Почерковедческая экспертиза",
            "Психиатрическая экспертиза",
            "Запрос в кредитную организацию (выписка по счёту)",
            "Запрос оператору сотовой связи (детализация соединений)",
        ])

        self.ui.app_dt.setDate(QDate.currentDate())
        self.ui.exp_dt.setDate(QDate.currentDate().addDays(20))
        self.ui.app_dt.dateChanged.connect(lambda qd: self.ui.exp_dt.setDate(qd.addDays(20)))
        self.ui.ok_b.clicked.connect(self._save)

    def _save(self):
        """Проверяет заполнение наименования и возвращает словарь данных экспертизы/запроса."""
        title = self.ui.type_cb.currentText().strip()
        if not title:
            QMessageBox.warning(self, "Проверка", "Укажите вид судебной экспертизы или запроса.")
            return
        qd_a = self.ui.app_dt.date()
        qd_e = self.ui.exp_dt.date()
        self.result_data = {
            "request_type": self.ui.kind_cb.currentData(),
            "exam_type": title,
            "institution": self.ui.inst_ed.text().strip() or None,
            "appointment_date": date(qd_a.year(), qd_a.month(), qd_a.day()),
            "expected_date": date(qd_e.year(), qd_e.month(), qd_e.day()),
            "status": "appointed",
        }
        self.accept()

