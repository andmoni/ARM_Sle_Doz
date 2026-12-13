#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 08.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import json
from datetime import datetime, date, time, timedelta
from typing import List
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QCheckBox, QDialog, QFormLayout, QComboBox,
    QLineEdit, QTimeEdit, QSpinBox, QMessageBox, QMenu
)
from PyQt5.QtGui import QDrag, QFont
from PyQt5.QtCore import Qt, QDate, QTime, QMimeData, pyqtSignal
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.inspection_material import InspectionMaterial
from sours.models.work_plan import WorkPlan
from sours.services.document_generator import DocumentGenerator
from sours.ui.daily_planner_widget_ui import Ui_DailyPlannerWidget
from sours.ui.ui_helpers import open_file_in_os

START_HOUR = 6
END_HOUR = 22
ROW_HEIGHT = 50

class EventCardWidget(QFrame):
    """Интерактивная карточка мероприятия для почасовой сетки (06:00–22:00) с контекстным меню."""

    toggled = pyqtSignal(str, bool)
    double_clicked = pyqtSignal(str, str)
    summons_requested = pyqtSignal(str)
    edit_requested = pyqtSignal(str)
    delete_requested = pyqtSignal(str)

    def __init__(self, wp: WorkPlan, is_overdue: bool = False, parent=None):
        """Формирует карточку задачи в расписании с индикацией статуса и кнопкой повестки."""
        super().__init__(parent)
        self.wp = wp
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
            f"EventCardWidget {{ background-color: {bg}; border: 1.5px solid {border}; border-radius: 8px; }}"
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

        if wp.case:
            source_label = f"УД № {wp.case.case_number}"
        elif getattr(wp, "material", None):
            source_label = f"КУСП № {wp.material.kusp_number}"
        else:
            source_label = "Служебная задача"

        cab_str = f" • каб. {wp.room_number}" if getattr(wp, "room_number", None) else ""

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(1)

        top_lbl = QLabel(f"<b>{start_str}–{end_str}</b> • {source_label}{cab_str}")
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

        if getattr(wp, "participant_id", None) and (wp.case_id or getattr(wp, "material_id", None)):
            btn_sum = QPushButton("📨 Повестка")
            btn_sum.setToolTip("Сформировать повестку на допрос или извещение по КУСП (.docx)")
            btn_sum.setStyleSheet("padding: 2px 6px; font-size: 11px; min-height: 20px;")
            btn_sum.clicked.connect(lambda: self.summons_requested.emit(self.wp.id))
            layout.addWidget(btn_sum, alignment=Qt.AlignTop)

    def contextMenuEvent(self, event):
        """Открывает контекстное меню управления задачей по правой кнопке мыши."""
        menu = QMenu(self)
        act_edit = menu.addAction("✏️ Изменить задачу")
        toggle_title = "↩️ Снять отметку о выполнении" if self.wp.is_completed else "✅ Отметить как выполненную"
        act_toggle = menu.addAction(toggle_title)
        menu.addSeparator()
        act_cancel = menu.addAction("🗑️ Отменить задачу")

        chosen = menu.exec_(event.globalPos())
        if chosen == act_edit:
            self.edit_requested.emit(self.wp.id)
        elif chosen == act_toggle:
            self.toggled.emit(self.wp.id, not self.wp.is_completed)
        elif chosen == act_cancel:
            self.delete_requested.emit(self.wp.id)

    def mousePressEvent(self, event):
        """Фиксирует начальную точку перетаскивания карточки."""
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        """Возвращает стандартный курсор после завершения нажатия."""
        self.setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        """Инициирует операцию Drag & Drop при сдвиге карточки на 8 и более пикселей."""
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
        """Открывает связанную карточку УД или материала КУСП по двойному клику на карточке."""
        if event.button() == Qt.LeftButton:
            if self.wp.case_id:
                self.double_clicked.emit("case", self.wp.case_id)
            elif getattr(self.wp, "material_id", None):
                self.double_clicked.emit("material", self.wp.material_id)
        super().mouseDoubleClickEvent(event)

