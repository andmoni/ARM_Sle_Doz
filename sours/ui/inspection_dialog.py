#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from typing import Optional, Dict, Any
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QDateTimeEdit, QLineEdit, QTextEdit,
    QPushButton, QMessageBox
)
from PyQt5.QtCore import QDateTime

class InspectionDialog(QDialog):
    """Диалог регистрации протокола следственного осмотра (ст. 176–178 УПК РФ)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.result_data: Optional[Dict[str, Any]] = None
        self.setWindowTitle("Протокол следственного осмотра (ст. 176–178 УПК РФ)")
        self.resize(540, 320)
        self._init_ui()

    def _init_ui(self):
        """Создаёт форму ввода вида осмотра, даты, места, понятых/специалиста и результатов."""
        f = QFormLayout(self)

        self.type_cb = QComboBox()
        self.type_cb.setEditable(True)
        self.type_cb.addItems([
            "Осмотр места происшествия",
            "Осмотр предметов (документов)",
            "Осмотр транспортного средства",
            "Осмотр жилища / помещения",
            "Осмотр трупа",
            "Освидетельствование (ст. 179 УПК РФ)",
        ])

        self.dt_ed = QDateTimeEdit(QDateTime.currentDateTime())
        self.dt_ed.setCalendarPopup(True)
        self.loc_ed = QLineEdit()
        self.att_ed = QLineEdit()
        self.att_ed.setPlaceholderText("ФИО понятых либо «с применением фотофиксации (ч. 1.1 ст. 170 УПК РФ)»")
        self.spec_ed = QLineEdit()
        self.sum_ed = QTextEdit()
        self.sum_ed.setMaximumHeight(90)

        ok_b = QPushButton("💾 Сохранить протокол осмотра")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(self._save)

        f.addRow("Вид осмотра *:", self.type_cb)
        f.addRow("Дата и время:", self.dt_ed)
        f.addRow("Место проведения *:", self.loc_ed)
        f.addRow("Понятые / тех. средства:", self.att_ed)
        f.addRow("Участие специалиста:", self.spec_ed)
        f.addRow("Ход и результаты:", self.sum_ed)
        f.addRow("", ok_b)

    def _save(self):
        """Проверяет заполнение вида и места осмотра и возвращает словарь атрибутов."""
        t_val = self.type_cb.currentText().strip()
        loc_val = self.loc_ed.text().strip()
        if not t_val or not loc_val:
            QMessageBox.warning(self, "Проверка", "Укажите вид осмотра и место его проведения.")
            return
        self.result_data = {
            "inspection_type": t_val,
            "inspection_datetime": self.dt_ed.dateTime().toPyDateTime(),
            "location": loc_val,
            "attestors": self.att_ed.text().strip() or None,
            "specialist": self.spec_ed.text().strip() or None,
            "summary": self.sum_ed.toPlainText().strip() or None,
        }
        self.accept()
