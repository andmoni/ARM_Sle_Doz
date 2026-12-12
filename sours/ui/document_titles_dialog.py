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
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QListWidget, QMessageBox
)

from sours.services.inventory_service import InventoryService

class DocumentTitlesDialog(QDialog):
    """Редактор справочника типовых наименований процессуальных документов для внутренней описи."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📋 Справочник наименований документов внутренней описи")
        self.resize(740, 520)
        self._init_ui()
        self._load_titles()

    def _init_ui(self):
        """Создаёт строку добавления нового шаблона наименования и список существующих позиций."""
        layout = QVBoxLayout(self)

        add_row = QHBoxLayout()
        self.new_ed = QLineEdit()
        self.new_ed.setPlaceholderText("Введите новое типовое наименование документа для описи...")
        btn_add = QPushButton("➕ Добавить")
        btn_add.setObjectName("primaryBtn")
        btn_add.clicked.connect(self._add_item)
        add_row.addWidget(self.new_ed, stretch=1)
        add_row.addWidget(btn_add)
        layout.addLayout(add_row)

        self.list_w = QListWidget()
        layout.addWidget(self.list_w, stretch=1)

        btns = QHBoxLayout()
        btn_del = QPushButton("🗑️ Удалить выбранное")
        btn_del.clicked.connect(self._delete_item)
        btn_save = QPushButton("💾 Сохранить справочник")
        btn_save.setObjectName("successBtn")
        btn_save.clicked.connect(self._save)
        btns.addWidget(btn_del)
        btns.addStretch()
        btns.addWidget(btn_save)
        layout.addLayout(btns)

    def _load_titles(self):
        """Загружает наименования документов из data/document_titles.json."""
        self.list_w.clear()
        self.list_w.addItems(InventoryService.get_document_titles())

    def _add_item(self):
        """Добавляет новое наименование документа в список."""
        txt = self.new_ed.text().strip()
        if txt:
            self.list_w.addItem(txt)
            self.new_ed.clear()

    def _delete_item(self):
        """Удаляет выбранную строку из списка."""
        row = self.list_w.currentRow()
        if row >= 0:
            self.list_w.takeItem(row)

    def _save(self):
        """Сохраняет обновлённый список наименований на диск."""
        titles = [self.list_w.item(i).text() for i in range(self.list_w.count())]
        InventoryService.save_document_titles(titles)
        QMessageBox.information(self, "Сохранено", f"Сохранено наименований документов: {len(titles)}.")
        self.accept()
