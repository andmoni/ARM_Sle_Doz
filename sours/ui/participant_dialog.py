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
from PyQt5.QtWidgets import QDialog, QApplication, QMessageBox
from PyQt5.QtCore import QDate

from sours.core.labels_ru import LabelsRu
from sours.models.participant import Participant
from sours.services.participant_text_parser import ParticipantTextParser
from sours.ui.participant_dialog_ui import Ui_ParticipantDialog

class ParticipantDialog(QDialog):
    """Карточка участника уголовного процесса / проверки КУСП с автопарсером ИБД-Ф и копированием анкеты."""

    def __init__(self, participant: Optional[Participant] = None, material_mode: bool = False, parent=None):
        """Инициализирует карточку участника и загружает данные при редактировании."""
        super().__init__(parent)
        self.ui = Ui_ParticipantDialog()
        self.ui.setupUi(self)
        self.participant = participant
        self.material_mode = material_mode
        self.result_data: Optional[Dict[str, Any]] = None

        self.setWindowTitle("Редактирование участника" if participant else "Новый участник")
        self._bind_controls()
        if participant:
            self._load_participant(participant)

    def _bind_controls(self):
        """Заполняет списки процессуальных статусов, мер пресечения и привязывает сигналы."""
        roles = ("applicant", "eyewitness", "suspect", "victim", "witness") if self.material_mode else (
            "victim", "witness", "suspect", "accused", "lawyer", "specialist", "attestor"
        )
        for r_code in roles:
            self.ui.role_cb.addItem(LabelsRu.participant_role(r_code), r_code)

        self.ui.gender_cb.addItem("Мужской", "M")
        self.ui.gender_cb.addItem("Женский", "F")
        self.ui.bd_ed.setDate(QDate(1990, 1, 1))
        self.ui.meas_dl_ed.setDate(QDate.currentDate().addMonths(2))

        self.ui.meas_cb.addItems([
            "",
            "Подписка о невыезде и надлежащем поведении",
            "Заключение под стражу",
            "Домашний арест",
            "Запрет определённых действий",
            "Обязательство о явке",
        ])

        self.ui.btn_parse.clicked.connect(self._parse_text)
        self.ui.btn_copy.clicked.connect(self._copy_profile_to_clipboard)
        self.ui.btn_ok.clicked.connect(self._save)

    def _load_participant(self, p: Participant):
        """Заполняет поля формы данными редактируемого участника."""
        idx_r = self.ui.role_cb.findData(p.role_type)
        if idx_r >= 0:
            self.ui.role_cb.setCurrentIndex(idx_r)
        self.ui.legal_chk.setChecked(bool(p.is_legal_entity))
        self.ui.fio_ed.setText(p.full_name)
        idx_g = self.ui.gender_cb.findData(p.gender)
        if idx_g >= 0:
            self.ui.gender_cb.setCurrentIndex(idx_g)
        if p.birth_date:
            self.ui.bd_ed.setDate(QDate(p.birth_date.year, p.birth_date.month, p.birth_date.day))
            self.ui.no_bd_chk.setChecked(False)
        else:
            self.ui.no_bd_chk.setChecked(True)
        self.ui.bplace_ed.setText(p.birth_place or "")
        self.ui.cit_ed.setText(p.citizenship or "")
        self.ui.reg_ed.setText(p.registration_address or "")
        self.ui.act_ed.setText(p.actual_address or "")
        self.ui.phone_ed.setText(p.mobile_phones or "")
        self.ui.doc_ed.setText(p.identity_document or "")
        self.ui.work_ed.setText(p.workplace or "")
        self.ui.crim_ed.setText(p.criminal_record or "")
        self.ui.meas_cb.setCurrentText(p.preventive_measure or "")
        if p.measure_deadline:
            self.ui.has_meas_dl_chk.setChecked(True)
            self.ui.meas_dl_ed.setDate(QDate(p.measure_deadline.year, p.measure_deadline.month, p.measure_deadline.day))

    def _parse_text(self):
        """Распознаёт установочные данные из текста справки ИБД-Ф / Роспаспорта."""
        parsed = ParticipantTextParser.parse_raw_text(self.ui.raw_ed.toPlainText())
        if not parsed:
            QMessageBox.information(self, "Автопарсер", "Не удалось выделить анкетные данные из текста.")
            return
        if "full_name" in parsed:
            self.ui.fio_ed.setText(parsed["full_name"])
        if "gender" in parsed:
            idx = self.ui.gender_cb.findData(parsed["gender"])
            if idx >= 0:
                self.ui.gender_cb.setCurrentIndex(idx)
        if "birth_date" in parsed:
            bd = parsed["birth_date"]
            self.ui.bd_ed.setDate(QDate(bd.year, bd.month, bd.day))
            self.ui.no_bd_chk.setChecked(False)
        if "identity_document" in parsed:
            self.ui.doc_ed.setText(parsed["identity_document"])
        if "registration_address" in parsed:
            self.ui.reg_ed.setText(parsed["registration_address"])
        if "actual_address" in parsed:
            self.ui.act_ed.setText(parsed["actual_address"])
        if "mobile_phones" in parsed:
            self.ui.phone_ed.setText(parsed["mobile_phones"])

    def _copy_profile_to_clipboard(self):
        """Копирует связный абзац установочных данных участника в буфер обмена для вставки в протокол."""
        fio = self.ui.fio_ed.text().strip() or "—"
        bd_s = "не установлена" if self.ui.no_bd_chk.isChecked() else f"{self.ui.bd_ed.date().toString('dd.MM.yyyy')} г.р."
        text_block = (
            f"{fio}, {bd_s}, уроженец(ка): {self.ui.bplace_ed.text().strip() or '—'}, "
            f"гражданство: {self.ui.cit_ed.text().strip() or 'РФ'}, "
            f"зарегистрирован(а) по адресу: {self.ui.reg_ed.text().strip() or '—'}, "
            f"фактически проживает: {self.ui.act_ed.text().strip() or self.ui.reg_ed.text().strip() or '—'}, "
            f"место работы (учёбы): {self.ui.work_ed.text().strip() or 'не работает'}, "
            f"сведения о судимости: {self.ui.crim_ed.text().strip() or 'ранее не судим(а)'}, "
            f"документ, удостоверяющий личность: {self.ui.doc_ed.text().strip() or '—'}, "
            f"телефон: {self.ui.phone_ed.text().strip() or '—'}."
        )
        QApplication.clipboard().setText(text_block)
        QMessageBox.information(self, "Скопировано", "Установочные данные участника скопированы в буфер обмена.")

    def _save(self):
        """Проверяет заполнение обязательных полей и сохраняет словарь атрибутов участника."""
        fio = self.ui.fio_ed.text().strip()
        if not fio:
            QMessageBox.warning(self, "Проверка", "Укажите ФИО или наименование организации.")
            return
        qd_bd = self.ui.bd_ed.date()
        qd_ml = self.ui.meas_dl_ed.date()
        self.result_data = {
            "role_type": self.ui.role_cb.currentData(),
            "is_legal_entity": self.ui.legal_chk.isChecked(),
            "full_name": fio,
            "gender": self.ui.gender_cb.currentData(),
            "birth_date": None if self.ui.no_bd_chk.isChecked() else date(qd_bd.year(), qd_bd.month(), qd_bd.day()),
            "birth_place": self.ui.bplace_ed.text().strip() or None,
            "citizenship": self.ui.cit_ed.text().strip() or None,
            "registration_address": self.ui.reg_ed.text().strip() or None,
            "actual_address": self.ui.act_ed.text().strip() or None,
            "mobile_phones": self.ui.phone_ed.text().strip() or None,
            "identity_document": self.ui.doc_ed.text().strip() or None,
            "workplace": self.ui.work_ed.text().strip() or None,
            "criminal_record": self.ui.crim_ed.text().strip() or None,
            "preventive_measure": self.ui.meas_cb.currentText().strip() or None,
            "measure_deadline": date(qd_ml.year(), qd_ml.month(), qd_ml.day()) if self.ui.has_meas_dl_chk.isChecked() else None,
        }
        self.accept()

