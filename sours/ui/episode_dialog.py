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
from PyQt5.QtCore import QDate, QDateTime

from sours.models.user import User
from sours.services.uk_jurisdiction_service import UkJurisdictionService, SEVERITY_LABELS
from sours.ui.episode_dialog_ui import Ui_EpisodeDialog
from sours.ui.ui_helpers import bind_uk_selectors

class EpisodeDialog(QDialog):
    """Диалог ввода эпизода преступной деятельности с 3-польной квалификацией УК РФ (СССССЧЧ)."""

    def __init__(self, current_user: User, parent=None):
        """Инициализирует форму эпизода и связывает списки статей и частей УК РФ с подследственностью."""
        super().__init__(parent)
        self.ui = Ui_EpisodeDialog()
        self.ui.setupUi(self)
        self.current_user = current_user
        self.result_data: Optional[Dict[str, Any]] = None

        self.ui.kusp_dt.setDate(QDate.currentDate())
        self.ui.crime_dt.setDateTime(QDateTime.currentDateTime())
        self.ui.preview_lbl.setStyleSheet("color: #1E3A8A; font-weight: bold;")
        self.ui.pts_ed.textChanged.connect(self._update_preview)
        self.ui.ok_b.clicked.connect(self._save)

        # Определяем ведомство сотрудника для автоматической фильтрации статей УК РФ по подследственности
        emp = self.current_user.employee
        ag = emp.department.agency_type if (emp and emp.department) else "ovd_investigation"
        bind_uk_selectors(
            self.ui.art_cb,
            self.ui.part_cb,
            self.ui.all_chk,
            ag,
            on_changed=self._update_preview,
        )

    def _update_preview(self):
        """Обновляет строку предпросмотра итоговой формулы квалификации и категории тяжести преступления."""
        code = UkJurisdictionService.encode_uk_code(
            self.ui.art_cb.currentData(), self.ui.part_cb.currentData()
        )
        qual = UkJurisdictionService.format_qualification(code, self.ui.pts_ed.text())
        rule = UkJurisdictionService.get_rule_by_code(code)
        sev_label = SEVERITY_LABELS.get(rule.get("severity", "medium"), "")
        self.ui.preview_lbl.setText(f"{qual} — {sev_label}")

    def _save(self):
        """Проверяет заполнение номера КУСП и возвращает словарь атрибутов эпизода преступления."""
        kusp = self.ui.kusp_ed.text().strip()
        if not kusp:
            QMessageBox.warning(self, "Проверка", "Укажите регистрационный номер КУСП.")
            return
        code = UkJurisdictionService.encode_uk_code(
            self.ui.art_cb.currentData(), self.ui.part_cb.currentData()
        )
        qd_k = self.ui.kusp_dt.date()
        self.result_data = {
            "kusp_number": kusp,
            "kusp_date": date(qd_k.year(), qd_k.month(), qd_k.day()),
            "applicant": self.ui.app_ed.text().strip() or None,
            "crime_place": self.ui.place_ed.text().strip() or None,
            "crime_start_datetime": self.ui.crime_dt.dateTime().toPyDateTime(),
            "uk_code": code,
            "uk_points": self.ui.pts_ed.text().strip() or None,
        }
        self.accept()
