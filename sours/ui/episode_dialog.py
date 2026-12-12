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
    QDialog, QFormLayout, QHBoxLayout, QLineEdit, QDateEdit, QDateTimeEdit,
    QComboBox, QCheckBox, QLabel, QPushButton, QMessageBox
)
from PyQt5.QtCore import QDate, QDateTime

from sours.models.user import User
from sours.services.uk_jurisdiction_service import UkJurisdictionService, SEVERITY_LABELS

class EpisodeDialog(QDialog):
    """Диалог ввода эпизода преступной деятельности с 3-польной квалификацией УК РФ (СССССЧЧ)."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.result_data: Optional[Dict[str, Any]] = None
        self.setWindowTitle("Эпизод преступной деятельности / КУСП")
        self.resize(620, 340)
        self._init_ui()
        self._reload_articles()

    def _init_ui(self):
        """Создаёт поля КУСП, фабулы места/времени и каскадный выбор статьи, части и пунктов УК РФ."""
        f = QFormLayout(self)

        self.kusp_ed = QLineEdit()
        self.kusp_dt = QDateEdit(QDate.currentDate())
        self.kusp_dt.setCalendarPopup(True)
        self.app_ed = QLineEdit()
        self.place_ed = QLineEdit("г. Владивосток")
        self.crime_dt = QDateTimeEdit(QDateTime.currentDateTime())
        self.crime_dt.setCalendarPopup(True)

        uk_row = QHBoxLayout()
        self.art_cb = QComboBox()
        self.part_cb = QComboBox()
        self.pts_ed = QLineEdit()
        self.pts_ed.setPlaceholderText("пункты (напр. а, в)")
        self.all_chk = QCheckBox("Все статьи УК РФ")

        self.all_chk.stateChanged.connect(self._reload_articles)
        self.art_cb.currentIndexChanged.connect(self._reload_parts)
        self.part_cb.currentIndexChanged.connect(self._update_preview)
        self.pts_ed.textChanged.connect(self._update_preview)

        uk_row.addWidget(QLabel("Ст."))
        uk_row.addWidget(self.art_cb, stretch=2)
        uk_row.addWidget(QLabel("ч."))
        uk_row.addWidget(self.part_cb, stretch=1)
        uk_row.addWidget(QLabel("п."))
        uk_row.addWidget(self.pts_ed, stretch=1)
        uk_row.addWidget(self.all_chk)

        self.preview_lbl = QLabel()
        self.preview_lbl.setStyleSheet("color: #1E3A8A; font-weight: bold;")

        ok_b = QPushButton("💾 Сохранить эпизод")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(self._save)

        f.addRow("Номер КУСП *:", self.kusp_ed)
        f.addRow("Дата регистрации КУСП:", self.kusp_dt)
        f.addRow("Заявитель / потерпевший:", self.app_ed)
        f.addRow("Место совершения преступления:", self.place_ed)
        f.addRow("Дата и время совершения:", self.crime_dt)
        f.addRow("Квалификация (УК РФ) *:", uk_row)
        f.addRow("Итоговая формула:", self.preview_lbl)
        f.addRow("", ok_b)

    def _reload_articles(self):
        """Загружает статьи УК РФ с учётом подследственности ведомства сотрудника."""
        emp = self.current_user.employee
        ag = emp.department.agency_type if (emp and emp.department) else "ovd_investigation"
        items = UkJurisdictionService.get_articles_for_agency(ag, show_all=self.all_chk.isChecked())
        seen = {}
        for it in items:
            seen.setdefault(it["article"], it["title"])

        self.art_cb.blockSignals(True)
        self.art_cb.clear()
        for art, title in seen.items():
            self.art_cb.addItem(f"{art} — {title[:48]}", art)
        self.art_cb.blockSignals(False)
        self._reload_parts()

    def _reload_parts(self):
        """Заполняет список частей выбранной статьи УК РФ."""
        art = self.art_cb.currentData()
        rules = UkJurisdictionService.load_rules()
        parts = sorted({k.split(":")[1] for k in rules if k.startswith(f"{art}:")}) or ["1"]
        self.part_cb.blockSignals(True)
        self.part_cb.clear()
        for p in parts:
            self.part_cb.addItem("без части" if p == "0" else f"ч. {p}", p)
        self.part_cb.blockSignals(False)
        self._update_preview()

    def _update_preview(self):
        """Обновляет строку предпросмотра квалификации и категории тяжести преступления."""
        code = UkJurisdictionService.encode_uk_code(self.art_cb.currentData(), self.part_cb.currentData())
        qual = UkJurisdictionService.format_qualification(code, self.pts_ed.text())
        rule = UkJurisdictionService.get_rule_by_code(code)
        sev_label = SEVERITY_LABELS.get(rule.get("severity", "medium"), "")
        self.preview_lbl.setText(f"{qual} — {sev_label}")

    def _save(self):
        """Проверяет обязательные поля и возвращает словарь атрибутов эпизода."""
        kusp = self.kusp_ed.text().strip()
        if not kusp:
            QMessageBox.warning(self, "Проверка", "Укажите регистрационный номер КУСП.")
            return
        code = UkJurisdictionService.encode_uk_code(self.art_cb.currentData(), self.part_cb.currentData())
        qd_k = self.kusp_dt.date()
        self.result_data = {
            "kusp_number": kusp,
            "kusp_date": date(qd_k.year(), qd_k.month(), qd_k.day()),
            "applicant": self.app_ed.text().strip() or None,
            "crime_place": self.place_ed.text().strip() or None,
            "crime_start_datetime": self.crime_dt.dateTime().toPyDateTime(),
            "uk_code": code,
            "uk_points": self.pts_ed.text().strip() or None,
        }
        self.accept()
