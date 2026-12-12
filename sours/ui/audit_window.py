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
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)

from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.audit_log import AuditLog

class AuditLogWindow(QDialog):
    """Окно просмотра сквозного журнала аудита информационной безопасности."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.session = DatabaseManager.instance().get_session()
        self.setWindowTitle("📜 Журнал аудита информационной безопасности")
        self.resize(1120, 620)
        self._init_ui()
        self._reload_logs()

    def _init_ui(self):
        """Создаёт панель фильтрации и таблицу записей журнала аудита."""
        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        self.search_ed = QLineEdit()
        self.search_ed.setPlaceholderText("Поиск по сотруднику, таблице или деталям изменения...")
        self.search_ed.textChanged.connect(self._reload_logs)
        btn_ref = QPushButton("🔄 Обновить")
        btn_ref.clicked.connect(self._reload_logs)
        top.addWidget(self.search_ed, stretch=1)
        top.addWidget(btn_ref)
        layout.addLayout(top)

        self.tbl = QTableWidget(0, 5)
        self.tbl.setHorizontalHeaderLabels(["Дата и время", "Операция", "Объект БД", "Сотрудник", "Детали изменений"])
        self.tbl.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.tbl)

    def _reload_logs(self):
        """Загружает последние 300 записей журнала аудита с русскими названиями операций."""
        logs = self.session.query(AuditLog).order_by(AuditLog.changed_at.desc()).limit(300).all()
        q = self.search_ed.text().strip().lower()
        if q:
            logs = [
                x for x in logs
                if q in (x.changed_by_snapshot or "").lower()
                or q in (x.entity_name or "").lower()
                or q in (x.changes_diff or "").lower()
            ]
        self.tbl.setRowCount(len(logs))
        for r, item in enumerate(logs):
            self.tbl.setItem(r, 0, QTableWidgetItem(item.changed_at.strftime("%d.%m.%Y %H:%M:%S")))
            self.tbl.setItem(r, 1, QTableWidgetItem(LabelsRu.audit_action(item.action_type)))
            self.tbl.setItem(r, 2, QTableWidgetItem(item.entity_name))
            self.tbl.setItem(r, 3, QTableWidgetItem(item.changed_by_snapshot or "—"))
            self.tbl.setItem(r, 4, QTableWidgetItem(item.changes_diff or ""))
