#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 20.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont

class ThemeManager:
    """Менеджер оформления и глобальной таблицы стилей QSS приложения."""

    @staticmethod
    def apply_theme(app: QApplication) -> None:
        """Применяет современную светлую тему оформления и шрифт Segoe UI ко всему приложению."""
        app.setFont(QFont("Segoe UI", 10))
        app.setStyleSheet(
            """
            QWidget {
                background-color: #F8FAFC;
                color: #0F172A;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 10pt;
            }
            QMainWindow, QDialog {
                background-color: #F8FAFC;
            }
            QGroupBox {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                margin-top: 12px;
                padding-top: 10px;
                font-weight: bold;
                color: #1E3A8A;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 6px;
            }
            QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QDateEdit, QDateTimeEdit, QSpinBox, QDoubleSpinBox {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 5px;
                padding: 5px 8px;
                selection-background-color: #2563EB;
                selection-color: #FFFFFF;
            }
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus, QDateTimeEdit:focus {
                border: 1px solid #2563EB;
            }
            QPushButton {
                background-color: #FFFFFF;
                color: #1E293B;
                border: 1px solid #CBD5E1;
                border-radius: 5px;
                padding: 6px 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #EFF6FF;
                border-color: #93C5FD;
            }
            QPushButton#primaryBtn {
                background-color: #2563EB;
                color: #FFFFFF;
                border: 1px solid #1D4ED8;
            }
            QPushButton#primaryBtn:hover {
                background-color: #1D4ED8;
            }
            QPushButton#successBtn {
                background-color: #16A34A;
                color: #FFFFFF;
                border: 1px solid #15803D;
            }
            QPushButton#successBtn:hover {
                background-color: #15803D;
            }
            QPushButton#dangerBtn {
                background-color: #DC2626;
                color: #FFFFFF;
                border: 1px solid #B91C1C;
            }
            QTabWidget::pane {
                border: 1px solid #CBD5E1;
                background-color: #FFFFFF;
                border-radius: 5px;
            }
            QTabBar::tab {
                background: #E2E8F0;
                color: #1E293B;
                border: 1px solid #CBD5E1;
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                padding: 8px 26px;
                margin-right: 4px;
                font-weight: 600;
            }
            QTabBar::tab:selected {
                background: #FFFFFF;
                color: #1E3A8A;
                font-weight: bold;
                border-bottom: 2px solid #2563EB;
            }
            QTableWidget, QTreeWidget, QListWidget {
                background-color: #FFFFFF;
                alternate-background-color: #F8FAFC;
                border: 1px solid #CBD5E1;
                border-radius: 5px;
                gridline-color: #E2E8F0;
                selection-background-color: #DBEAFE;
                selection-color: #1E3A8A;
            }
            QHeaderView::section {
                background-color: #F1F5F9;
                color: #0F172A;
                font-weight: bold;
                padding: 7px 22px;
                border: none;
                border-right: 1px solid #CBD5E1;
                border-bottom: 1px solid #CBD5E1;
            }
            """
        )
