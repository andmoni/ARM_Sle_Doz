#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 08.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import json
import os
import platform
import subprocess
from datetime import datetime, date, time, timedelta
from typing import List, Optional
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QDateEdit, QScrollArea, QFrame, QCheckBox, QDialog, QFormLayout,
    QComboBox, QLineEdit, QTimeEdit, QSpinBox, QMessageBox
)
from PyQt5.QtGui import QDrag, QFont
from PyQt5.QtCore import Qt, QDate, QTime, QMimeData, pyqtSignal
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.inspection_material import InspectionMaterial
from sours.models.participant import Participant
from sours.models.work_plan import WorkPlan
from sours.services.document_generator import DocumentGenerator

START_HOUR = 6
END_HOUR = 22
ROW_HEIGHT = 50

class EventCardWidget(QFrame):
    """Интерактивная карточка мероприятия со скруглёнными краями для почасовой сетки (06:00–22:00)."""

    toggled = pyqtSignal(str, bool)
    double_clicked = pyqtSignal(str, str)
    summons_requested = pyqtSignal(str)

    def __init__(self, wp: WorkPlan, is_overdue: bool = False, parent=None):
        super().__init__(parent)
        self.wp = wp
        self.is_overdue = is_overdue
        self._drag_start_pos = None

        self.setFrameShape(QFrame.StyledPanel)
        self.setCursor(Qt.OpenHandCursor)

        if wp.is_completed:
            bg, border, text_col = "#DCFCE7", "#16A34A", "#14532D"
        elif is_overdue:
            bg, border, text_col = "#FEE2E2", "#DC2626", "#7F1D1D"
        else:
            bg, border, text_col = "#DBEAFE", "#2563EB", "#1E3A8A"

        self.setStyleSheet(
            f"EventCardWidget {{"
            f"  background-color: {bg};"
            f"  border: 1.5px solid {border};"
            f"  border-radius: 8px;"
            f"}}"
            f"QLabel {{ color: {text_col}; background: transparent; border: none; }}"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)

        self.chk = QCheckBox()
        self.chk.setChecked(bool(wp.is_completed))
        self.chk.toggled.connect(lambda checked: self.toggled.emit(self.wp.id, checked))
        layout.addWidget(self.chk, alignment=Qt.AlignTop)

        dur_min = max(60, int(getattr(wp, "duration_minutes", None) or 60))
        start_str = wp.scheduled_datetime.strftime("%H:%M")
        end_str = (wp.scheduled_datetime + timedelta(minutes=dur_min)).strftime("%H:%M")
        case_num = wp.case.case_number if wp.case else "—"
        cab_str = f" • каб. {wp.room_number}" if getattr(wp, "room_number", None) else ""

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(1)

        top_lbl = QLabel(f"<b>{start_str}–{end_str}</b> • УД № {case_num}{cab_str}")
        top_lbl.setStyleSheet(f"font-size: 11px; color: {text_col};")

        title_lbl = QLabel(wp.action_title)
        title_lbl.setWordWrap(True)
        f = QFont()
        f.setPointSize(9)
        if wp.is_completed:
            f.setStrikeOut(True)
        title_lbl.setFont(f)

        text_box.addWidget(top_lbl)
        text_box.addWidget(title_lbl)
        text_box.addStretch()
        layout.addLayout(text_box, stretch=1)

        if getattr(wp, "participant_id", None):
            btn_sum = QPushButton("📨 Повестка")
            btn_sum.setToolTip("Сформировать повестку о вызове на допрос (.docx)")
            btn_sum.setStyleSheet("padding: 2px 6px; font-size: 11px; min-height: 20px;")
            btn_sum.clicked.connect(lambda: self.summons_requested.emit(self.wp.id))
            layout.addWidget(btn_sum, alignment=Qt.AlignTop)

    def mousePressEvent(self, event):
        """Запоминает начальную точку нажатия мыши для запуска Drag & Drop."""
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        """Восстанавливает курсор после отпускания кнопки мыши."""
        self.setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        """Запускает перетаскивание карточки мероприятия при сдвиге мыши."""
        if not (event.buttons() & Qt.LeftButton) or self._drag_start_pos is None:
            return
        if (event.pos() - self._drag_start_pos).manhattanLength() < 8:
            return

        drag = QDrag(self)
        mime = QMimeData()
        mime.setText(json.dumps({"wp_id": self.wp.id}))
        drag.setMimeData(mime)
        drag.setPixmap(self.grab())
        drag.setHotSpot(event.pos())
        self.setCursor(Qt.OpenHandCursor)
        drag.exec_(Qt.MoveAction)

    def mouseDoubleClickEvent(self, event):
        """Открывает карточку связанного уголовного дела по двойному клику."""
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit("case", self.wp.case_id or "")
        super().mouseDoubleClickEvent(event)

