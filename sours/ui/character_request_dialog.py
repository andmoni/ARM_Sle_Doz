#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import QDialog, QListWidgetItem, QMessageBox
from PyQt5.QtCore import Qt

from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.services.character_request_service import CharacterRequestService, CHARACTER_REQUEST_PRESETS
from sours.ui.character_request_dialog_ui import Ui_CharacterRequestDialog

class CharacterRequestDialog(QDialog):
    """Диалог пакетного формирования запросов характеризующего материала в отношении участника дела."""

    def __init__(self, case: CriminalCase, current_user: User, parent=None):
        """Инициализирует диалог запросов характеристик и заполняет список физических лиц дела."""
        super().__init__(parent)
        self.ui = Ui_CharacterRequestDialog()
        self.ui.setupUi(self)
        self.case = case
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.setWindowTitle(f"📋 Пакет запросов характеризующего материала — УД № {case.case_number}")

        # Загружаем только физических лиц (исключая организации)
        for p in self.case.participants:
            if not p.is_deleted and not p.is_legal_entity:
                self.ui.part_cb.addItem(f"{p.full_name} ({LabelsRu.participant_role(p.role_type)})", p)

        # Заполняем перечень типовых запросов с предустановленными отметками для основных проверок
        default_checked = ("ic_conviction", "uup_residence", "narcology", "psychoneurology")
        for code, title in CHARACTER_REQUEST_PRESETS:
            li = QListWidgetItem(title)
            li.setFlags(li.flags() | Qt.ItemIsUserCheckable)
            li.setCheckState(Qt.Checked if code in default_checked else Qt.Unchecked)
            li.setData(Qt.UserRole, code)
            self.ui.preset_list.addItem(li)

        self.ui.btn_gen.clicked.connect(self._generate)

    def _generate(self):
        """Формирует отмеченные запросы характеристик и сохраняет их в папку 'запросы и поручения'."""
        part = self.ui.part_cb.currentData()
        if not part:
            QMessageBox.warning(self, "Проверка", "В деле отсутствуют физические лица для направления запросов.")
            return

        codes = [
            self.ui.preset_list.item(i).data(Qt.UserRole)
            for i in range(self.ui.preset_list.count())
            if self.ui.preset_list.item(i).checkState() == Qt.Checked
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
