#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import QTableWidget, QAbstractItemView
from PyQt5.QtCore import Qt, pyqtSignal

class InventoryTableWidget(QTableWidget):
    """Таблица внутренней описи дела с поддержкой перестановки строк перетаскиванием (Drag & Drop)."""

    rows_reordered = pyqtSignal(list)

    def __init__(self, *args, **kwargs):
        """Инициализирует таблицу описи с поддержкой вызовов QTableWidget(parent) и QTableWidget(rows, cols, parent)."""
        if len(args) == 1 and not isinstance(args[0], int):
            super().__init__(args[0], **kwargs)
        else:
            super().__init__(*args, **kwargs)

        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropOverwriteMode(False)
        self.setDropIndicatorShown(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setDragDropMode(QAbstractItemView.InternalMove)

    def dropEvent(self, event):
        """Обрабатывает перетаскивание строки описи на новую позицию и запускает пересчёт листов."""
        if event.source() != self:
            super().dropEvent(event)
            return

        src_row = self.currentRow()
        dst_row = self.indexAt(event.pos()).row()
        if dst_row < 0:
            dst_row = self.rowCount() - 1
        if src_row < 0 or src_row == dst_row:
            event.ignore()
            return

        ids = [self.item(r, 0).data(Qt.UserRole) for r in range(self.rowCount())]
        moved_id = ids.pop(src_row)
        ids.insert(dst_row, moved_id)
        event.accept()
        self.rows_reordered.emit(ids)
