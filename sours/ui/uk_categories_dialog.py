#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QTableWidgetItem, QPushButton,
    QLineEdit, QComboBox, QMessageBox
)

from sours.core.labels_ru import LabelsRu
from sours.services.uk_jurisdiction_service import UkJurisdictionService, SEVERITY_LABELS
from sours.ui.uk_categories_dialog_ui import Ui_UkCategoriesDialog
from sours.ui.ui_helpers import configure_table

class UkCategoriesDialog(QDialog):
    """Редактор справочника статей Особенной части УК РФ (тяжесть преступления и подследственность)."""

    def __init__(self, parent=None):
        """Инициализирует таблицу классификатора статей УК РФ и загружает правила из JSON."""
        super().__init__(parent)
        self.ui = Ui_UkCategoriesDialog()
        self.ui.setupUi(self)
        self.rules = UkJurisdictionService.load_rules()

        # Настраиваем таблицу с автоматической подгонкой ширины заголовков
        configure_table(
            self.ui.tbl,
            ["Статья", "Часть", "Код (СССССЧЧ)", "Категория тяжести", "Подследственность / Наименование"],
            stretch_col=4,
        )

        self.ui.btn_add.clicked.connect(self._add_or_edit_rule)
        self.ui.btn_del.clicked.connect(self._delete_selected)
        self.ui.btn_save.clicked.connect(self._save_all)
        self._reload_table()

    def _reload_table(self):
        """Отображает актуальный список статей и частей УК РФ с 7-значным шифром."""
        keys = sorted(
            self.rules.keys(),
            key=lambda k: UkJurisdictionService.encode_uk_code(*(k.split(":") + ["0"])[:2]),
        )
        self.ui.tbl.setRowCount(len(keys))
        for r, key in enumerate(keys):
            art, part = (key.split(":") + ["0"])[:2]
            info = self.rules[key]
            code = UkJurisdictionService.encode_uk_code(art, part)
            sev_ru = SEVERITY_LABELS.get(info.get("severity", "medium"), info.get("severity", ""))
            ag_ru = LabelsRu.agency_type(info.get("agency", "ovd_investigation"))

            self.ui.tbl.setItem(r, 0, QTableWidgetItem(art))
            self.ui.tbl.setItem(r, 1, QTableWidgetItem("без части" if part == "0" else part))
            self.ui.tbl.setItem(r, 2, QTableWidgetItem(str(code)))
            self.ui.tbl.setItem(r, 3, QTableWidgetItem(sev_ru))
            self.ui.tbl.setItem(r, 4, QTableWidgetItem(f"[{ag_ru}] {info.get('title', '')}"))

    def _add_or_edit_rule(self):
        """Открывает диалог добавления или обновления статьи и части УК РФ."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Добавление статьи / части УК РФ")
        dlg.resize(520, 260)
        f = QFormLayout(dlg)

        art_ed = QLineEdit()
        art_ed.setPlaceholderText("напр. 158 или 228.1")
        part_ed = QLineEdit("1")
        part_ed.setPlaceholderText("0 — без части, 1, 2, 3...")

        sev_cb = QComboBox()
        for sc, sl in SEVERITY_LABELS.items():
            sev_cb.addItem(sl, sc)

        ag_cb = QComboBox()
        for ac in ("ovd_investigation", "ovd_inquiry", "sk_rf", "fsb", "fssp", "mchs"):
            ag_cb.addItem(LabelsRu.agency_type(ac), ac)

        title_ed = QLineEdit()
        ok_b = QPushButton("Добавить в список")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Статья УК РФ *:", art_ed)
        f.addRow("Часть статьи *:", part_ed)
        f.addRow("Категория тяжести:", sev_cb)
        f.addRow("Подследственность:", ag_cb)
        f.addRow("Наименование состава *:", title_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and art_ed.text().strip():
            a = art_ed.text().strip()
            p = part_ed.text().strip() or "0"
            self.rules[f"{a}:{p}"] = {
                "severity": sev_cb.currentData(),
                "agency": ag_cb.currentData(),
                "title": title_ed.text().strip() or f"Статья {a} УК РФ",
            }
            self._reload_table()

    def _delete_selected(self):
        """Удаляет выбранную статью УК РФ из списка."""
        row = self.ui.tbl.currentRow()
        if row >= 0:
            art = self.ui.tbl.item(row, 0).text()
            p_raw = self.ui.tbl.item(row, 1).text()
            part = "0" if p_raw == "без части" else p_raw
            self.rules.pop(f"{art}:{part}", None)
            self._reload_table()

    def _save_all(self):
        """Сохраняет справочник статей УК РФ в файл data/uk_categories.json."""
        UkJurisdictionService.save_rules(self.rules)
        QMessageBox.information(self, "Сохранено", "Справочник статей УК РФ сохранён.")
        self.accept()
