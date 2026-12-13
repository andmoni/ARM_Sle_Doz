#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 14.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import html
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QCheckBox, QLineEdit,
    QPushButton, QFontComboBox, QSpinBox, QColorDialog, QApplication, QMessageBox
)
from PyQt5.QtGui import QFont, QColor
from PyQt5.QtCore import QMimeData

from sours.core.settings_service import SettingsService
from sours.services.testimony_converter import TestimonyConverter
from sours.ui.converter_window_ui import Ui_ConverterWindow

class ConverterWindow(QDialog):
    """Инструмент перевода показаний из 1-го лица в 3-е с настройками типографики, подсветки и шрифта."""

    def __init__(self, parent=None):
        """Инициализирует окно конвертера показаний, загружает сохранённые настройки и привязывает сигналы."""
        super().__init__(parent)
        self.ui = Ui_ConverterWindow()
        self.ui.setupUi(self)
        self._last_plain_text = ""

        # Загружаем сохранённые настройки конвертера из app_settings.json
        self.options = dict(SettingsService.load().get("converter_options", {}))
        self._bind_controls()
        self._apply_editor_font()

    def _bind_controls(self):
        """Настраивает элементы управления окна и привязывает обработчики кнопок."""
        self.ui.gender_cb.addItem("Мужской (он / его / ему)", "M")
        self.ui.gender_cb.addItem("Женский (она / её / ей)", "F")

        # Вставляем в левое окно чистый неформатированный текст при Ctrl+V
        self.ui.in_ed.setAcceptRichText(False)

        self.ui.btn_conv.clicked.connect(self._convert)
        self.ui.btn_copy.clicked.connect(self._copy_result)
        self.ui.btn_settings.clicked.connect(self._open_settings)
        self.ui.gender_cb.currentIndexChanged.connect(self._reconvert_if_not_empty)

    def _apply_editor_font(self):
        """Применяет выбранный пользователем шрифт и размер ко всем полям ввода и вывода конвертера."""
        if self.options.get("normalize_font", True):
            fam = self.options.get("font_family") or "Times New Roman"
            sz = int(self.options.get("font_size_pt") or 13)
        else:
            fam = "Segoe UI"
            sz = 13
        f = QFont(fam, sz)
        self.ui.in_ed.setFont(f)
        self.ui.out_ed.setFont(f)

    def _reconvert_if_not_empty(self):
        """Автоматически обновляет результат при смене пола допрашиваемого или настроек."""
        if self.ui.in_ed.toPlainText().strip():
            self._convert()

    def _convert(self):
        """Выполняет перевод текста из 1-го лица в 3-е с подсветкой преобразованных слов и дат."""
        raw = self.ui.in_ed.toPlainText()
        plain, rich_html = TestimonyConverter.convert_with_rich(
            raw, gender=self.ui.gender_cb.currentData(), options=self.options
        )
        self._last_plain_text = plain
        self.ui.out_ed.setHtml(rich_html)

    def _copy_result(self):
        """Копирует преобразованный текст в буфер обмена (чистый текст + единый шрифт без подсветки)."""
        plain = self._last_plain_text or self.ui.out_ed.toPlainText()
        if not plain.strip():
            return
        mime = QMimeData()
        mime.setText(plain)

        # Формируем чистый HTML с заданным шрифтом и кеглем (без фоновой подсветки редактирования)
        if self.options.get("normalize_font", True):
            fam = html.escape(self.options.get("font_family") or "Times New Roman")
            sz = int(self.options.get("font_size_pt") or 13)
            esc = html.escape(plain).replace("\n", "<br>")
            mime.setHtml(f"<span style=\"font-family: '{fam}', serif; font-size: {sz}pt;\">{esc}</span>")

        QApplication.clipboard().setMimeData(mime)
        QMessageBox.information(self, "Скопировано", "Преобразованный текст скопирован в буфер обмена.")

    def _open_settings(self):
        """Открывает диалог настройки правил очистки, сокращения дат, подсветки, фраз и шрифта."""
        dlg = QDialog(self)
        dlg.setWindowTitle("⚙️ Настройки конвертера показаний")
        dlg.resize(620, 520)
        vl = QVBoxLayout(dlg)

        chk_disamb = QCheckBox("Устранять двусмысленность третьих лиц (он / она / они → тот / та / те)")
        chk_disamb.setChecked(bool(self.options.get("disambiguate_third_person", True)))

        chk_dates = QCheckBox("Преобразование дат в краткий вид (01 января 2026 года → 01.01.2026)")
        chk_dates.setChecked(bool(self.options.get("short_dates", True)))

        chk_nl = QCheckBox("Убирать абзацы, переносы строки и возврат каретки")
        chk_nl.setChecked(bool(self.options.get("remove_newlines", True)))

        chk_tabs = QCheckBox("Убирать табуляцию")
        chk_tabs.setChecked(bool(self.options.get("remove_tabs", True)))

        chk_sp_after = QCheckBox(
            "Добавлять пробел после знаков препинания (с защитой ( \" ' «, сокращений г.р., т.к., т.е., т.п., дат и инициалов)"
        )
        chk_sp_after.setChecked(bool(self.options.get("space_after_punct", True)))

        chk_no_sp_before = QCheckBox("Убирать пробел перед знаками препинания")
        chk_no_sp_before.setChecked(bool(self.options.get("no_space_before_punct", True)))

        chk_collapse = QCheckBox("Убирать лишние пробелы (между словами оставлять строго 1 пробел)")
        chk_collapse.setChecked(bool(self.options.get("collapse_spaces", True)))

        for w in (chk_disamb, chk_dates, chk_nl, chk_tabs, chk_sp_after, chk_no_sp_before, chk_collapse):
            vl.addWidget(w)

        form = QFormLayout()

        # Вводная и заключительная фразы
        chk_pref = QCheckBox("Добавить фразу перед преобразованным текстом:")
        chk_pref.setChecked(bool(self.options.get("use_prefix", True)))
        pref_ed = QLineEdit(self.options.get("prefix_text", "о том, что "))
        form.addRow(chk_pref, pref_ed)

        chk_suff = QCheckBox("Добавить фразу после преобразованного текста:")
        chk_suff.setChecked(bool(self.options.get("use_suffix", False)))
        suff_ed = QLineEdit(self.options.get("suffix_text", ""))
        form.addRow(chk_suff, suff_ed)

        # Подсветка преобразованных слов и выбор цвета
        chk_hl = QCheckBox("Подсвечивать преобразованные слова и даты цветом:")
        chk_hl.setChecked(bool(self.options.get("highlight_changes", True)))
        selected_color = [self.options.get("highlight_color") or "#FEF08A"]
        btn_color = QPushButton(f"🎨 Выбрать цвет ({selected_color[0]})")

        def _refresh_color_btn():
            btn_color.setText(f"🎨 Цвет подсветки ({selected_color[0]})")
            btn_color.setStyleSheet(
                f"background-color: {selected_color[0]}; color: #1E3A8A; font-weight: bold; border: 1px solid #94A3B8;"
            )

        def _pick_color():
            col = QColorDialog.getColor(QColor(selected_color[0]), dlg, "Выберите цвет подсветки изменений")
            if col.isValid():
                selected_color[0] = col.name().upper()
                _refresh_color_btn()

        _refresh_color_btn()
        btn_color.clicked.connect(_pick_color)
        form.addRow(chk_hl, btn_color)

        # Приведение к единому шрифту и кеглю (по умолчанию Times New Roman, 13 пт)
        chk_font = QCheckBox("Приводить текст к единому шрифту и размеру:")
        chk_font.setChecked(bool(self.options.get("normalize_font", True)))
        font_row = QHBoxLayout()
        font_cb = QFontComboBox()
        font_cb.setCurrentFont(QFont(self.options.get("font_family") or "Times New Roman"))
        font_sz = QSpinBox()
        font_sz.setRange(8, 28)
        font_sz.setValue(int(self.options.get("font_size_pt") or 13))
        font_sz.setSuffix(" пт")
        font_row.addWidget(font_cb, stretch=1)
        font_row.addWidget(font_sz)
        form.addRow(chk_font, font_row)

        vl.addLayout(form)

        ok_b = QPushButton("💾 Сохранить настройки конвертера")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)
        vl.addWidget(ok_b)

        if dlg.exec_() == QDialog.Accepted:
            self.options.update({
                "disambiguate_third_person": chk_disamb.isChecked(),
                "short_dates": chk_dates.isChecked(),
                "remove_newlines": chk_nl.isChecked(),
                "remove_tabs": chk_tabs.isChecked(),
                "space_after_punct": chk_sp_after.isChecked(),
                "no_space_before_punct": chk_no_sp_before.isChecked(),
                "collapse_spaces": chk_collapse.isChecked(),
                "use_prefix": chk_pref.isChecked(),
                "prefix_text": pref_ed.text(),
                "use_suffix": chk_suff.isChecked(),
                "suffix_text": suff_ed.text(),
                "highlight_changes": chk_hl.isChecked(),
                "highlight_color": selected_color[0],
                "normalize_font": chk_font.isChecked(),
                "font_family": font_cb.currentFont().family(),
                "font_size_pt": font_sz.value(),
            })
            SettingsService.save({"converter_options": self.options})
            self._apply_editor_font()
            self._reconvert_if_not_empty()
