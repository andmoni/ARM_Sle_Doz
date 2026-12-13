#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from pathlib import Path
from PyQt5.QtWidgets import QDialog, QListWidgetItem, QMessageBox
from PyQt5.QtCore import Qt

from sours.core.app_config import AppConfig
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.services.document_generator import DocumentGenerator
from sours.ui.generator_window_ui import Ui_DocumentGeneratorWindow
from sours.ui.ui_helpers import open_file_in_os

class DocumentGeneratorWindow(QDialog):
    """Окно индивидуальной генерации процессуального документа .docx с контролем несовершеннолетних."""

    def __init__(self, case: CriminalCase, current_user: User, parent=None):
        """Инициализирует окно генерации документа по уголовному делу и загружает дерево каталогов шаблонов."""
        super().__init__(parent)
        self.ui = Ui_DocumentGeneratorWindow()
        self.ui.setupUi(self)
        self.case = case
        self.current_user = current_user
        self.setWindowTitle(f"📄 Создание документа по УД № {case.case_number}")

        # Заполняем список подкаталогов шаблонов из папки templates/
        self.ui.folder_cb.addItem("Все каталоги шаблонов", "all")
        if AppConfig.TEMPLATES_DIR.exists():
            for d in sorted(AppConfig.TEMPLATES_DIR.rglob("*")):
                if d.is_dir():
                    rel = d.relative_to(AppConfig.TEMPLATES_DIR).as_posix()
                    self.ui.folder_cb.addItem(rel, rel)

        # Заполняем список участников уголовного дела для подстановки и склонения ФИО
        self.ui.part_cb.addItem("— Без привязки к конкретному участнику —", None)
        for p in self.case.participants:
            if not p.is_deleted:
                self.ui.part_cb.addItem(f"{p.full_name} ({LabelsRu.participant_role(p.role_type)})", p)

        self.ui.folder_cb.currentIndexChanged.connect(self._reload_templates)
        self.ui.search_ed.textChanged.connect(self._reload_templates)
        self.ui.tpl_list.doubleClicked.connect(self._generate)
        self.ui.btn_gen.clicked.connect(self._generate)

        self._reload_templates()

    def _reload_templates(self):
        """Обновляет список доступных шаблонов .docx по выбранному разделу и поисковой строке."""
        self.ui.tpl_list.clear()
        folder_rel = self.ui.folder_cb.currentData()
        q_low = self.ui.search_ed.text().strip().lower()
        base = AppConfig.TEMPLATES_DIR if folder_rel == "all" else (AppConfig.TEMPLATES_DIR / folder_rel)
        if not base.exists():
            return

        for f in sorted(base.rglob("*.docx")):
            if not f.is_file() or f.name.startswith("~$"):
                continue
            if q_low and q_low not in f.stem.lower():
                continue
            rel = f.relative_to(AppConfig.TEMPLATES_DIR).as_posix()
            item = QListWidgetItem(f"{f.stem}   [{rel}]")
            item.setData(Qt.UserRole, str(f))
            self.ui.tpl_list.addItem(item)

    def _generate(self):
        """Проверяет процессуальные гарантии несовершеннолетних, генерирует и открывает документ .docx."""
        curr = self.ui.tpl_list.currentItem()
        if not curr:
            QMessageBox.warning(self, "Выбор шаблона", "Выберите шаблон документа из списка.")
            return

        tpl_path = Path(curr.data(Qt.UserRole))
        part = self.ui.part_cb.currentData()

        # Проверка обязательного участия законного представителя, педагога и защитника (ст. 191, 425 УПК РФ)
        warn_msg = DocumentGenerator.check_minor_requirements(part, tpl_path.stem)
        if warn_msg:
            QMessageBox.warning(self, "Гарантии прав несовершеннолетнего (УПК РФ)", warn_msg)

        out_path = DocumentGenerator.render_template_to_case(tpl_path, self.case, self.current_user, participant=part)
        QMessageBox.information(self, "Документ сформирован", f"Файл сохранён:\n{out_path}")
        open_file_in_os(out_path)
        self.accept()
