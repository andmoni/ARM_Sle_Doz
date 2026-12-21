#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 14.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

APP_STYLESHEET = """
QWidget {
    font-family: "Segoe UI", "Liberation Sans", "PT Sans", sans-serif;
    font-size: 13px;
    color: #1E293B;
}

QMainWindow, QDialog {
    background-color: #F8FAFC;
}

QGroupBox {
    font-weight: bold;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    margin-top: 12px;
    padding-top: 14px;
    background-color: #FFFFFF;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 8px;
    color: #1E3A8A;
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QDateEdit, QDateTimeEdit, QTimeEdit, QSpinBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 4px;
    padding: 4px 8px;
    min-height: 24px;
}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus, QDateTimeEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1.5px solid #2563EB;
}

QPushButton {
    background-color: #E2E8F0;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 5px 14px;
    font-weight: 600;
    min-height: 26px;
}

QPushButton:hover {
    background-color: #CBD5E1;
}

QPushButton#primaryBtn {
    background-color: #1E3A8A;
    color: #FFFFFF;
    border: 1px solid #1E3A8A;
}

QPushButton#primaryBtn:hover {
    background-color: #1D4ED8;
}

QPushButton#successBtn {
    background-color: #15803D;
    color: #FFFFFF;
    border: 1px solid #15803D;
}

QPushButton#successBtn:hover {
    background-color: #16A34A;
}

QTabWidget::pane {
    border: 1px solid #CBD5E1;
    background-color: #FFFFFF;
    border-radius: 4px;
    top: -1px;
}

QTabBar {
    qproperty-elideMode: ElideNone;
}

/* Невыделенная вкладка: обычная толщина шрифта, боковые отступы 14 px */
QTabBar::tab {
    background-color: #E2E8F0;
    color: #334155;
    font-weight: normal;
    padding: 7px 14px;
    border: 1px solid #CBD5E1;
    border-top-left-radius: 5px;
    border-top-right-radius: 5px;
    margin-right: 3px;
    min-height: 22px;
}

/* Выделенная вкладка: полужирный шрифт, боковые отступы 12 px компенсируют ширину жирного текста */
QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #1E3A8A;
    font-weight: bold;
    padding: 7px 12px;
    border-top: 3px solid #1E3A8A;
    border-bottom: 1px solid #FFFFFF;
}

QTabBar::tab:hover:!selected {
    background-color: #F1F5F9;
    color: #0F172A;
}

QTableWidget, QTreeWidget, QListWidget {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    gridline-color: #E2E8F0;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
}

/* Заголовки таблиц: жирный текст + по 2 px справа и слева */
QHeaderView::section {
    background-color: #F1F5F9;
    color: #0F172A;
    font-weight: bold;
    padding: 6px 2px;
    min-height: 26px;
    border: 1px solid #CBD5E1;
}
"""
