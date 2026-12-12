#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from PyQt5.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QBrush
from PyQt5.QtCore import Qt

from sours.core.app_config import AppConfig

class AppIconBuilder:
    """Векторный генератор фирменной иконки комплекса (весы правосудия и лупа) в PNG/ICO."""

    @classmethod
    def get_app_icon(cls) -> QIcon:
        """Создаёт и кэширует эмблему приложения в assets/app_icon.png и возвращает QIcon."""
        AppConfig.ASSETS_DIR.mkdir(parents=True, exist_ok=True)
        png_path = AppConfig.ASSETS_DIR / "app_icon.png"

        pm = QPixmap(256, 256)
        pm.fill(Qt.transparent)

        painter = QPainter(pm)
        painter.setRenderHint(QPainter.Antialiasing)

        # Тёмно-синий геральдический фон со скруглением
        painter.setBrush(QBrush(QColor("#1E3A8A")))
        painter.setPen(QPen(QColor("#D97706"), 6))
        painter.drawRoundedRect(12, 12, 232, 232, 36, 36)

        # Золотые весы правосудия
        gold_pen = QPen(QColor("#FBBF24"), 7, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(gold_pen)
        painter.drawLine(128, 52, 128, 178)
        painter.drawLine(86, 178, 170, 178)
        painter.drawLine(64, 84, 192, 84)

        # Чаши весов
        thin_gold = QPen(QColor("#FDE68A"), 4)
        painter.setPen(thin_gold)
        painter.drawLine(64, 84, 46, 126)
        painter.drawLine(64, 84, 82, 126)
        painter.drawArc(42, 114, 44, 24, 180 * 16, 180 * 16)

        painter.drawLine(192, 84, 174, 126)
        painter.drawLine(192, 84, 210, 126)
        painter.drawArc(170, 114, 44, 24, 180 * 16, 180 * 16)

        # Лупа следователя в правом нижнем углу
        painter.setBrush(QBrush(QColor("#EFF6FF")))
        painter.setPen(QPen(QColor("#38BDF8"), 7))
        painter.drawEllipse(142, 138, 56, 56)
        painter.drawLine(190, 186, 222, 218)

        painter.end()
        pm.save(str(png_path), "PNG")
        return QIcon(pm)
