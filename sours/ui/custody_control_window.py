#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import QDialog, QTableWidgetItem
from PyQt5.QtGui import QColor, QBrush
from PyQt5.QtCore import Qt

from sours.core.database_manager import DatabaseManager
from sours.models.user import User
from sours.services.participant_service import ParticipantAndEvidenceService
from sours.ui.custody_control_window_ui import Ui_CustodyControlWindow
from sours.ui.ui_helpers import configure_table

class CustodyControlWindow(QDialog):
    """Окно контроля сроков содержания под стражей и домашним арестом (-7 суток по ч. 8 ст. 109 УПК РФ)."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.ui = Ui_CustodyControlWindow()
        self.ui.setupUi(self)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()

        self.ui.info_lbl.setStyleSheet("background-color: #FEF3C7; color: #92400E; padding: 8px; border-radius: 5px;")
        configure_table(
            self.ui.tbl,
            ["№ УД", "ФИО обвиняемого (подозреваемого)", "Мера пресечения", "Срок меры до", "Крайний срок подачи в суд (-7 сут.)", "Следователь"],
            stretch_col=1,
        )
        self.ui.tbl.doubleClicked.connect(self._open_case)
        self._reload()

    def _reload(self):
        """Загружает перечень лиц с активными сроками меры пресечения и подсвечивает критические сроки."""
        rows = ParticipantAndEvidenceService.get_custody_control_list(self.session)
        self.ui.tbl.setRowCount(len(rows))
        palette = {"red": "#FEE2E2", "yellow": "#FEF3C7", "green": "#DCFCE7"}
        for r, item in enumerate(rows):
            it0 = QTableWidgetItem(item["case_number"])
            it0.setData(Qt.UserRole, item["case_id"])
            self.ui.tbl.setItem(r, 0, it0)
            self.ui.tbl.setItem(r, 1, QTableWidgetItem(item["full_name"]))
            self.ui.tbl.setItem(r, 2, QTableWidgetItem(item["measure"]))
            self.ui.tbl.setItem(r, 3, QTableWidgetItem(item["measure_deadline"]))
            self.ui.tbl.setItem(r, 4, QTableWidgetItem(item["petition_deadline"]))
            self.ui.tbl.setItem(r, 5, QTableWidgetItem(item["investigator"]))
            bg = palette.get(item["color"])
            if bg:
                for c_idx in range(6):
                    self.ui.tbl.item(r, c_idx).setBackground(QBrush(QColor(bg)))

    def _open_case(self):
        """Открывает карточку уголовного дела по двойному клику на строке."""
        row = self.ui.tbl.currentRow()
        if row >= 0:
            cid = self.ui.tbl.item(row, 0).data(Qt.UserRole)
            from sours.ui.case_card_window import CaseCardWindow
            CaseCardWindow(cid, self.current_user, parent=self).exec_()
            self._reload()
