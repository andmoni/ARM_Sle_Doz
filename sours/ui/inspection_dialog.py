#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from typing import Optional, Dict, Any
from PyQt5.QtWidgets import QDialog, QMessageBox
from PyQt5.QtCore import QDateTime

from sours.ui.inspection_dialog_ui import Ui_InspectionDialog

class InspectionDialog(QDialog):
    """Диалог регистрации протокола следственного осмотра (ст. 176–178 УПК РФ)."""

    def __init__(self, parent=None):
        """Инициализирует диалог ввода сведений о следственном осмотре или освидетельствовании."""
        super().__init__(parent)
        self.ui = Ui_InspectionDialog()
        self.ui.setupUi(self)
        self.result_data: Optional[Dict[str, Any]] = None

        self.ui.type_cb.addItems([
            "Осмотр места происшествия",
            "Осмотр предметов (документов)",
            "Осмотр транспортного средства",
            "Осмотр жилища / помещения",
            "Осмотр трупа",
            "Освидетельствование (ст. 179 УПК РФ)",
        ])
        self.ui.dt_ed.setDateTime(QDateTime.currentDateTime())
        self.ui.ok_b.clicked.connect(self._save)

    def _save(self):
        """Проверяет заполнение вида и места осмотра и возвращает словарь атрибутов протокола."""
        t_val = self.ui.type_cb.currentText().strip()
        loc_val = self.ui.loc_ed.text().strip()
        if not t_val or not loc_val:
            QMessageBox.warning(self, "Проверка", "Укажите вид осмотра и место его проведения.")
            return
        self.result_data = {
            "inspection_type": t_val,
            "inspection_datetime": self.ui.dt_ed.dateTime().toPyDateTime(),
            "location": loc_val,
            "attestors": self.ui.att_ed.text().strip() or None,
            "specialist": self.ui.spec_ed.text().strip() or None,
            "summary": self.ui.sum_ed.toPlainText().strip() or None,
        }
        self.accept()
