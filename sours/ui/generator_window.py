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
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QLabel, QMessageBox
)
from PyQt5.QtCore import Qt

from sours.core.app_config import AppConfig
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.services.document_generator import DocumentGenerator

class DocumentGeneratorWindow(QDialog):
    """Окно индивидуальной генерации процессуального документа .docx с контролем несовершеннолетних."""

    def __init__(self, case: CriminalCase, current_user: User, parent=None):
        super().__init__(parent)
        self.case = case
        self.current_user = current_user
        self.setWindowTitle(f"📄 Создание документа по УД № {case.case_number}")
        self.resize(780, 520)
        self._init_ui()
        self._reload_templates()

    def _init_ui(self):
        """Создаёт панель выбора каталога шаблонов, участника процесса и список доступных бланков."""
        layout = QVBoxLayout(self)
        f = QFormLayout()

        self.folder_cb = QComboBox()
        self.folder_cb.addItem("Все каталоги шаблонов", "all")
        if AppConfig.TEMPLATES_DIR.exists():
            for d in sorted(AppConfig.TEMPLATES_DIR.rglob("*")):
                if d.is_dir():
                    rel = d.relative_to(AppConfig.TEMPLATES_DIR).as_posix()
                    self.folder_cb.addItem(rel, rel)
        self.folder_cb.currentIndexChanged.connect(self._reload_templates)

        self.search_ed = QLineEdit()
        self.search_ed.setPlaceholderText("Поиск шаблона по названию (напр. допрос, постановление, обыск)...")
        self.search_ed.textChanged.connect(self._reload_templates)

        self.part_cb = QComboBox()
        self.part_cb.addItem("— Без привязки к конкретному участнику —", None)
        for p in self.case.participants:
            if not p.is_deleted:
                self.part_cb.addItem(f"{p.full_name} ({LabelsRu.participant_role(p.role_type)})", p)

        f.addRow("Каталог шаблонов:", self.folder_cb)
        f.addRow("Фильтр по названию:", self.search_ed)
        f.addRow("Участник процесса:", self.part_cb)
        layout.addLayout(f)

        self.tpl_list = QListWidget()
        self.tpl_list.doubleClicked.connect(self._generate)
        layout.addWidget(self.tpl_list, stretch=1)

        btns = QHBoxLayout()
        btn_gen = QPushButton("📄 Сформировать и открыть документ (.docx)")
        btn_gen.setObjectName("successBtn")
        btn_gen.clicked.connect(self._generate)
        btns.addStretch()
        btns.addWidget(btn_gen)
        layout.addLayout(btns)

    def _reload_templates(self):
        """Загружает перечень шаблонов .docx из выбранного каталога."""
        self.tpl_list.clear()
        folder_rel = self.folder_cb.currentData()
        q_low = self.search_ed.text().strip().lower()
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
            self.tpl_list.addItem(item)

    def _generate(self):
        """Формирует документ .docx с предварительной проверкой гарантий несовершеннолетних (ст. 191, 425 УПК РФ)."""
        curr = self.tpl_list.currentItem()
        if not curr:
            QMessageBox.warning(self, "Выбор шаблона", "Выберите шаблон документа из списка.")
            return

        tpl_path = Path(curr.data(Qt.UserRole))
        part = self.part_cb.currentData()
        warn_msg = DocumentGenerator.check_minor_requirements(part, tpl_path.stem)
        if warn_msg:
            QMessageBox.warning(self, "Гарантии прав несовершеннолетнего (УПК РФ)", warn_msg)

        out_path = DocumentGenerator.render_template_to_case(tpl_path, self.case, self.current_user, participant=part)
        QMessageBox.information(self, "Документ сформирован", f"Файл сохранён:\n{out_path}")
        if platform.system().lower().startswith("win"):
            os.startfile(str(out_path))
        else:
            subprocess.Popen(["xdg-open", str(out_path)])
        self.accept()