class HourSlotDropZone(QFrame):
    """Часовая ячейка-приёмник для перетаскивания карточки и создания задачи по двойному клику."""

    card_dropped = pyqtSignal(str, int)
    empty_double_clicked = pyqtSignal(int)

    def __init__(self, hour: int, parent=None):
        """Инициализирует часовой слот сетки с поддержкой Drag & Drop и двойного щелчка."""
        super().__init__(parent)
        self.hour = hour
        self.setAcceptDrops(True)
        self.setMinimumHeight(ROW_HEIGHT)
        self.setToolTip(f"Двойной клик — запланировать задачу на {hour:02d}:00")
        self._default_style = "HourSlotDropZone { background-color: #FFFFFF; border-bottom: 1px solid #E2E8F0; }"
        self._hover_style = "HourSlotDropZone { background-color: #EFF6FF; border: 1.5px dashed #2563EB; border-radius: 6px; }"
        self.setStyleSheet(self._default_style)

    def dragEnterEvent(self, event):
        """Подсвечивает часовой слот при наведении перетаскиваемой карточки."""
        if event.mimeData().hasText():
            self.setStyleSheet(self._hover_style)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        """Снимает подсветку при выходе курсора за границы слота."""
        self.setStyleSheet(self._default_style)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        """Переносит карточку мероприятия на выбранный час."""
        self.setStyleSheet(self._default_style)
        try:
            payload = json.loads(event.mimeData().text())
            if payload.get("wp_id"):
                self.card_dropped.emit(payload["wp_id"], self.hour)
                event.acceptProposedAction()
        except Exception:
            pass

    def mouseDoubleClickEvent(self, event):
        """Открывает диалог планирования новой задачи с предустановленным часом данного слота."""
        if event.button() == Qt.LeftButton:
            self.empty_double_clicked.emit(self.hour)
        super().mouseDoubleClickEvent(event)


