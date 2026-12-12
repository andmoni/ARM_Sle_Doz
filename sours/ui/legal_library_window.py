#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import os
import platform
import subprocess
from pathlib import Path
from docx import Document
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QLineEdit, QPushButton,
    QSplitter, QListWidget, QListWidgetItem, QTextBrowser, QApplication
)
from PyQt5.QtCore import Qt

from sours.models.user import User
from sours.services.legal_library_service import LegalLibraryService, LIBRARY_SECTIONS

class LegalLibraryWindow(QDialog):
    """Окно просмотра правовой и методической библиотеки с поиском по тексту и копированием фрагментов."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.setWindowTitle("📚 Правовая и методическая библиотека следователя / дознавателя")
        self.resize(1120, 660)
        self._init_ui()
        self._reload_list()

    def _init_ui(self):
        """Создаёт панель фильтрации по разделам/тексту, список документов и область предпросмотра."""
        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        self.sec_cb = QComboBox()
        self.sec_cb.addItem("Все разделы библиотеки", "all")
        for s in LIBRARY_SECTIONS:
            self.sec_cb.addItem(s, s)
        self.sec_cb.currentIndexChanged.connect(self._reload_list)

        self.search_ed = QLineEdit()
        self.search_ed.setPlaceholderText("Поиск по названию или тексту кодексов, пленумов ВС РФ, методик...")
        self.search_ed.textChanged.connect(self._reload_list)

        btn_copy = QPushButton("📋 Копировать текст")
        btn_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.viewer.toPlainText()))

        btn_open_ext = QPushButton("📄 Открыть в Word / редакторе")
        btn_open_ext.clicked.connect(self._open_external)

        btn_mgr = QPushButton("🛠️ Управление библиотекой")
        btn_mgr.setVisible(self.current_user.role in ("chief", "admin"))
        btn_mgr.clicked.connect(self._open_manager)

        top.addWidget(self.sec_cb)
        top.addWidget(self.search_ed, stretch=1)
        top.addWidget(btn_copy)
        top.addWidget(btn_open_ext)
        top.addWidget(btn_mgr)
        layout.addLayout(top)

        split = QSplitter(Qt.Horizontal)
        self.doc_list = QListWidget()
        self.doc_list.currentItemChanged.connect(self._on_doc_selected)
        self.viewer = QTextBrowser()
        split.addWidget(self.doc_list)
        split.addWidget(self.viewer)
        split.setSizes([360, 740])
        layout.addWidget(split, stretch=1)

    def _reload_list(self):
        """Загружает отфильтрованный перечень документов правовой библиотеки."""
        self.doc_list.clear()
        items = LegalLibraryService.search_documents(self.search_ed.text(), self.sec_cb.currentData())
        for it in items:
            li = QListWidgetItem(f"{it['title']}\n[{it['section']}]")
            li.setData(Qt.UserRole, it["path"])
            self.doc_list.addItem(li)
        if self.doc_list.count() > 0:
            self.doc_list.setCurrentRow(0)

    def _on_doc_selected(self, curr: QListWidgetItem | None):
        """Отображает содержимое выбранного документа (.txt, .md или .docx) в области предпросмотра."""
        if not curr:
            self.viewer.clear()
            return
        p = Path(curr.data(Qt.UserRole))
        if not p.exists():
            return
        if p.suffix.lower() == ".md":
            self.viewer.setMarkdown(p.read_text(encoding="utf-8", errors="ignore"))
        elif p.suffix.lower() == ".txt":
            self.viewer.setPlainText(p.read_text(encoding="utf-8", errors="ignore"))
        elif p.suffix.lower() == ".docx":
            doc = Document(str(p))
            self.viewer.setPlainText("\n".join(par.text for par in doc.paragraphs))

    def _open_external(self):
        """Открывает выбранный документ во внешнем приложении операционной системы."""
        curr = self.doc_list.currentItem()
        if not curr:
            return
        fpath = curr.data(Qt.UserRole)
        if fpath and os.path.exists(fpath):
            if platform.system().lower().startswith("win"):
                os.startfile(fpath)
            else:
                subprocess.Popen(["xdg-open", fpath])

    def _open_manager(self):
        """Открывает окно управления и пополнения правовой библиотеки."""
        from sours.ui.library_manager_window import LibraryManagerWindow
        LibraryManagerWindow(parent=self).exec_()
        self._reload_list()
