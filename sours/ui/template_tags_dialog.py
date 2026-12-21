#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 15.12.2026
Last_edit: 15.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import QDialog, QTableWidgetItem, QApplication
from PyQt5.QtGui import QFont
from PyQt5.QtCore import Qt

from sours.services.document_generator import DocumentGenerator
from sours.ui.template_tags_dialog_ui import Ui_TemplateTagsDialog
from sours.ui.ui_helpers import configure_table

class TemplateTagsDialog(QDialog):
    """Интерактивный справочник Jinja2-тегов (спецслов) для вставки в шаблоны документов Word (.docx)."""

    def __init__(self, parent=None):
        """Инициализирует окно справочника тегов, заполняет разделы и загружает полный перечень тегов."""
        super().__init__(parent)
        self.ui = Ui_TemplateTagsDialog()
        self.ui.setupUi(self)
        self.catalog = DocumentGenerator.get_tags_catalog()

        self._bind_controls()
        self._reload_table()

    def _bind_controls(self):
        """Настраивает таблицу тегов, фильтр разделов и обработчики копирования в буфер обмена."""
        self.ui.hint_lbl.setStyleSheet(
            "background-color: #EFF6FF; color: #1E3A8A; padding: 8px 10px; "
            "border: 1px solid #BFDBFE; border-radius: 5px;"
        )
        self.ui.status_lbl.setStyleSheet("color: #475569; font-weight: 600;")

        configure_table(
            self.ui.tbl,
            ["Раздел", "Тег для шаблона", "Описание подставляемых данных", "Пример значения"],
            stretch_col=2,
            selectable_rows=True,
        )

        self.ui.cat_cb.addItem("Все разделы", "all")
        seen_cats = list(dict.fromkeys(item["category"] for item in self.catalog))
        for cat in seen_cats:
            self.ui.cat_cb.addItem(cat, cat)

        self.ui.cat_cb.currentIndexChanged.connect(self._reload_table)
        self.ui.search_ed.textChanged.connect(self._reload_table)
        self.ui.btn_copy.clicked.connect(self._copy_selected_tag)
        self.ui.tbl.doubleClicked.connect(self._copy_selected_tag)
        self.ui.btn_close.clicked.connect(self.accept)

    def _reload_table(self):
        """Фильтрует и отображает список тегов по выбранному разделу и поисковому запросу."""
        cat_filter = self.ui.cat_cb.currentData()
        query = self.ui.search_ed.text().strip().lower()

        filtered = []
        for item in self.catalog:
            if cat_filter and cat_filter != "all" and item["category"] != cat_filter:
                continue
            if query:
                haystack = f"{item['category']} {item['tag']} {item['desc']} {item['example']}".lower()
                if query not in haystack:
                    continue
            filtered.append(item)

        mono_font = QFont("Consolas", 10)
        mono_font.setBold(True)

        self.ui.tbl.setRowCount(len(filtered))
        for r, item in enumerate(filtered):
            it_tag = QTableWidgetItem(item["tag"])
            it_tag.setFont(mono_font)
            it_tag.setData(Qt.UserRole, item["tag"])

            self.ui.tbl.setItem(r, 0, QTableWidgetItem(item["category"]))
            self.ui.tbl.setItem(r, 1, it_tag)
            self.ui.tbl.setItem(r, 2, QTableWidgetItem(item["desc"]))
            self.ui.tbl.setItem(r, 3, QTableWidgetItem(item["example"]))

        self.ui.status_lbl.setText(f"Отображено тегов: {len(filtered)} из {len(self.catalog)}")

    def _copy_selected_tag(self):
        """Копирует выделенный тег (вместе со скобками {{ ... }}) в буфер обмена ОС."""
        row = self.ui.tbl.currentRow()
        if row < 0:
            return
        tag_text = self.ui.tbl.item(row, 1).data(Qt.UserRole)
        QApplication.clipboard().setText(tag_text)
        self.ui.status_lbl.setText(f"✅ Тег «{tag_text}» скопирован в буфер обмена — вставьте его в шаблон .docx")
