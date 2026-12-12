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
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QComboBox,
    QLineEdit, QTextEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QMessageBox
)
from PyQt5.QtCore import Qt

from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.services.participant_service import ParticipantAndEvidenceService, STORAGE_CATEGORY_LABELS

class EvidenceItemDialog(QDialog):
    """Диалог приобщения вещественного доказательства / изъятого предмета."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.result_data: Optional[Dict[str, Any]] = None
        self.setWindowTitle("Приобщение вещественного доказательства / изъятого предмета")
        self.resize(520, 280)
        self._init_ui()

    def _init_ui(self):
        """Создаёт форму ввода наименования объекта, примет, категории хранения и статуса."""
        f = QFormLayout(self)
        self.name_ed = QLineEdit()
        self.feat_ed = QTextEdit()
        self.feat_ed.setMaximumHeight(70)
        self.feat_ed.setPlaceholderText("Серийный номер, IMEI, цвет, габариты, упаковка...")

        self.cat_cb = QComboBox()
        for k, v in STORAGE_CATEGORY_LABELS.items():
            self.cat_cb.addItem(v, k)

        self.loc_ed = QLineEdit()
        self.loc_ed.setPlaceholderText("№ квитанции КХВД / адрес стоянки / номер ячейки...")

        self.st_cb = QComboBox()
        for st_code in ("attached", "returned", "destroyed", "transferred"):
            self.st_cb.addItem(LabelsRu.evidence_status(st_code), st_code)

        ok_b = QPushButton("💾 Сохранить объект")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(self._save)

        f.addRow("Наименование объекта *:", self.name_ed)
        f.addRow("Индивидуальные признаки:", self.feat_ed)
        f.addRow("Категория хранения:", self.cat_cb)
        f.addRow("Детали места / квитанция:", self.loc_ed)
        f.addRow("Процессуальный статус:", self.st_cb)
        f.addRow("", ok_b)

    def _save(self):
        """Проверяет заполнение наименования и возвращает словарь данных вещдока."""
        nm = self.name_ed.text().strip()
        if not nm:
            QMessageBox.warning(self, "Проверка", "Укажите наименование вещественного доказательства.")
            return
        self.result_data = {
            "item_name": nm,
            "individual_features": self.feat_ed.toPlainText().strip() or None,
            "storage_category": self.cat_cb.currentData(),
            "storage_location_detail": self.loc_ed.text().strip() or None,
            "status": self.st_cb.currentData(),
        }
        self.accept()

class EvidenceRegistryWindow(QDialog):
    """Сквозной реестр вещественных доказательств подразделения (дела в производстве, архив и КУСП)."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.setWindowTitle("📦 Сводный реестр вещественных доказательств отдела и архива")
        self.resize(1140, 620)
        self._init_ui()
        self._reload()

    def _init_ui(self):
        """Создаёт фильтры по месту хранения, статусу дела и сквозному поиску по приметам."""
        layout = QVBoxLayout(self)
        top = QHBoxLayout()

        self.cat_cb = QComboBox()
        self.cat_cb.addItem("Все места хранения", "all")
        for k, v in STORAGE_CATEGORY_LABELS.items():
            self.cat_cb.addItem(v, k)
        self.cat_cb.currentIndexChanged.connect(self._reload)

        self.scope_cb = QComboBox()
        self.scope_cb.addItem("Все дела и архив", "all")
        self.scope_cb.addItem("Только дела в производстве", "in_progress")
        self.scope_cb.addItem("Архивные / оконченные / приостановленные", "archive")
        self.scope_cb.currentIndexChanged.connect(self._reload)

        self.search_ed = QLineEdit()
        self.search_ed.setPlaceholderText("Поиск по названию, IMEI, серийному номеру или № дела...")
        self.search_ed.textChanged.connect(self._reload)

        top.addWidget(QLabel("Место хранения:"))
        top.addWidget(self.cat_cb)
        top.addWidget(self.scope_cb)
        top.addWidget(self.search_ed, stretch=1)
        layout.addLayout(top)

        self.tbl = QTableWidget(0, 6)
        self.tbl.setHorizontalHeaderLabels([
            "№ УД / КУСП", "Состояние дела", "Наименование объекта",
            "Категория хранения", "Индивидуальные признаки", "Статус вещдока"
        ])
        self.tbl.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl.doubleClicked.connect(self._open_case)
        layout.addWidget(self.tbl)

    def _reload(self):
        """Обновляет таблицу сводного реестра вещдоков с русскими наименованиями статусов."""
        rows = ParticipantAndEvidenceService.get_all_evidence_registry(
            self.session,
            category_filter=self.cat_cb.currentData(),
            scope_filter=self.scope_cb.currentData(),
            search_text=self.search_ed.text(),
        )
        self.tbl.setRowCount(len(rows))
        for r, it in enumerate(rows):
            c0 = QTableWidgetItem(it["case_number"])
            c0.setData(Qt.UserRole, it["case_id"])
            st_case = LabelsRu.case_status(it["case_status"]) if it["case_id"] else LabelsRu.material_status(it["case_status"])
            self.tbl.setItem(r, 0, c0)
            self.tbl.setItem(r, 1, QTableWidgetItem(st_case))
            self.tbl.setItem(r, 2, QTableWidgetItem(it["item_name"]))
            self.tbl.setItem(r, 3, QTableWidgetItem(it["storage_label"]))
            self.tbl.setItem(r, 4, QTableWidgetItem(it["features"]))
            self.tbl.setItem(r, 5, QTableWidgetItem(LabelsRu.evidence_status(it["status"])))

    def _open_case(self):
        """Открывает карточку связанного уголовного дела."""
        row = self.tbl.currentRow()
        if row >= 0:
            cid = self.tbl.item(row, 0).data(Qt.UserRole)
            if cid:
                from sours.ui.case_card_window import CaseCardWindow
                CaseCardWindow(cid, self.current_user, parent=self).exec_()
                self._reload()