class HourSlotDropZone(QFrame):
    """Часовая ячейка-приёмник для перетаскивания карточки мероприятия в сетке 06:00–22:00."""

    card_dropped = pyqtSignal(str, int)

    def __init__(self, hour: int, parent=None):
        super().__init__(parent)
        self.hour = hour
        self.setAcceptDrops(True)
        self.setMinimumHeight(ROW_HEIGHT)
        self._default_style = (
            "HourSlotDropZone { background-color: #FFFFFF; border-bottom: 1px solid #E2E8F0; }"
        )
        self._hover_style = (
            "HourSlotDropZone { background-color: #EFF6FF; border: 1.5px dashed #2563EB; border-radius: 6px; }"
        )
        self.setStyleSheet(self._default_style)

    def dragEnterEvent(self, event):
        """Разрешает вход перетаскиваемой карточки мероприятия в часовой слот."""
        if event.mimeData().hasText():
            self.setStyleSheet(self._hover_style)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        """Возвращает стандартную подсветку при выходе курсора из слота."""
        self.setStyleSheet(self._default_style)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        """Обрабатывает сброс карточки мероприятия в новый час и генерирует сигнал смещения времени."""
        self.setStyleSheet(self._default_style)
        try:
            payload = json.loads(event.mimeData().text())
            wp_id = payload.get("wp_id")
            if wp_id:
                self.card_dropped.emit(wp_id, self.hour)
                event.acceptProposedAction()
        except Exception:
            pass

