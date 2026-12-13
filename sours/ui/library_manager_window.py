#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import shutil
from pathlib import Path
from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox

from sours.core.app_config import AppConfig
from sours.services.legal_library_service import LegalLibraryService, LIBRARY_SECTIONS
from sours.ui.library_manager_window_ui import Ui_LibraryManagerWindow

class LibraryManagerWindow(QDialog):
    """Окно пополнения правовой библиотеки документами (.docx, .txt, .md) и пакетами (.armlib)."""

    def __init__(self, parent=None):
        """Инициализирует форму управления правовой библиотекой и заполняет список разделов."""
        super().__init__(parent)
        self.ui = Ui_LibraryManagerWindow()
        self.ui.setupUi(self)

        # Заполняем выпадающий список шестью тематическими разделами библиотеки
        for section_name in LIBRARY_SECTIONS:
            self.ui.sec_cb.addItem(section_name, section_name)

        self.ui.btn_add_doc.clicked.connect(self._add_document)
        self.ui.btn_imp_pkg.clicked.connect(self._import_package)

    def _add_document(self):
        """Копирует выбранные пользователем файлы в указанный раздел правовой библиотеки."""
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Выберите документы для добавления", "", "Документы (*.docx *.txt *.md)"
        )
        if not paths:
            return
        target_dir = AppConfig.LEGAL_LIBRARY_DIR / self.ui.sec_cb.currentData()
        target_dir.mkdir(parents=True, exist_ok=True)
        for p_str in paths:
            src = Path(p_str)
            shutil.copy2(str(src), str(target_dir / src.name))
        QMessageBox.information(self, "Библиотека обновлена", f"Добавлено файлов: {len(paths)}.")

    def _import_package(self):
        """Импортирует централизованный пакет обновления правовой базы (.armlib / .zip)."""
        pkg, _ = QFileDialog.getOpenFileName(
            self, "Выберите пакет правовой библиотеки", "", "ARM Library (*.armlib *.zip)"
        )
        if not pkg:
            return
        cnt = LegalLibraryService.import_armlib_package(Path(pkg))
        QMessageBox.information(self, "Пакет импортирован", f"Загружено документов в библиотеку: {cnt}.")
