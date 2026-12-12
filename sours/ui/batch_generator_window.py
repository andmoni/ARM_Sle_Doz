#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from pathlib import Path
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTreeWidget, QTreeWidgetItem,
    QListWidget, QListWidgetItem, QPushButton, QSplitter, QMessageBox
)
from PyQt5.QtCore import Qt

from sours.core.app_config import AppConfig
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.services.document_generator import DocumentGenerator

class BatchDocumentGeneratorWindow(QDialog):
    """Окно пакетной генерации процессуальных документов .docx по всем отмеченным шаблонам и участникам."""

    def __init__(self, case: CriminalCase, current_user: User, parent=None):
        super().__init__(parent)
        self.case = case
        self.current_user = current_user
        self.setWindowTitle(f"📑 Пакетная генерация документов по УД № {case.case_number}")
        self.resize(980, 620)
        self._init_ui()
        self._load_trees()

    def _init_ui(self):
        """Создаёт дерево шаблонов (слева) и список участников дела с чекбоксами (справа)."""
        layout = QVBoxLayout(self)
        split = QSplitter(Qt.Horizontal)

        left_w = QDialog()
        lv = QVBoxLayout(left_w)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(QLabel("<b>1. Отметьте необходимые шаблоны документов:</b>"))
        self.tpl_tree = QTreeWidget()
        self.tpl_tree.setHeaderHidden(True)
        lv.addWidget(self.tpl_tree)

        right_w = QDialog()
        rv = QVBoxLayout(right_w)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.addWidget(QLabel("<b>2. Отметьте участников дела (если документы персональные):</b>"))
        self.part_list = QListWidget()
        rv.addWidget(self.part_list)

        split.addWidget(left_w)
        split.addWidget(right_w)
        split.setSizes([600, 360])
        layout.addWidget(split, stretch=1)

        btns = QHBoxLayout()
        btn_run = QPushButton("🚀 Сформировать весь пакет документов")
        btn_run.setObjectName("successBtn")
        btn_run.clicked.connect(self._run_batch)
        btns.addStretch()
        btns.addWidget(btn_run)
        layout.addLayout(btns)

    def _load_trees(self):
        """Заполняет дерево шаблонов .docx и список участников дела с флагами выбора."""
        self.tpl_tree.clear()
        if AppConfig.TEMPLATES_DIR.exists():
            by_dir = {}
            for f in sorted(AppConfig.TEMPLATES_DIR.rglob("*.docx")):
                if not f.is_file() or f.name.startswith("~$"):
                    continue
                rel_dir = f.parent.relative_to(AppConfig.TEMPLATES_DIR).as_posix()
                if rel_dir not in by_dir:
                    d_node = QTreeWidgetItem([rel_dir])
                    self.tpl_tree.addTopLevelItem(d_node)
                    d_node.setExpanded(True)
                    by_dir[rel_dir] = d_node
                f_node = QTreeWidgetItem([f.stem])
                f_node.setFlags(f_node.flags() | Qt.ItemIsUserCheckable)
                f_node.setCheckState(0, Qt.Unchecked)
                f_node.setData(0, Qt.UserRole, str(f))
                by_dir[rel_dir].addChild(f_node)

        self.part_list.clear()
        for p in self.case.participants:
            if p.is_deleted:
                continue
            li = QListWidgetItem(f"{p.full_name} ({LabelsRu.participant_role(p.role_type)})")
            li.setFlags(li.flags() | Qt.ItemIsUserCheckable)
            li.setCheckState(Qt.Unchecked)
            li.setData(Qt.UserRole, p)
            self.part_list.addItem(li)

    def _run_batch(self):
        """Формирует пакет документов для всех выбранных шаблонов и отмеченных участников."""
        selected_tpls: list[Path] = []
        for i in range(self.tpl_tree.topLevelItemCount()):
            top = self.tpl_tree.topLevelItem(i)
            for j in range(top.childCount()):
                ch = top.child(j)
                if ch.checkState(0) == Qt.Checked:
                    selected_tpls.append(Path(ch.data(0, Qt.UserRole)))

        if not selected_tpls:
            QMessageBox.warning(self, "Проверка", "Отметьте хотя бы один шаблон документа.")
            return

        selected_parts = [
            self.part_list.item(i).data(Qt.UserRole)
            for i in range(self.part_list.count())
            if self.part_list.item(i).checkState(Qt.Checked)
        ]

        created = 0
        for tpl in selected_tpls:
            if selected_parts:
                for p in selected_parts:
                    DocumentGenerator.render_template_to_case(tpl, self.case, self.current_user, participant=p)
                    created += 1
            else:
                DocumentGenerator.render_template_to_case(tpl, self.case, self.current_user, participant=None)
                created += 1

        QMessageBox.information(self, "Пакет сформирован", f"Успешно сформировано документов: {created} шт.")
        self.accept()
