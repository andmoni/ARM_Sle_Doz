#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 12.12.2026
Last_edit: 14.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import os
import platform
import subprocess
from pathlib import Path
from typing import List, Optional, Callable
from PyQt5.QtWidgets import (
    QTableWidget, QHeaderView, QAbstractItemView, QComboBox, QCheckBox,
    QLineEdit, QCompleter, QTabBar
)
from PyQt5.QtGui import QFont, QFontMetrics
from PyQt5.QtCore import Qt, QSize

from sours.services.uk_jurisdiction_service import UkJurisdictionService

class BoldSafeTabBar(QTabBar):
    """Панель вкладок с фиксированной шириной каждого заголовка по жирному шрифту + 2 px слева и справа."""

    def __init__(self, parent=None):
        """Инициализирует панель вкладок без усечения текста заголовков."""
        super().__init__(parent)
        self.setElideMode(Qt.ElideNone)
        self.setExpanding(False)
        self.setUsesScrollButtons(True)

    def _calc_tab_size(self, index: int, base_size: QSize) -> QSize:
        """Вычисляет точную ширину вкладки по жирному начертанию текста + по 2 px слева и справа."""
        bold_font = QFont(self.font())
        bold_font.setPixelSize(13)
        bold_font.setBold(True)
        fm = QFontMetrics(bold_font)

        text_w = fm.horizontalAdvance(self.tabText(index))
        icon_w = (self.iconSize().width() + 8) if not self.tabIcon(index).isNull() else 0
        # 2 px слева + 2 px справа + 10 px на внутреннюю рамку QStyleSheetStyle
        target_w = text_w + icon_w + 14
        return QSize(max(base_size.width(), target_w), max(base_size.height(), 34))

    def tabSizeHint(self, index: int) -> QSize:
        """Возвращает рекомендуемый размер вкладки по ширине жирного текста."""
        return self._calc_tab_size(index, super().tabSizeHint(index))

    def minimumTabSizeHint(self, index: int) -> QSize:
        """Запрещает Qt сжимать вкладку меньше ширины её жирного заголовка."""
        return self._calc_tab_size(index, super().minimumTabSizeHint(index))

def configure_table(
    table: QTableWidget,
    headers: List[str],
    stretch_col: int = -1,
    selectable_rows: bool = True,
) -> None:
    """Настраивает шапку таблицы, рассчитывая ширину столбцов заранее по жирному заголовку + 2 px."""
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    if selectable_rows:
        table.setSelectionBehavior(QAbstractItemView.SelectRows)

    hdr = table.horizontalHeader()
    bold_font = QFont(hdr.font())
    bold_font.setBold(True)
    fm = QFontMetrics(bold_font)

    # Вычисляем минимально необходимую ширину по самому длинному заголовку (+ 2 px слева/справа + рамка)
    col_widths = [fm.horizontalAdvance(h) + 10 for h in headers]
    hdr.setMinimumSectionSize(min(col_widths) if col_widths else 40)
    hdr.setSectionResizeMode(QHeaderView.ResizeToContents)

    for idx, w in enumerate(col_widths):
        hdr.resizeSection(idx, w)

    if 0 <= stretch_col < len(headers):
        hdr.setSectionResizeMode(stretch_col, QHeaderView.Stretch)

def open_file_in_os(file_path: str | Path) -> None:
    """Открывает файл в программе по умолчанию операционной системы (Windows / Linux)."""
    path_str = str(file_path)
    if not path_str or not os.path.exists(path_str):
        return
    if platform.system().lower().startswith("win"):
        os.startfile(path_str)
    else:
        subprocess.Popen(["xdg-open", path_str])

def attach_completer(line_edit: QLineEdit, items: List[str]) -> None:
    """Подключает к полю ввода нечувствительный к регистру комплитер с поиском по подстроке."""
    comp = QCompleter(items, line_edit)
    comp.setCaseSensitivity(Qt.CaseInsensitive)
    comp.setFilterMode(Qt.MatchContains)
    line_edit.setCompleter(comp)

def bind_uk_selectors(
    art_cb: QComboBox,
    part_cb: QComboBox,
    all_chk: QCheckBox,
    agency_type: str,
    on_changed: Optional[Callable[[], None]] = None,
) -> Callable[[], None]:
    """Связывает каскадные списки статей и частей УК РФ с фильтром подследственности."""

    def reload_parts() -> None:
        """Обновляет список частей выбранной статьи УК РФ."""
        art = art_cb.currentData()
        rules = UkJurisdictionService.load_rules()
        parts = sorted({k.split(":")[1] for k in rules if k.startswith(f"{art}:")}) or ["1"]
        part_cb.blockSignals(True)
        part_cb.clear()
        for p in parts:
            part_cb.addItem("без части" if p == "0" else f"ч. {p}", p)
        part_cb.blockSignals(False)
        if callable(on_changed):
            on_changed()

    def reload_articles() -> None:
        """Загружает статьи УК РФ в соответствии с подследственностью или полным перечнем."""
        items = UkJurisdictionService.get_articles_for_agency(agency_type, show_all=all_chk.isChecked())
        seen = {}
        for it in items:
            seen.setdefault(it["article"], it["title"])
        art_cb.blockSignals(True)
        art_cb.clear()
        for art, title in seen.items():
            art_cb.addItem(f"{art} — {title[:48]}", art)
        art_cb.blockSignals(False)
        reload_parts()

    all_chk.stateChanged.connect(reload_articles)
    art_cb.currentIndexChanged.connect(reload_parts)
    if callable(on_changed):
        part_cb.currentIndexChanged.connect(on_changed)

    reload_articles()
    return reload_articles
