#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import QDialog, QMessageBox

from sours.services.inventory_service import InventoryService
from sours.ui.document_titles_dialog_ui import Ui_DocumentTitlesDialog

class DocumentTitlesDialog(QDialog):
    """Редактор справочника типовых наименований процессуальных документов для внутренней описи."""

    def __init__(self, parent=None):
        """Инициализирует форму справочника наименований описи и загружает текущий список шаблонов."""
        super().__init__(parent)
        self.ui = Ui_DocumentTitlesDialog()
        self.ui.setupUi(self)

        # Привязываем обработчики кнопок добавления, удаления и сохранения справочника
        self.ui.btn_add.clicked.connect(self._add_item)
        self.ui.new_ed.returnPressed.connect(self._add_item)
        self.ui.btn_del.clicked.connect(self._delete_item)
        self.ui.btn_save.clicked.connect(self._save)

        self._load_titles()

    def _load_titles(self):
        """Загружает наименования документов из файла data/document_titles.json."""
        self.ui.list_w.clear()
        self.ui.list_w.addItems(InventoryService.get_document_titles())

    def _add_item(self):
        """Добавляет новое наименование документа в конец списка."""
        txt = self.ui.new_ed.text().strip()
        if txt:
            self.ui.list_w.addItem(txt)
            self.ui.new_ed.clear()

    def _delete_item(self):
        """Удаляет выбранную строку из списка наименований."""
        row = self.ui.list_w.currentRow()
        if row >= 0:
            self.ui.list_w.takeItem(row)

    def _save(self):
        """Сохраняет обновлённый перечень типовых наименований в JSON-справочник."""
        titles = [self.ui.list_w.item(i).text() for i in range(self.ui.list_w.count())]
        InventoryService.save_document_titles(titles)
        QMessageBox.information(self, "Сохранено", f"Сохранено наименований документов: {len(titles)}.")
        self.accept()
