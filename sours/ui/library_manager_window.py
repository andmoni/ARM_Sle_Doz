#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import shutil
from pathlib import Path
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QComboBox, QPushButton,
    QFileDialog, QMessageBox
)

from sours.core.app_config import AppConfig
from sours.services.legal_library_service import LegalLibraryService, LIBRARY_SECTIONS

class LibraryManagerWindow(QDialog):
    """Окно пополнения правовой библиотеки документами (.docx, .txt, .md) и пакетами (.armlib)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🛠️ Управление правовой и методической библиотекой")
        self.resize(560, 240)
        self._init_ui()

    def _init_ui(self):
        """Создаёт элементы добавления отдельных документов в разделы и импорта пакетов обновления .armlib."""
        layout = QVBoxLayout(self)
        f = QFormLayout()

        self.sec_cb = QComboBox()
        for s in LIBRARY_SECTIONS:
            self.sec_cb.addItem(s, s)

        btn_add_doc = QPushButton("➕ Добавить файл (.docx / .txt / .md) в выбранный раздел")
        btn_add_doc.setObjectName("primaryBtn")
        btn_add_doc.clicked.connect(self._add_document)

        btn_imp_pkg = QPushButton("📦 Импортировать пакет обновления библиотеки (.armlib / .zip)")
        btn_imp_pkg.setObjectName("successBtn")
        btn_imp_pkg.clicked.connect(self._import_package)

        f.addRow("Целевой раздел:", self.sec_cb)
        f.addRow("", btn_add_doc)
        f.addRow("", btn_imp_pkg)
        layout.addLayout(f)

    def _add_document(self):
        """Копирует выбранный файл пользователя в указанный раздел правовой библиотеки."""
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Выберите документы для добавления", "", "Документы (*.docx *.txt *.md)"
        )
        if not paths:
            return
        target_dir = AppConfig.LEGAL_LIBRARY_DIR / self.sec_cb.currentData()
        target_dir.mkdir(parents=True, exist_ok=True)
        for p_str in paths:
            src = Path(p_str)
            shutil.copy2(str(src), str(target_dir / src.name))
        QMessageBox.information(self, "Библиотека обновлена", f"Добавлено файлов: {len(paths)}.")

    def _import_package(self):
        """Импортирует централизованный пакет обновления правовой базы (.armlib)."""
        pkg, _ = QFileDialog.getOpenFileName(
            self, "Выберите пакет правовой библиотеки", "", "ARM Library (*.armlib *.zip)"
        )
        if not pkg:
            return
        cnt = LegalLibraryService.import_armlib_package(Path(pkg))
        QMessageBox.information(self, "Пакет импортирован", f"Загружено документов в библиотеку: {cnt}.")