class DailyPlannerWidget(QWidget):
    """Правая выдвижная панель ежедневного планирования с почасовой сеткой 06:00–22:00 и Drag & Drop."""

    plan_changed = pyqtSignal()

    def __init__(self, session: Session, current_user: User, parent=None):
        """Инициализирует панель ежедневного планировщика, привязывает сигналы и строит сетку на сегодня."""
        super().__init__(parent)
        self.ui = Ui_DailyPlannerWidget()
        self.ui.setupUi(self)
        self.session = session
        self.current_user = current_user
        self._bind_controls()
        self.refresh_plan()

    def _bind_controls(self):
        """Настраивает стили заголовков и привязывает кнопки навигации по датам и создания задач."""
        self.ui.hdr_lbl.setStyleSheet(
            "background-color: #1E3A8A; color: #FFFFFF; padding: 8px 10px; border-radius: 5px; font-weight: bold;"
        )
        self.ui.alerts_box.setStyleSheet(
            "background-color: #FEF3C7; color: #92400E; padding: 6px 8px; "
            "border: 1px solid #F59E0B; border-radius: 5px; font-size: 12px;"
        )
        self.ui.alerts_box.hide()
        self.ui.summary_lbl.setStyleSheet("color: #475569; font-weight: 600;")

        self.ui.date_ed.setDate(QDate.currentDate())
        self.ui.btn_prev.clicked.connect(lambda: self.ui.date_ed.setDate(self.ui.date_ed.date().addDays(-1)))
        self.ui.btn_next.clicked.connect(lambda: self.ui.date_ed.setDate(self.ui.date_ed.date().addDays(1)))
        self.ui.btn_today.clicked.connect(lambda: self.ui.date_ed.setDate(QDate.currentDate()))
        self.ui.date_ed.dateChanged.connect(self.refresh_plan)
        self.ui.btn_add.clicked.connect(lambda: self._add_task(10))

    def refresh_plan(self):
        """Перестраивает почасовую сетку 06:00–22:00, карточки задач и сводку просрочек на выбранную дату."""
        gl = self.ui.grid_layout
        while gl.count():
            item = gl.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        qd = self.ui.date_ed.date()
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

        q_cases = self.session.query(CriminalCase).filter(
            CriminalCase.is_deleted.is_(False),
            CriminalCase.status == "in_progress",
            CriminalCase.current_deadline == target_day,
        )
        if not is_chief:
            q_cases = q_cases.filter(CriminalCase.lead_investigator_id == emp_id)

        q_mats = self.session.query(InspectionMaterial).filter(
            InspectionMaterial.is_deleted.is_(False),
            InspectionMaterial.status.in_(("in_check", "extended_10", "extended_30")),
            InspectionMaterial.check_deadline == target_day,
        )
        if not is_chief:
            q_mats = q_mats.filter(InspectionMaterial.assignee_id == emp_id)

        alerts_lines = []
        if overdue_tasks:
            alerts_lines.append(f"⚠️ Просрочено невыполненных пунктов плана: {len(overdue_tasks)}")
        for c in q_cases.all():
            alerts_lines.append(f"⏰ Истекает срок следствия: УД № {c.case_number}")
        for m in q_mats.all():
            alerts_lines.append(f"📋 Истекает срок проверки: КУСП № {m.kusp_number}")

        if alerts_lines:
            self.ui.alerts_box.setText("\n".join(alerts_lines))
            self.ui.alerts_box.show()
        else:
            self.ui.alerts_box.hide()

        total_hours = END_HOUR - START_HOUR + 1
        for idx, hr in enumerate(range(START_HOUR, END_HOUR + 1)):
            lbl_h = QLabel(f"{hr:02d}:00")
            lbl_h.setFixedWidth(48)
            lbl_h.setAlignment(Qt.AlignRight | Qt.AlignTop)
            lbl_h.setStyleSheet("color: #64748B; font-weight: bold; padding-top: 4px; padding-right: 4px;")
            gl.addWidget(lbl_h, idx, 0)

            drop_zone = HourSlotDropZone(hr, parent=self.ui.grid_container)
            drop_zone.card_dropped.connect(self._on_card_dropped)
            drop_zone.empty_double_clicked.connect(self._add_task)
            gl.addWidget(drop_zone, idx, 1)

        done_cnt = sum(1 for t in day_tasks if t.is_completed)
        for wp in day_tasks:
            hr = max(START_HOUR, min(END_HOUR, wp.scheduled_datetime.hour))
            row_idx = hr - START_HOUR
            dur_min = max(60, int(getattr(wp, "duration_minutes", None) or 60))
            span_rows = max(1, min(total_hours - row_idx, (dur_min + 59) // 60))

            card = EventCardWidget(wp, is_overdue=False, parent=self.ui.grid_container)
            card.setMinimumHeight(ROW_HEIGHT * span_rows - 4)
            card.toggled.connect(self._on_task_toggled)
            card.double_clicked.connect(self._open_linked_object)
            card.summons_requested.connect(self._generate_summons)
            card.edit_requested.connect(self._edit_task)
            card.delete_requested.connect(self._cancel_task)
            gl.addWidget(card, row_idx, 1, span_rows, 1)

        gl.setColumnStretch(1, 1)
        self.ui.summary_lbl.setText(
            f"Мероприятий на день: {len(day_tasks)} (выполнено: {done_cnt}) | Просрочено: {len(overdue_tasks)}"
        )

    def _on_card_dropped(self, wp_id: str, new_hour: int):
        """Переносит время начала задачи при перетаскивании карточки на другой час."""
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == wp_id).first()
        if not wp:
            return
        safe_h = max(START_HOUR, min(END_HOUR, new_hour))
        old_dt = wp.scheduled_datetime
        qd = self.ui.date_ed.date()
        wp.scheduled_datetime = datetime(qd.year(), qd.month(), qd.day(), safe_h, old_dt.minute)
        AuditLogger.log_update(self.session, wp, self.current_user.employee_id, wp.case_id)
        self.session.commit()
        self.refresh_plan()
        self.plan_changed.emit()

    def _on_task_toggled(self, wp_id: str, checked: bool):
        """Изменяет отметку выполнения задачи и записывает действие в журнал аудита."""
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == wp_id).first()
        if wp:
            wp.is_completed = checked
            AuditLogger.log_update(self.session, wp, self.current_user.employee_id, wp.case_id)
            self.session.commit()
            self.refresh_plan()
            self.plan_changed.emit()

    def _edit_task(self, wp_id: str):
        """Открывает диалог редактирования параметров задачи (название, время, длительность, кабинет)."""
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == wp_id).first()
        if not wp:
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("Изменение задачи в ежедневном плане")
        dlg.resize(520, 240)
        f = QFormLayout(dlg)

        title_ed = QLineEdit(wp.action_title)
        time_ed = QTimeEdit(QTime(wp.scheduled_datetime.hour, wp.scheduled_datetime.minute))
        time_ed.setDisplayFormat("HH:mm")

        dur_sp = QSpinBox()
        dur_sp.setRange(1, 8)
        dur_sp.setValue(max(1, (wp.duration_minutes or 60) // 60))
        dur_sp.setSuffix(" ч.")

        room_ed = QLineEdit(wp.room_number or "")
        room_ed.setPlaceholderText("Номер кабинета / место проведения")

        ok_b = QPushButton("💾 Сохранить изменения")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Содержание задачи *:", title_ed)
        f.addRow("Время начала:", time_ed)
        f.addRow("Длительность (строк):", dur_sp)
        f.addRow("Кабинет / место:", room_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and title_ed.text().strip():
            qd = self.ui.date_ed.date()
            qt = time_ed.time()
            wp.action_title = title_ed.text().strip()
            wp.scheduled_datetime = datetime(qd.year(), qd.month(), qd.day(), qt.hour(), qt.minute())
            wp.duration_minutes = dur_sp.value() * 60
            wp.room_number = room_ed.text().strip() or None
            AuditLogger.log_update(self.session, wp, self.current_user.employee_id, wp.case_id)
            self.session.commit()
            self.refresh_plan()
            self.plan_changed.emit()

    def _cancel_task(self, wp_id: str):
        """Отменяет (удаляет из расписания) выбранную задачу после подтверждения пользователя."""
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == wp_id).first()
        if not wp:
            return
        ans = QMessageBox.question(
            self,
            "Отмена задачи",
            f"Отменить и убрать из расписания задачу:\n«{wp.action_title}»?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            AuditLogger.soft_delete(self.session, wp, self.current_user.employee_id, wp.case_id)
            self.session.commit()
            self.refresh_plan()
            self.plan_changed.emit()

    def _generate_summons(self, wp_id: str):
        """Формирует повестку на допрос (по УД) или извещение для объяснения (по КУСП) из карточки плана."""
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == wp_id).first()
        if not wp or not wp.participant:
            return
        if wp.case:
            out = DocumentGenerator.generate_summons_docx(
                wp.case, wp.participant, wp.scheduled_datetime, self.current_user, wp.room_number or ""
            )
            title_msg = "Повестка сформирована"
        elif getattr(wp, "material", None):
            out = DocumentGenerator.generate_kusp_notice_docx(
                wp.material, wp.participant, wp.scheduled_datetime, self.current_user, wp.room_number or ""
            )
            title_msg = "Извещение по КУСП сформировано"
        else:
            return
        QMessageBox.information(self, title_msg, f"Документ сохранён:\n{out}")
        open_file_in_os(out)

    def _open_linked_object(self, kind: str, obj_id: str):
        """Открывает карточку связанного уголовного дела или материала проверки КУСП."""
        if not obj_id:
            return
        if kind == "case":
            from sours.ui.case_card_window import CaseCardWindow
            CaseCardWindow(obj_id, self.current_user, parent=self).exec_()
        elif kind == "material":
            from sours.ui.material_card_window import MaterialCardWindow
            MaterialCardWindow(obj_id, self.current_user, parent=self).exec_()
        self.refresh_plan()
        self.plan_changed.emit()

    def _add_task(self, default_hour: int = 10):
        """Открывает диалог планирования задачи по УД, по КУСП или служебной задачи с заданным часом."""
        q_cases = self.session.query(CriminalCase).filter(
            CriminalCase.is_deleted.is_(False), CriminalCase.status == "in_progress"
        )
        q_mats = self.session.query(InspectionMaterial).filter(
            InspectionMaterial.is_deleted.is_(False),
            InspectionMaterial.status.in_(("in_check", "extended_10", "extended_30")),
        )
        if self.current_user.role in ("investigator", "inquirer"):
            q_cases = q_cases.filter(CriminalCase.lead_investigator_id == self.current_user.employee_id)
            q_mats = q_mats.filter(InspectionMaterial.assignee_id == self.current_user.employee_id)

        cases = q_cases.order_by(CriminalCase.case_number.asc()).all()
        mats = q_mats.order_by(InspectionMaterial.kusp_number.asc()).all()

        dlg = QDialog(self)
        dlg.setWindowTitle("Запланировать мероприятие / служебную задачу")
        dlg.resize(560, 340)
        f = QFormLayout(dlg)

        kind_cb = QComboBox()
        kind_cb.addItem("📁 По уголовному делу", "case")
        kind_cb.addItem("📋 По материалу проверки (КУСП)", "material")
        kind_cb.addItem("🗂️ Служебная / организационная задача (без дела)", "general")

        target_cb = QComboBox()
        part_cb = QComboBox()
        title_cb = QComboBox()
        title_cb.setEditable(True)

        def _on_kind_changed():
            kind = kind_cb.currentData()
            target_cb.blockSignals(True)
            target_cb.clear()
            title_cb.clear()
            if kind == "case":
                target_cb.setEnabled(True)
                for c in cases:
                    target_cb.addItem(f"УД № {c.case_number} — {c.short_summary[:38]}", c.id)
                title_cb.addItems([
                    "", "Допрос свидетеля", "Допрос потерпевшего", "Допрос подозреваемого / обвиняемого",
                    "Проведение очной ставки", "Назначение судебной экспертизы",
                    "Выполнить требования ст. 215 УПК РФ", "Составление обвинительного заключения (акта)",
                ])
            elif kind == "material":
                target_cb.setEnabled(True)
                for m in mats:
                    target_cb.addItem(f"КУСП № {m.kusp_number} — {(m.applicant or m.summary or '')[:38]}", m.id)
                title_cb.addItems([
                    "", "Получение объяснения от заявителя / очевидца", "Осмотр места происшествия",
                    "Направление запроса / назначение исследования",
                    "Подготовка постановления по результатам проверки (ст. 145 УПК РФ)",
                ])
            else:
                target_cb.setEnabled(False)
                target_cb.addItem("— Без привязки к делу или КУСП —", None)
                title_cb.addItems([
                    "", "Участие в судебном заседании", "Совещание у руководителя следственного органа / ОД",
                    "Сверка учётных карточек со штабом / прокуратурой",
                    "Дежурство в составе следственно-оперативной группы (СОГ)",
                ])
            target_cb.blockSignals(False)
            _sync_parts()

        def _sync_parts():
            part_cb.clear()
            part_cb.addItem("— Без вызова конкретного участника —", None)
            kind = kind_cb.currentData()
            oid = target_cb.currentData()
            if kind == "case" and oid:
                part_cb.setEnabled(True)
                c_obj = next((x for x in cases if x.id == oid), None)
                if c_obj:
                    for p in c_obj.participants:
                        if not p.is_deleted:
                            part_cb.addItem(p.full_name, p.id)
            elif kind == "material" and oid:
                part_cb.setEnabled(True)
                m_obj = next((x for x in mats if x.id == oid), None)
                if m_obj:
                    for p in m_obj.participants:
                        if not p.is_deleted:
                            part_cb.addItem(p.full_name, p.id)
            else:
                part_cb.setEnabled(False)

        kind_cb.currentIndexChanged.connect(_on_kind_changed)
        target_cb.currentIndexChanged.connect(_sync_parts)
        _on_kind_changed()

        safe_hour = max(START_HOUR, min(END_HOUR, int(default_hour)))
        time_ed = QTimeEdit(QTime(safe_hour, 0))
        time_ed.setDisplayFormat("HH:mm")
        dur_sp = QSpinBox()
        dur_sp.setRange(1, 8)
        dur_sp.setValue(1)
        dur_sp.setSuffix(" ч.")
        room_ed = QLineEdit()
        room_ed.setPlaceholderText("Номер кабинета / место проведения")

        ok_b = QPushButton("💾 Добавить в расписание")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Категория задачи *:", kind_cb)
        f.addRow("Объект (УД / КУСП):", target_cb)
        f.addRow("Вызываемый участник:", part_cb)
        f.addRow("Время начала:", time_ed)
        f.addRow("Длительность (строк):", dur_sp)
        f.addRow("Кабинет / место:", room_ed)
        f.addRow("Содержание задачи *:", title_cb)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and title_cb.currentText().strip():
            kind = kind_cb.currentData()
            oid = target_cb.currentData()
            if kind in ("case", "material") and not oid:
                QMessageBox.warning(self, "Проверка", "Выберите уголовное дело или материал КУСП из списка.")
                return
            qd = self.ui.date_ed.date()
            qt = time_ed.time()
            sched_dt = datetime(qd.year(), qd.month(), qd.day(), qt.hour(), qt.minute())
            case_id = oid if kind == "case" else None
            mat_id = oid if kind == "material" else None
            wp = WorkPlan(
                case_id=case_id,
                material_id=mat_id,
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
            AuditLogger.log_create(self.session, wp, self.current_user.employee_id, case_id)
            self.session.commit()
            self.refresh_plan()
            self.plan_changed.emit()
