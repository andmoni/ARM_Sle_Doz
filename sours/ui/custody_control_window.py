#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView
)
from PyQt5.QtGui import QColor, QBrush
from PyQt5.QtCore import Qt

from sours.core.database_manager import DatabaseManager
from sours.models.user import User
from sours.services.participant_service import ParticipantAndEvidenceService

class CustodyControlWindow(QDialog):
    """Окно контроля сроков содержания под стражей и домашним арестом (-7 суток по ч. 8 ст. 109 УПК РФ)."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.setWindowTitle("⏳ Контроль сроков содержания под стражей и домашним арестом")
        self.resize(1040, 480)
        self._init_ui()
        self._reload()

    def _init_ui(self):
        """Создаёт таблицу учёта обвиняемых/подозреваемых с истекающими сроками меры пресечения."""
        layout = QVBoxLayout(self)
        info = QLabel(
            "<b>Контроль сроков по ч. 8 ст. 109 УПК РФ:</b> ходатайство о продлении срока содержания под стражей "
            "возбуждается перед судом не позднее чем за 7 суток до его истечения."
        )
        info.setStyleSheet("background-color: #FEF3C7; color: #92400E; padding: 8px; border-radius: 5px;")
        layout.addWidget(info)

        self.tbl = QTableWidget(0, 6)
        self.tbl.setHorizontalHeaderLabels([
            "№ УД", "ФИО обвиняемого (подозреваемого)", "Мера пресечения",
            "Срок меры до", "Крайний срок подачи в суд (-7 сут.)", "Следователь"
        ])
        self.tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl.doubleClicked.connect(self._open_case)
        layout.addWidget(self.tbl)

    def _reload(self):
        """Загружает перечень лиц с активными сроками меры пресечения и подсвечивает критические сроки."""
        rows = ParticipantAndEvidenceService.get_custody_control_list(self.session)
        self.tbl.setRowCount(len(rows))
        palette = {"red": "#FEE2E2", "yellow": "#FEF3C7", "green": "#DCFCE7"}
        for r, item in enumerate(rows):
            it0 = QTableWidgetItem(item["case_number"])
            it0.setData(Qt.UserRole, item["case_id"])
            self.tbl.setItem(r, 0, it0)
            self.tbl.setItem(r, 1, QTableWidgetItem(item["full_name"]))
            self.tbl.setItem(r, 2, QTableWidgetItem(item["measure"]))
            self.tbl.setItem(r, 3, QTableWidgetItem(item["measure_deadline"]))
            self.tbl.setItem(r, 4, QTableWidgetItem(item["petition_deadline"]))
            self.tbl.setItem(r, 5, QTableWidgetItem(item["investigator"]))
            bg = palette.get(item["color"])
            if bg:
                for c_idx in range(6):
                    self.tbl.item(r, c_idx).setBackground(QBrush(QColor(bg)))

    def _open_case(self):
        """Открывает карточку уголовного дела по двойному клику на строке."""
        row = self.tbl.currentRow()
        if row >= 0:
            cid = self.tbl.item(row, 0).data(Qt.UserRole)
            from sours.ui.case_card_window import CaseCardWindow
            CaseCardWindow(cid, self.current_user, parent=self).exec_()
            self._reload()
