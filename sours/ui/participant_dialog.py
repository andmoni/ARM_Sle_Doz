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
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox, QLineEdit,
    QComboBox, QCheckBox, QDateEdit, QTextEdit, QPushButton, QApplication, QMessageBox
)
from PyQt5.QtCore import QDate

from sours.core.labels_ru import LabelsRu
from sours.models.participant import Participant
from sours.services.participant_text_parser import ParticipantTextParser

class ParticipantDialog(QDialog):
    """Карточка участника уголовного процесса / проверки КУСП с автопарсером ИБД-Ф и копированием анкеты."""

    def __init__(self, participant: Optional[Participant] = None, material_mode: bool = False, parent=None):
        super().__init__(parent)
        self.participant = participant
        self.material_mode = material_mode
        self.result_data: Optional[Dict[str, Any]] = None

        self.setWindowTitle("Редактирование участника" if participant else "Новый участник")
        self.resize(680, 620)
        self._init_ui()
        if participant:
            self._load_participant(participant)

    def _init_ui(self):
        """Создаёт блок автопарсинга справок, форму анкетных данных и кнопки копирования/сохранения."""
        layout = QVBoxLayout(self)

        parse_grp = QGroupBox("Автозаполнение из текста справки ИБД-Ф / Роспаспорта")
        pv = QVBoxLayout(parse_grp)
        self.raw_ed = QTextEdit()
        self.raw_ed.setMaximumHeight(68)
        self.raw_ed.setPlaceholderText("Вставьте неструктурированный текст справки (ФИО, дата рождения, паспорт, адрес, телефон)...")
        btn_parse = QPushButton("🪄 Распознать и заполнить поля анкеты")
        btn_parse.clicked.connect(self._parse_text)
        pv.addWidget(self.raw_ed)
        pv.addWidget(btn_parse)
        layout.addWidget(parse_grp)

        f = QFormLayout()
        self.role_cb = QComboBox()
        roles = ("applicant", "eyewitness", "suspect", "victim", "witness") if self.material_mode else (
            "victim", "witness", "suspect", "accused", "lawyer", "specialist", "attestor"
        )
        for r_code in roles:
            self.role_cb.addItem(LabelsRu.participant_role(r_code), r_code)

        self.legal_chk = QCheckBox("Юридическое лицо / организация")
        self.fio_ed = QLineEdit()
        self.gender_cb = QComboBox()
        self.gender_cb.addItem("Мужской", "M")
        self.gender_cb.addItem("Женский", "F")

        self.bd_ed = QDateEdit(QDate(1990, 1, 1))
        self.bd_ed.setCalendarPopup(True)
        self.no_bd_chk = QCheckBox("Дата рождения не установлена")

        self.bplace_ed = QLineEdit()
        self.cit_ed = QLineEdit("Российская Федерация")
        self.reg_ed = QLineEdit()
        self.act_ed = QLineEdit()
        self.phone_ed = QLineEdit()
        self.doc_ed = QLineEdit()
        self.work_ed = QLineEdit()
        self.crim_ed = QLineEdit("Ранее не судим")

        self.meas_cb = QComboBox()
        self.meas_cb.setEditable(True)
        self.meas_cb.addItems([
            "",
            "Подписка о невыезде и надлежащем поведении",
            "Заключение под стражу",
            "Домашний арест",
            "Запрет определённых действий",
            "Обязательство о явке",
        ])
        self.meas_dl_ed = QDateEdit(QDate.currentDate().addMonths(2))
        self.meas_dl_ed.setCalendarPopup(True)
        self.has_meas_dl_chk = QCheckBox("Контролировать срок меры пресечения (стража / домашний арест)")

        f.addRow("Процессуальный статус *:", self.role_cb)
        f.addRow("", self.legal_chk)
        f.addRow("ФИО / Наименование *:", self.fio_ed)
        f.addRow("Пол:", self.gender_cb)
        f.addRow("Дата рождения:", self.bd_ed)
        f.addRow("", self.no_bd_chk)
        f.addRow("Место рождения:", self.bplace_ed)
        f.addRow("Гражданство:", self.cit_ed)
        f.addRow("Адрес регистрации:", self.reg_ed)
        f.addRow("Адрес проживания:", self.act_ed)
        f.addRow("Телефоны:", self.phone_ed)
        f.addRow("Паспорт / документ:", self.doc_ed)
        f.addRow("Место работы / учёбы:", self.work_ed)
        f.addRow("Сведения о судимости:", self.crim_ed)
        f.addRow("Мера пресечения:", self.meas_cb)
        f.addRow("", self.has_meas_dl_chk)
        f.addRow("Срок меры пресечения до:", self.meas_dl_ed)
        layout.addLayout(f)

        btns = QHBoxLayout()
        btn_copy = QPushButton("📋 Скопировать анкету для протокола")
        btn_copy.clicked.connect(self._copy_profile_to_clipboard)
        btn_ok = QPushButton("💾 Сохранить участника")
        btn_ok.setObjectName("successBtn")
        btn_ok.clicked.connect(self._save)
        btns.addWidget(btn_copy)
        btns.addStretch()
        btns.addWidget(btn_ok)
        layout.addLayout(btns)

    def _load_participant(self, p: Participant):
        """Заполняет поля формы данными редактируемого участника."""
        idx_r = self.role_cb.findData(p.role_type)
        if idx_r >= 0:
            self.role_cb.setCurrentIndex(idx_r)
        self.legal_chk.setChecked(bool(p.is_legal_entity))
        self.fio_ed.setText(p.full_name)
        idx_g = self.gender_cb.findData(p.gender)
        if idx_g >= 0:
            self.gender_cb.setCurrentIndex(idx_g)
        if p.birth_date:
            self.bd_ed.setDate(QDate(p.birth_date.year, p.birth_date.month, p.birth_date.day))
            self.no_bd_chk.setChecked(False)
        else:
            self.no_bd_chk.setChecked(True)
        self.bplace_ed.setText(p.birth_place or "")
        self.cit_ed.setText(p.citizenship or "")
        self.reg_ed.setText(p.registration_address or "")
        self.act_ed.setText(p.actual_address or "")
        self.phone_ed.setText(p.mobile_phones or "")
        self.doc_ed.setText(p.identity_document or "")
        self.work_ed.setText(p.workplace or "")
        self.crim_ed.setText(p.criminal_record or "")
        self.meas_cb.setCurrentText(p.preventive_measure or "")
        if p.measure_deadline:
            self.has_meas_dl_chk.setChecked(True)
            self.meas_dl_ed.setDate(QDate(p.measure_deadline.year, p.measure_deadline.month, p.measure_deadline.day))

    def _parse_text(self):
        """Распознаёт установочные данные из текста справки ИБД-Ф / Роспаспорта."""
        parsed = ParticipantTextParser.parse_raw_text(self.raw_ed.toPlainText())
        if not parsed:
            QMessageBox.information(self, "Автопарсер", "Не удалось выделить анкетные данные из текста.")
            return
        if "full_name" in parsed:
            self.fio_ed.setText(parsed["full_name"])
        if "gender" in parsed:
            idx = self.gender_cb.findData(parsed["gender"])
            if idx >= 0:
                self.gender_cb.setCurrentIndex(idx)
        if "birth_date" in parsed:
            bd = parsed["birth_date"]
            self.bd_ed.setDate(QDate(bd.year, bd.month, bd.day))
            self.no_bd_chk.setChecked(False)
        if "identity_document" in parsed:
            self.doc_ed.setText(parsed["identity_document"])
        if "registration_address" in parsed:
            self.reg_ed.setText(parsed["registration_address"])
        if "actual_address" in parsed:
            self.act_ed.setText(parsed["actual_address"])
        if "mobile_phones" in parsed:
            self.phone_ed.setText(parsed["mobile_phones"])

    def _copy_profile_to_clipboard(self):
        """Копирует связный абзац установочных данных участника в буфер обмена для вставки в протокол."""
        fio = self.fio_ed.text().strip() or "—"
        bd_s = "не установлена" if self.no_bd_chk.isChecked() else f"{self.bd_ed.date().toString('dd.MM.yyyy')} г.р."
        text_block = (
            f"{fio}, {bd_s}, уроженец(ка): {self.bplace_ed.text().strip() or '—'}, "
            f"гражданство: {self.cit_ed.text().strip() or 'РФ'}, "
            f"зарегистрирован(а) по адресу: {self.reg_ed.text().strip() or '—'}, "
            f"фактически проживает: {self.act_ed.text().strip() or self.reg_ed.text().strip() or '—'}, "
            f"место работы (учёбы): {self.work_ed.text().strip() or 'не работает'}, "
            f"сведения о судимости: {self.crim_ed.text().strip() or 'ранее не судим(а)'}, "
            f"документ, удостоверяющий личность: {self.doc_ed.text().strip() or '—'}, "
            f"телефон: {self.phone_ed.text().strip() or '—'}."
        )
        QApplication.clipboard().setText(text_block)
        QMessageBox.information(self, "Скопировано", "Установочные данные участника скопированы в буфер обмена.")

    def _save(self):
        """Проверяет заполнение обязательных полей и возвращает словарь данных участника."""
        fio = self.fio_ed.text().strip()
        if not fio:
            QMessageBox.warning(self, "Проверка", "Укажите ФИО или наименование организации.")
            return
        qd_bd = self.bd_ed.date()
        qd_ml = self.meas_dl_ed.date()
        self.result_data = {
            "role_type": self.role_cb.currentData(),
            "is_legal_entity": self.legal_chk.isChecked(),
            "full_name": fio,
            "gender": self.gender_cb.currentData(),
            "birth_date": None if self.no_bd_chk.isChecked() else date(qd_bd.year(), qd_bd.month(), qd_bd.day()),
            "birth_place": self.bplace_ed.text().strip() or None,
            "citizenship": self.cit_ed.text().strip() or None,
            "registration_address": self.reg_ed.text().strip() or None,
            "actual_address": self.act_ed.text().strip() or None,
            "mobile_phones": self.phone_ed.text().strip() or None,
            "identity_document": self.doc_ed.text().strip() or None,
            "workplace": self.work_ed.text().strip() or None,
            "criminal_record": self.crim_ed.text().strip() or None,
            "preventive_measure": self.meas_cb.currentText().strip() or None,
            "measure_deadline": date(qd_ml.year(), qd_ml.month(), qd_ml.day()) if self.has_meas_dl_chk.isChecked() else None,
        }
        self.accept()
