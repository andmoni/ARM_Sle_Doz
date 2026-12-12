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
    QDialog, QVBoxLayout, QFormLayout, QComboBox, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QMessageBox
)
from PyQt5.QtCore import Qt

from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.services.character_request_service import CharacterRequestService, CHARACTER_REQUEST_PRESETS

class CharacterRequestDialog(QDialog):
    """Диалог пакетного формирования запросов характеризующего материала в отношении участника дела."""

    def __init__(self, case: CriminalCase, current_user: User, parent=None):
        super().__init__(parent)
        self.case = case
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.setWindowTitle(f"📋 Пакет запросов характеризующего материала — УД № {case.case_number}")
        self.resize(620, 420)
        self._init_ui()

    def _init_ui(self):
        """Создаёт выпадающий список участников и перечень пресетов запросов с чекбоксами."""
        layout = QVBoxLayout(self)
        f = QFormLayout()

        self.part_cb = QComboBox()
        for p in self.case.participants:
            if not p.is_deleted and not p.is_legal_entity:
                self.part_cb.addItem(f"{p.full_name} ({LabelsRu.participant_role(p.role_type)})", p)

        f.addRow("Участник дела *:", self.part_cb)
        layout.addLayout(f)

        layout.addWidget(QLabel("<b>Отметьте необходимые запросы характеризующего материала:</b>"))
        self.preset_list = QListWidget()
        for code, title in CHARACTER_REQUEST_PRESETS:
            li = QListWidgetItem(title)
            li.setFlags(li.flags() | Qt.ItemIsUserCheckable)
            li.setCheckState(Qt.Checked if code in ("ic_conviction", "uup_residence", "narcology", "psychoneurology") else Qt.Unchecked)
            li.setData(Qt.UserRole, code)
            self.preset_list.addItem(li)
        layout.addWidget(self.preset_list, stretch=1)

        btn_gen = QPushButton("🚀 Сформировать выбранные запросы (.docx)")
        btn_gen.setObjectName("successBtn")
        btn_gen.clicked.connect(self._generate)
        layout.addWidget(btn_gen, alignment=Qt.AlignRight)

    def _generate(self):
        """Формирует отмеченные запросы характеристик и сохраняет их в папку 'запросы и поручения'."""
        part = self.part_cb.currentData()
        if not part:
            QMessageBox.warning(self, "Проверка", "В деле отсутствуют физические лица для направления запросов.")
            return

        codes = [
            self.preset_list.item(i).data(Qt.UserRole)
            for i in range(self.preset_list.count())
            if self.preset_list.item(i).checkState() == Qt.Checked
        ]
        if not codes:
            QMessageBox.warning(self, "Проверка", "Отметьте хотя бы один вид запроса.")
            return

        files = CharacterRequestService.generate_requests_for_participant(
            self.session, self.case, part, codes, self.current_user
        )
        QMessageBox.information(
            self,
            "Запросы сформированы",
            f"Создано документов: {len(files)} шт.\nСохранены в подпапку «запросы и поручения».",
        )
        self.accept()
