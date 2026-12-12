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
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QTextEdit,
    QPushButton, QApplication
)

from sours.services.testimony_converter import TestimonyConverter

class ConverterWindow(QDialog):
    """Инструмент морфологического перевода показаний допрашиваемого из 1-го лица в 3-е лицо."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🗣️ Конвертер показаний (1-е лицо → 3-е лицо)")
        self.resize(840, 520)
        self._init_ui()

    def _init_ui(self):
        """Создаёт поля ввода исходной речи, выбора рода и вывода обработанного протокольного текста."""
        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        top.addWidget(QLabel("Пол допрашиваемого лица:"))
        self.gender_cb = QComboBox()
        self.gender_cb.addItem("Мужской (он / его / ему)", "M")
        self.gender_cb.addItem("Женский (она / её / ей)", "F")
        btn_conv = QPushButton("🪄 Преобразовать в 3-е лицо")
        btn_conv.setObjectName("primaryBtn")
        btn_conv.clicked.connect(self._convert)
        btn_copy = QPushButton("📋 Копировать результат")
        btn_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.out_ed.toPlainText()))

        top.addWidget(self.gender_cb)
        top.addWidget(btn_conv)
        top.addWidget(btn_copy)
        top.addStretch()
        layout.addLayout(top)

        panes = QHBoxLayout()
        self.in_ed = QTextEdit()
        self.in_ed.setPlaceholderText("Вставьте прямую речь от 1-го лица (например: «Я пришёл домой и увидел...»)...")
        self.out_ed = QTextEdit()
        self.out_ed.setPlaceholderText("Результат для протокола допроса («Он пришёл домой и увидел...»)...")
        panes.addWidget(self.in_ed)
        panes.addWidget(self.out_ed)
        layout.addLayout(panes, stretch=1)

    def _convert(self):
        """Выполняет преобразование текста в 3-е лицо с учётом выбранного рода."""
        res = TestimonyConverter.convert_to_third_person(self.in_ed.toPlainText(), self.gender_cb.currentData())
        self.out_ed.setPlainText(res)
