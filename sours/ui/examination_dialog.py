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
from typing import Optional, Dict, Any
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QLineEdit, QDateEdit, QPushButton, QMessageBox
)
from PyQt5.QtCore import QDate

class ExaminationDialog(QDialog):
    """Диалог назначения судебной экспертизы или направления ведомственного запроса с контрольным сроком."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.result_data: Optional[Dict[str, Any]] = None
        self.setWindowTitle("Назначение судебной экспертизы / ведомственного запроса")
        self.resize(540, 260)
        self._init_ui()

    def _init_ui(self):
        """Создаёт форму выбора вида (экспертиза/запрос), учреждения, даты назначения и планового срока ответа."""
        f = QFormLayout(self)

        self.kind_cb = QComboBox()
        self.kind_cb.addItem("Судебная экспертиза (ст. 195 УПК РФ)", "examination")
        self.kind_cb.addItem("Ведомственный запрос (банк, оператор связи, диспансер)", "request")

        self.type_cb = QComboBox()
        self.type_cb.setEditable(True)
        self.type_cb.addItems([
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

        self.inst_ed = QLineEdit()
        self.inst_ed.setPlaceholderText("ЭКЦ УМВД / Бюро СМЭ / ПАО Сбербанк...")

        self.app_dt = QDateEdit(QDate.currentDate())
        self.app_dt.setCalendarPopup(True)
        self.exp_dt = QDateEdit(QDate.currentDate().addDays(20))
        self.exp_dt.setCalendarPopup(True)
        self.app_dt.dateChanged.connect(lambda qd: self.exp_dt.setDate(qd.addDays(20)))

        ok_b = QPushButton("💾 Поставить на контроль")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(self._save)

        f.addRow("Категория:", self.kind_cb)
        f.addRow("Вид экспертизы / запроса *:", self.type_cb)
        f.addRow("Учреждение / адресат:", self.inst_ed)
        f.addRow("Дата направления:", self.app_dt)
        f.addRow("Плановая дата ответа:", self.exp_dt)
        f.addRow("", ok_b)

    def _save(self):
        """Проверяет заполнение наименования и возвращает словарь данных экспертизы/запроса."""
        title = self.type_cb.currentText().strip()
        if not title:
            QMessageBox.warning(self, "Проверка", "Укажите вид судебной экспертизы или запроса.")
            return
        qd_a = self.app_dt.date()
        qd_e = self.exp_dt.date()
        self.result_data = {
            "request_type": self.kind_cb.currentData(),
            "exam_type": title,
            "institution": self.inst_ed.text().strip() or None,
            "appointment_date": date(qd_a.year(), qd_a.month(), qd_a.day()),
            "expected_date": date(qd_e.year(), qd_e.month(), qd_e.day()),
            "status": "appointed",
        }
        self.accept()