class DailyPlannerWidget(QWidget):
    """Правая выдвижная панель ежедневного планирования с почасовой сеткой 06:00–22:00 и Drag & Drop."""

    plan_changed = pyqtSignal()

    def __init__(self, session: Session, current_user: User, parent=None):
        super().__init__(parent)
        self.session = session
        self.current_user = current_user
        self._init_ui()
        self.refresh_plan()

    def _init_ui(self):
        """Инициализирует навигацию по датам, панель уведомлений дня и почасовую прокручиваемую сетку."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)

        hdr = QLabel("📅 ЕЖЕДНЕВНЫЙ ПЛАН РАБОТЫ (06:00–22:00)")
        hdr.setStyleSheet(
            "background-color: #1E3A8A; color: #FFFFFF; padding: 8px 10px; "
            "border-radius: 5px; font-weight: bold;"
        )
        layout.addWidget(hdr)

        nav = QHBoxLayout()
        btn_prev = QPushButton("◀")
        btn_prev.setFixedWidth(34)
        btn_prev.setToolTip("Предыдущий день")
        btn_prev.clicked.connect(lambda: self.date_ed.setDate(self.date_ed.date().addDays(-1)))

        self.date_ed = QDateEdit(QDate.currentDate())
        self.date_ed.setCalendarPopup(True)
        self.date_ed.setDisplayFormat("dd.MM.yyyy (ddd)")
        self.date_ed.dateChanged.connect(self.refresh_plan)

        btn_next = QPushButton("▶")
        btn_next.setFixedWidth(34)
        btn_next.setToolTip("Следующий день")
        btn_next.clicked.connect(lambda: self.date_ed.setDate(self.date_ed.date().addDays(1)))

        btn_today = QPushButton("Сегодня")
        btn_today.clicked.connect(lambda: self.date_ed.setDate(QDate.currentDate()))

        btn_add = QPushButton("➕ Запланировать")
        btn_add.setObjectName("primaryBtn")
        btn_add.clicked.connect(self._add_task)

        nav.addWidget(btn_prev)
        nav.addWidget(self.date_ed, stretch=1)
        nav.addWidget(btn_next)
        nav.addWidget(btn_today)
        nav.addWidget(btn_add)
        layout.addLayout(nav)

        self.alerts_box = QLabel()
        self.alerts_box.setWordWrap(True)
        self.alerts_box.setStyleSheet(
            "background-color: #FEF3C7; color: #92400E; padding: 6px 8px; "
            "border: 1px solid #F59E0B; border-radius: 5px; font-size: 12px;"
        )
        self.alerts_box.hide()
        layout.addWidget(self.alerts_box)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(2, 2, 2, 2)
        self.grid_layout.setSpacing(2)
        self.scroll.setWidget(self.grid_container)
        layout.addWidget(self.scroll, stretch=1)

        self.summary_lbl = QLabel("Мероприятий на день: 0")
        self.summary_lbl.setStyleSheet("color: #475569; font-weight: 600;")
        layout.addWidget(self.summary_lbl)

    def refresh_plan(self):
        """Перестраивает почасовую сетку 06:00–22:00 и верхнюю панель сроков на выбранную дату."""
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        qd = self.date_ed.date()
        target_day = date(qd.year(), qd.month(), qd.day())
        today_d = date.today()
        day_start = datetime.combine(target_day, time.min)
        day_end = datetime.combine(target_day, time.max)

        emp_id = self.current_user.employee_id
        is_chief = self.current_user.role in ("chief", "admin")

        q_plan = self.session.query(WorkPlan).filter(
            WorkPlan.is_deleted.is_(False),
            WorkPlan.scheduled_datetime >= day_start,
            WorkPlan.scheduled_datetime <= day_end,
        )
        if not is_chief:
            q_plan = q_plan.filter(WorkPlan.assignee_id == emp_id)
        day_tasks = sorted(q_plan.all(), key=lambda x: x.scheduled_datetime)

        # Просроченные невыполненные задачи за предыдущие дни (показываем на Сегодня)
        overdue_tasks: List[WorkPlan] = []
        if target_day == today_d:
            q_ov = self.session.query(WorkPlan).filter(
                WorkPlan.is_deleted.is_(False),
                WorkPlan.is_completed.is_(False),
                WorkPlan.scheduled_datetime < datetime.combine(today_d, time.min),
            )
            if not is_chief:
                q_ov = q_ov.filter(WorkPlan.assignee_id == emp_id)
            overdue_tasks = sorted(q_ov.all(), key=lambda x: x.scheduled_datetime)

        # Контрольные сроки УД и КУСП на выбранную дату
        q_cases = self.session.query(CriminalCase).filter(
            CriminalCase.is_deleted.is_(False),
            CriminalCase.status == "in_progress",
            CriminalCase.current_deadline == target_day,
        )
        if not is_chief:
            q_cases = q_cases.filter(CriminalCase.lead_investigator_id == emp_id)
        due_cases = q_cases.all()

        q_mats = self.session.query(InspectionMaterial).filter(
            InspectionMaterial.is_deleted.is_(False),
            InspectionMaterial.status.in_(("in_check", "extended_10", "extended_30")),
            InspectionMaterial.check_deadline == target_day,
        )
        if not is_chief:
            q_mats = q_mats.filter(InspectionMaterial.assignee_id == emp_id)
        due_mats = q_mats.all()

        alerts_lines = []
        if overdue_tasks:
            alerts_lines.append(f"⚠️ Просрочено невыполненных пунктов плана: {len(overdue_tasks)}")
        for c in due_cases:
            alerts_lines.append(f"⏰ Истекает срок следствия: УД № {c.case_number}")
        for m in due_mats:
            alerts_lines.append(f"📋 Истекает срок проверки: КУСП № {m.kusp_number}")

        if alerts_lines:
            self.alerts_box.setText("\n".join(alerts_lines))
            self.alerts_box.show()
        else:
            self.alerts_box.hide()

        # Построение часовых строк 06:00 - 22:00
        total_hours = END_HOUR - START_HOUR + 1
        for idx, hr in enumerate(range(START_HOUR, END_HOUR + 1)):
            lbl_h = QLabel(f"{hr:02d}:00")
            lbl_h.setFixedWidth(48)
            lbl_h.setAlignment(Qt.AlignRight | Qt.AlignTop)
            lbl_h.setStyleSheet("color: #64748B; font-weight: bold; padding-top: 4px; padding-right: 4px;")
            self.grid_layout.addWidget(lbl_h, idx, 0)

            drop_zone = HourSlotDropZone(hr, parent=self.grid_container)
            drop_zone.card_dropped.connect(self._on_card_dropped)
            self.grid_layout.addWidget(drop_zone, idx, 1)

        # Размещение карточек мероприятий (с учётом длительности в часах)
        done_cnt = sum(1 for t in day_tasks if t.is_completed)
        for wp in day_tasks:
            hr = max(START_HOUR, min(END_HOUR, wp.scheduled_datetime.hour))
            row_idx = hr - START_HOUR
            dur_min = max(60, int(getattr(wp, "duration_minutes", None) or 60))
            span_rows = max(1, min(total_hours - row_idx, (dur_min + 59) // 60))

            card = EventCardWidget(wp, is_overdue=False, parent=self.grid_container)
            card.setMinimumHeight(ROW_HEIGHT * span_rows - 4)
            card.toggled.connect(self._on_task_toggled)
            card.double_clicked.connect(self._open_case)
            card.summons_requested.connect(self._generate_summons)
            self.grid_layout.addWidget(card, row_idx, 1, span_rows, 1)

        self.grid_layout.setColumnStretch(1, 1)
        self.summary_lbl.setText(
            f"Мероприятий на день: {len(day_tasks)} (выполнено: {done_cnt}) | Просрочено: {len(overdue_tasks)}"
        )

    def _on_card_dropped(self, wp_id: str, new_hour: int):
        """Смещает время начала мероприятия при перетаскивании карточки на другой час."""
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == wp_id).first()
        if not wp:
            return
        safe_h = max(START_HOUR, min(END_HOUR, new_hour))
        old_dt = wp.scheduled_datetime
        qd = self.date_ed.date()
        wp.scheduled_datetime = datetime(qd.year(), qd.month(), qd.day(), safe_h, old_dt.minute)
        AuditLogger.log_update(self.session, wp, self.current_user.employee_id, wp.case_id)
        self.session.commit()
        self.refresh_plan()
        self.plan_changed.emit()

    def _on_task_toggled(self, wp_id: str, checked: bool):
        """Обновляет отметку выполнения пункта плана."""
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == wp_id).first()
        if wp:
            wp.is_completed = checked
            AuditLogger.log_update(self.session, wp, self.current_user.employee_id, wp.case_id)
            self.session.commit()
            self.refresh_plan()
            self.plan_changed.emit()

    def _generate_summons(self, wp_id: str):
        """Формирует повестку о вызове на допрос (.docx) непосредственно из карточки планировщика."""
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == wp_id).first()
        if not wp or not wp.case or not wp.participant:
            return
        out = DocumentGenerator.generate_summons_docx(
            wp.case, wp.participant, wp.scheduled_datetime, self.current_user, wp.room_number or ""
        )
        QMessageBox.information(self, "Повестка сформирована", f"Файл повестки сохранён:\n{out}")
        if platform.system().lower().startswith("win"):
            os.startfile(str(out))
        else:
            subprocess.Popen(["xdg-open", str(out)])

    def _open_case(self, kind: str, case_id: str):
        """Открывает карточку связанного уголовного дела."""
        if kind == "case" and case_id:
            from sours.ui.case_card_window import CaseCardWindow
            CaseCardWindow(case_id, self.current_user, parent=self).exec_()
            self.refresh_plan()
            self.plan_changed.emit()

    def _add_task(self):
        """Открывает диалог планирования нового следственного действия с выбором участника, кабинета и длительности."""
        q = self.session.query(CriminalCase).filter(
            CriminalCase.is_deleted.is_(False),
            CriminalCase.status == "in_progress",
        )
        if self.current_user.role in ("investigator", "inquirer"):
            q = q.filter(CriminalCase.lead_investigator_id == self.current_user.employee_id)
        cases = q.order_by(CriminalCase.case_number.asc()).all()
        if not cases:
            QMessageBox.information(self, "Планирование", "Нет активных уголовных дел в производстве.")
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("Запланировать мероприятие")
        dlg.resize(540, 310)
        f = QFormLayout(dlg)

        case_cb = QComboBox()
        for c in cases:
            case_cb.addItem(f"УД № {c.case_number} — {c.short_summary[:36]}", c.id)

        part_cb = QComboBox()

        def _sync_parts():
            part_cb.clear()
            part_cb.addItem("— Без вызова конкретного участника —", None)
            cid = case_cb.currentData()
            c_obj = next((x for x in cases if x.id == cid), None)
            if c_obj:
                for p in c_obj.participants:
                    if not p.is_deleted:
                        part_cb.addItem(p.full_name, p.id)

        case_cb.currentIndexChanged.connect(_sync_parts)
        _sync_parts()

        time_ed = QTimeEdit(QTime(10, 0))
        time_ed.setDisplayFormat("HH:mm")
        dur_sp = QSpinBox()
        dur_sp.setRange(1, 8)
        dur_sp.setValue(1)
        dur_sp.setSuffix(" ч.")

        room_ed = QLineEdit()
        room_ed.setPlaceholderText("Номер кабинета для повестки")

        title_cb = QComboBox()
        title_cb.setEditable(True)
        title_cb.addItems([
            "",
            "Допрос свидетеля",
            "Допрос потерпевшего",
            "Допрос подозреваемого / обвиняемого",
            "Проведение очной ставки",
            "Назначение судебной экспертизы",
            "Выполнить требования ст. 215 УПК РФ",
            "Составление обвинительного заключения (акта)",
        ])

        ok_b = QPushButton("💾 Добавить в расписание")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Уголовное дело *:", case_cb)
        f.addRow("Вызываемый участник:", part_cb)
        f.addRow("Время начала:", time_ed)
        f.addRow("Длительность (строк):", dur_sp)
        f.addRow("Кабинет №:", room_ed)
        f.addRow("Мероприятие *:", title_cb)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and title_cb.currentText().strip():
            qd = self.date_ed.date()
            qt = time_ed.time()
            sched_dt = datetime(qd.year(), qd.month(), qd.day(), qt.hour(), qt.minute())
            cid = case_cb.currentData()

            wp = WorkPlan(
                case_id=cid,
                action_title=title_cb.currentText().strip(),
                scheduled_datetime=sched_dt,
                duration_minutes=dur_sp.value() * 60,
                assignee_id=self.current_user.employee_id,
                participant_id=part_cb.currentData(),
                room_number=room_ed.text().strip() or None,
                is_completed=False,
            )
            self.session.add(wp)
            self.session.flush()
            AuditLogger.log_create(self.session, wp, self.current_user.employee_id, cid)
            self.session.commit()
            self.refresh_plan()
            self.plan_changed.emit()
