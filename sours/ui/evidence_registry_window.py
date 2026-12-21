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
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QLineEdit, QTextEdit, QPushButton,
    QTableWidgetItem, QMessageBox
)
from PyQt5.QtCore import Qt

from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.services.participant_service import ParticipantAndEvidenceService, STORAGE_CATEGORY_LABELS
from sours.ui.evidence_registry_window_ui import Ui_EvidenceRegistryWindow
from sours.ui.ui_helpers import configure_table

class EvidenceItemDialog(QDialog):
    """Диалог приобщения вещественного доказательства / изъятого предмета по делу или КУСП."""

    def __init__(self, parent=None):
        """Инициализирует диалог ввода атрибутов вещественного доказательства."""
        super().__init__(parent)
        self.result_data: Optional[Dict[str, Any]] = None
        self.setWindowTitle("Приобщение вещественного доказательства / изъятого предмета")
        self.resize(520, 280)
        self._init_ui()

    def _init_ui(self):
        """Создаёт форму ввода наименования объекта, примет, категории хранения и процессуального статуса."""
        f = QFormLayout(self)

        self.name_ed = QLineEdit()
        self.feat_ed = QTextEdit()
        self.feat_ed.setMaximumHeight(70)
        self.feat_ed.setPlaceholderText("Серийный номер, IMEI, цвет, габариты, упаковка...")

        # Заполняем перечень мест хранения вещественных доказательств (ст. 82 УПК РФ)
        self.cat_cb = QComboBox()
        for k, v in STORAGE_CATEGORY_LABELS.items():
            self.cat_cb.addItem(v, k)

        self.loc_ed = QLineEdit()
        self.loc_ed.setPlaceholderText("№ квитанции КХВД / адрес стоянки / номер ячейки...")

        # Заполняем перечень процессуальных статусов вещдока с русской локализацией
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
        """Проверяет заполнение наименования и формирует словарь атрибутов вещдока."""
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
        """Инициализирует сводный реестр вещдоков, настраивает фильтры и загружает записи."""
        super().__init__(parent)
        self.ui = Ui_EvidenceRegistryWindow()
        self.ui.setupUi(self)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()

        # Фильтр по месту хранения
        self.ui.cat_cb.addItem("Все места хранения", "all")
        for k, v in STORAGE_CATEGORY_LABELS.items():
            self.ui.cat_cb.addItem(v, k)
        self.ui.cat_cb.currentIndexChanged.connect(self._reload)

        # Фильтр по состоянию уголовного дела или архива
        for label, code in (
            ("Все дела и архив", "all"),
            ("Только дела в производстве", "in_progress"),
            ("Архивные / оконченные / приостановленные", "archive"),
        ):
            self.ui.scope_cb.addItem(label, code)
        self.ui.scope_cb.currentIndexChanged.connect(self._reload)
        self.ui.search_ed.textChanged.connect(self._reload)

        # Настройка таблицы с автоматической шириной столбцов
        configure_table(
            self.ui.tbl,
            ["№ УД / КУСП", "Состояние дела", "Наименование объекта", "Категория хранения", "Индивидуальные признаки", "Статус вещдока"],
            stretch_col=2,
        )
        self.ui.tbl.doubleClicked.connect(self._open_case)
        self._reload()

    def _reload(self):
        """Обновляет таблицу сводного реестра вещдоков по выбранным фильтрам и поисковому запросу."""
        rows = ParticipantAndEvidenceService.get_all_evidence_registry(
            self.session,
            category_filter=self.ui.cat_cb.currentData(),
            scope_filter=self.ui.scope_cb.currentData(),
            search_text=self.ui.search_ed.text(),
        )
        self.ui.tbl.setRowCount(len(rows))
        for r, it in enumerate(rows):
            c0 = QTableWidgetItem(it["case_number"])
            c0.setData(Qt.UserRole, it["case_id"])
            st_case = LabelsRu.case_status(it["case_status"]) if it["case_id"] else LabelsRu.material_status(it["case_status"])
            self.ui.tbl.setItem(r, 0, c0)
            self.ui.tbl.setItem(r, 1, QTableWidgetItem(st_case))
            self.ui.tbl.setItem(r, 2, QTableWidgetItem(it["item_name"]))
            self.ui.tbl.setItem(r, 3, QTableWidgetItem(it["storage_label"]))
            self.ui.tbl.setItem(r, 4, QTableWidgetItem(it["features"]))
            self.ui.tbl.setItem(r, 5, QTableWidgetItem(LabelsRu.evidence_status(it["status"])))

    def _open_case(self):
        """Открывает карточку связанного уголовного дела по двойному клику на строке."""
        row = self.ui.tbl.currentRow()
        if row >= 0:
            cid = self.ui.tbl.item(row, 0).data(Qt.UserRole)
            if cid:
                from sours.ui.case_card_window import CaseCardWindow
                CaseCardWindow(cid, self.current_user, parent=self).exec_()
                self._reload()
