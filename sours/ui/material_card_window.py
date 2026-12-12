#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import os
import platform
import subprocess
from datetime import datetime, date, timedelta
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QTabWidget, QWidget,
    QLabel, QLineEdit, QDateTimeEdit, QDateEdit, QComboBox, QCheckBox,
    QTextEdit, QPushButton, QMenu, QSpinBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QMessageBox
)
from PyQt5.QtCore import Qt, QDateTime, QDate

from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.employee import Employee
from sours.models.inspection_material import InspectionMaterial
from sours.services.material_service import MaterialService
from sours.services.participant_service import ParticipantAndEvidenceService, STORAGE_CATEGORY_LABELS
from sours.services.uk_jurisdiction_service import UkJurisdictionService

class MaterialCardWindow(QDialog):
    """Карточка материала проверки сообщения о преступлении (КУСП, ст. 144–148 УПК РФ)."""

    def __init__(self, material_id: str | None, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.material = (
            self.session.query(InspectionMaterial).filter(InspectionMaterial.id == material_id).first()
            if material_id else None
        )
        self.setWindowTitle(
            f"Материал проверки КУСП № {self.material.kusp_number}" if self.material else "Новый материал проверки КУСП"
        )
        self.resize(1160, 720)
        self._init_ui()
        if self.material:
            self._reload_all()

    def _init_ui(self):
        """Создаёт верхнюю панель управления, выпадающее меню 'Принять решение' и вкладки материала КУСП."""
        layout = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        btn_save = QPushButton("💾 Сохранить материал")
        btn_save.setObjectName("primaryBtn")
        btn_save.clicked.connect(self._save_material)

        self.btn_decision = QPushButton("⚖️ Принять решение ▼")
        self.btn_decision.setObjectName("successBtn")
        self.decision_menu = QMenu(self)
        self.act_ext_10 = self.decision_menu.addAction("⏳ Продлить срок проверки до 10 суток (ч. 3 ст. 144 УПК)")
        self.act_ext_30 = self.decision_menu.addAction("⏳ Продлить срок проверки до 30 суток (ч. 3 ст. 144 УПК)")
        self.decision_menu.addSeparator()
        self.act_cancel_refusal = self.decision_menu.addAction("🔄 Установить срок доп. проверки (отмена отказа в ВУД)")
        self.decision_menu.addSeparator()
        self.act_reassign = self.decision_menu.addAction("👤 Передать другому сотруднику")
        self.act_transfer = self.decision_menu.addAction("📨 Передать по подследственности (п. 3 ч. 1 ст. 145 УПК)")
        self.act_refuse = self.decision_menu.addAction("🚫 Отказать в возбуждении уголовного дела (ст. 148 УПК)")
        self.decision_menu.addSeparator()
        self.act_initiate = self.decision_menu.addAction("📁 Возбудить уголовное дело (ст. 146 УПК)")

        self.act_ext_10.triggered.connect(lambda: self._handle_decision("extend_10"))
        self.act_ext_30.triggered.connect(lambda: self._handle_decision("extend_30"))
        self.act_cancel_refusal.triggered.connect(self._open_cancel_refusal_dialog)
        self.act_reassign.triggered.connect(self._reassign_employee)
        self.act_transfer.triggered.connect(lambda: self._handle_decision("transfer"))
        self.act_refuse.triggered.connect(lambda: self._handle_decision("refuse"))
        self.act_initiate.triggered.connect(self._initiate_case_from_material)
        self.btn_decision.setMenu(self.decision_menu)

        top_bar.addWidget(btn_save)
        top_bar.addWidget(self.btn_decision)
        top_bar.addStretch()
        layout.addLayout(top_bar)

        self.banner = QLabel("Новый материал проверки КУСП (первоначальный срок — 3 суток)")
        self.banner.setStyleSheet(
            "background-color: #EFF6FF; color: #1E3A8A; padding: 8px 12px; "
            "border: 1px solid #BFDBFE; border-radius: 6px; font-weight: bold;"
        )
        layout.addWidget(self.banner)

        self.tabs = QTabWidget()

        # 1. Основные сведения и решения
        t1 = QWidget()
        v1 = QVBoxLayout(t1)
        f1 = QFormLayout()

        self.kusp_ed = QLineEdit()
        self.kusp_dt = QDateTimeEdit(QDateTime.currentDateTime())
        self.kusp_dt.setCalendarPopup(True)
        self.grounds_ed = QLineEdit("Заявление о преступлении")
        self.app_ed = QLineEdit()
        self.place_ed = QLineEdit()

        uk_row = QHBoxLayout()
        self.uk_art_cb = QComboBox()
        self.uk_part_cb = QComboBox()
        self.uk_pts_ed = QLineEdit()
        self.uk_pts_ed.setPlaceholderText("пункты (напр. а, в)")
        self.uk_all_chk = QCheckBox("Все статьи УК РФ")
        self.uk_all_chk.stateChanged.connect(self._reload_uk_articles)
        self.uk_art_cb.currentIndexChanged.connect(self._reload_uk_parts)
        uk_row.addWidget(QLabel("Ст."))
        uk_row.addWidget(self.uk_art_cb, stretch=2)
        uk_row.addWidget(QLabel("ч."))
        uk_row.addWidget(self.uk_part_cb, stretch=1)
        uk_row.addWidget(QLabel("п."))
        uk_row.addWidget(self.uk_pts_ed, stretch=1)
        uk_row.addWidget(self.uk_all_chk)

        self.sum_ed = QTextEdit()
        self.sum_ed.setMaximumHeight(95)

        f1.addRow("Номер КУСП *:", self.kusp_ed)
        f1.addRow("Дата и время регистрации:", self.kusp_dt)
        f1.addRow("Повод проверки:", self.grounds_ed)
        f1.addRow("Заявитель / организация:", self.app_ed)
        f1.addRow("Место происшествия:", self.place_ed)
        f1.addRow("Предварительная квалификация:", uk_row)
        f1.addRow("Фабула сообщения *:", self.sum_ed)
        v1.addLayout(f1)

        self.dec_tbl = QTableWidget(0, 5)
        self.dec_tbl.setHorizontalHeaderLabels(["Дата", "Решение", "Основание", "Новый срок", "Примечание"])
        self.dec_tbl.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.dec_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v1.addWidget(QLabel("<b>История процессуальных решений по материалу:</b>"))
        v1.addWidget(self.dec_tbl, stretch=1)
        self.tabs.addTab(t1, "1. Сведения и решения")

        # 2. Участники проверки
        t2 = QWidget()
        v2 = QVBoxLayout(t2)
        btn_p = QPushButton("➕ Добавить заявителя / очевидца / заподозренного")
        btn_p.clicked.connect(self._add_participant)
        self.part_tbl = QTableWidget(0, 4)
        self.part_tbl.setHorizontalHeaderLabels(["Статус", "ФИО", "Дата рожд.", "Адрес / телефон"])
        self.part_tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.part_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v2.addWidget(btn_p, alignment=Qt.AlignLeft)
        v2.addWidget(self.part_tbl)
        self.tabs.addTab(t2, "2. Участники проверки")

        # 3. Осмотры и вещдоки
        t3 = QWidget()
        v3 = QVBoxLayout(t3)
        b3 = QHBoxLayout()
        btn_insp = QPushButton("➕ Добавить осмотр места происшествия")
        btn_insp.clicked.connect(self._add_inspection)
        btn_ev = QPushButton("➕ Зафиксировать изъятый предмет")
        btn_ev.clicked.connect(self._add_evidence)
        b3.addWidget(btn_insp)
        b3.addWidget(btn_ev)
        b3.addStretch()

        self.insp_tbl = QTableWidget(0, 3)
        self.insp_tbl.setHorizontalHeaderLabels(["Вид осмотра", "Дата и время", "Место и результаты"])
        self.insp_tbl.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.insp_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)

        self.ev_tbl = QTableWidget(0, 3)
        self.ev_tbl.setHorizontalHeaderLabels(["Предмет", "Категория хранения", "Статус"])
        self.ev_tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.ev_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)

        v3.addLayout(b3)
        v3.addWidget(self.insp_tbl)
        v3.addWidget(self.ev_tbl)
        self.tabs.addTab(t3, "3. Осмотры и предметы")

        # 4. Файлы материала КУСП
        t4 = QWidget()
        v4 = QVBoxLayout(t4)
        self.files_tbl = QTableWidget(0, 3)
        self.files_tbl.setHorizontalHeaderLabels(["Дата изменения", "Файл в папке КУСП", "Размер (байт)"])
        self.files_tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.files_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.files_tbl.doubleClicked.connect(self._open_file)
        v4.addWidget(self.files_tbl)
        self.tabs.addTab(t4, "4. Файлы материала")

        layout.addWidget(self.tabs, stretch=1)
        self._reload_uk_articles()

    def _reload_uk_articles(self):
        """Заполняет выпадающий список статей УК РФ с учётом фильтра подследственности."""
        emp = self.current_user.employee
        ag = emp.department.agency_type if (emp and emp.department) else "ovd_investigation"
        items = UkJurisdictionService.get_articles_for_agency(ag, show_all=self.uk_all_chk.isChecked())
        seen = {}
        for it in items:
            seen.setdefault(it["article"], it["title"])

        self.uk_art_cb.blockSignals(True)
        self.uk_art_cb.clear()
        for art, title in seen.items():
            self.uk_art_cb.addItem(f"{art} — {title[:45]}", art)
        self.uk_art_cb.blockSignals(False)
        self._reload_uk_parts()

    def _reload_uk_parts(self):
        """Заполняет список частей выбранной статьи УК РФ."""
        art = self.uk_art_cb.currentData()
        rules = UkJurisdictionService.load_rules()
        parts = sorted({k.split(":")[1] for k in rules if k.startswith(f"{art}:")}) or ["1"]
        self.uk_part_cb.clear()
        for p in parts:
            self.uk_part_cb.addItem("без части" if p == "0" else f"ч. {p}", p)

    def _update_decision_menu_state(self):
        """Блокирует повторное продление до 10 и 30 суток в одном цикле и ограничивает отмену отказа руководителю."""
        is_chief = self.current_user.role in ("chief", "admin")
        if not self.material:
            self.act_ext_10.setEnabled(False)
            self.act_ext_30.setEnabled(False)
            self.act_cancel_refusal.setEnabled(False)
            return

        used = MaterialService.get_current_cycle_extensions(self.material)
        in_active_check = self.material.status in ("in_check", "extended_10", "extended_30")
        self.act_ext_10.setEnabled(in_active_check and ("extend_10" not in used))
        self.act_ext_30.setEnabled(in_active_check and ("extend_30" not in used))
        self.act_cancel_refusal.setEnabled(is_chief and self.material.status == "refused")

    def _reload_all(self):
        """Загружает данные материала КУСП во вкладки с русскоязычной локализацией."""
        if not self.material:
            return
        self.session.refresh(self.material)
        self.setWindowTitle(f"Материал проверки КУСП № {self.material.kusp_number}")

        st_ru = LabelsRu.material_status(self.material.status)
        dl_s = self.material.check_deadline.strftime("%d.%m.%Y") if self.material.check_deadline else "—"
        self.banner.setText(
            f"КУСП № {self.material.kusp_number} | Статус: {st_ru} | Срок проверки до: {dl_s}"
        )
        self._update_decision_menu_state()

        self.kusp_ed.setText(self.material.kusp_number)
        self.kusp_dt.setDateTime(QDateTime(self.material.kusp_datetime))
        self.grounds_ed.setText(self.material.check_grounds or "")
        self.app_ed.setText(self.material.applicant or "")
        self.place_ed.setText(self.material.crime_place or "")
        self.uk_pts_ed.setText(self.material.uk_points or "")
        self.sum_ed.setPlainText(self.material.summary or "")

        if self.material.uk_code:
            art, part = UkJurisdictionService.decode_uk_code(self.material.uk_code)
            idx_a = self.uk_art_cb.findData(art)
            if idx_a < 0:
                self.uk_all_chk.setChecked(True)
                idx_a = self.uk_art_cb.findData(art)
            if idx_a >= 0:
                self.uk_art_cb.setCurrentIndex(idx_a)
            idx_p = self.uk_part_cb.findData(part)
            if idx_p >= 0:
                self.uk_part_cb.setCurrentIndex(idx_p)

        decs = sorted([d for d in self.material.decisions if not d.is_deleted], key=lambda x: x.decision_date)
        self.dec_tbl.setRowCount(len(decs))
        for r, d in enumerate(decs):
            self.dec_tbl.setItem(r, 0, QTableWidgetItem(d.decision_date.strftime("%d.%m.%Y")))
            self.dec_tbl.setItem(r, 1, QTableWidgetItem(LabelsRu.decision_type(d.decision_type)))
            self.dec_tbl.setItem(r, 2, QTableWidgetItem(d.grounds_article or "—"))
            self.dec_tbl.setItem(r, 3, QTableWidgetItem(d.new_deadline_date.strftime("%d.%m.%Y") if d.new_deadline_date else "—"))
            self.dec_tbl.setItem(r, 4, QTableWidgetItem(d.notes or ""))

        parts = [p for p in self.material.participants if not p.is_deleted]
        self.part_tbl.setRowCount(len(parts))
        for r, p in enumerate(parts):
            self.part_tbl.setItem(r, 0, QTableWidgetItem(LabelsRu.participant_role(p.role_type)))
            self.part_tbl.setItem(r, 1, QTableWidgetItem(p.full_name))
            self.part_tbl.setItem(r, 2, QTableWidgetItem(p.birth_date.strftime("%d.%m.%Y") if p.birth_date else "—"))
            self.part_tbl.setItem(r, 3, QTableWidgetItem(f"{p.priority_address} {p.mobile_phones or ''}".strip()))

        insps = [i for i in self.material.inspections if not i.is_deleted]
        self.insp_tbl.setRowCount(len(insps))
        for r, i in enumerate(insps):
            self.insp_tbl.setItem(r, 0, QTableWidgetItem(i.inspection_type))
            self.insp_tbl.setItem(r, 1, QTableWidgetItem(i.inspection_datetime.strftime("%d.%m.%Y %H:%M")))
            self.insp_tbl.setItem(r, 2, QTableWidgetItem(f"{i.location} — {i.summary or ''}"))

        evs = [e for e in self.material.evidence if not e.is_deleted]
        self.ev_tbl.setRowCount(len(evs))
        for r, e in enumerate(evs):
            self.ev_tbl.setItem(r, 0, QTableWidgetItem(e.item_name))
            self.ev_tbl.setItem(r, 1, QTableWidgetItem(STORAGE_CATEGORY_LABELS.get(e.storage_category, e.storage_category)))
            self.ev_tbl.setItem(r, 2, QTableWidgetItem(LabelsRu.evidence_status(e.status)))

        kusp_dir = SettingsService.get_export_dir() / f"КУСП_{SettingsService.sanitize_folder_name(self.material.kusp_number)}"
        kusp_dir.mkdir(parents=True, exist_ok=True)
        files = sorted([f for f in kusp_dir.rglob("*") if f.is_file()], key=lambda x: x.stat().st_mtime, reverse=True)
        self.files_tbl.setRowCount(len(files))
        for r, f in enumerate(files):
            it0 = QTableWidgetItem(datetime.fromtimestamp(f.stat().st_mtime).strftime("%d.%m.%Y %H:%M"))
            it0.setData(Qt.UserRole, str(f))
            self.files_tbl.setItem(r, 0, it0)
            self.files_tbl.setItem(r, 1, QTableWidgetItem(f.name))
            self.files_tbl.setItem(r, 2, QTableWidgetItem(str(f.stat().st_size)))

    def _save_material(self):
        """Сохраняет реквизиты материала проверки КУСП."""
        k_num = self.kusp_ed.text().strip()
        if not k_num:
            QMessageBox.warning(self, "Проверка", "Укажите регистрационный номер КУСП.")
            return

        uk_code = UkJurisdictionService.encode_uk_code(
            self.uk_art_cb.currentData(),
            self.uk_part_cb.currentData(),
        )
        payload = {
            "kusp_number": k_num,
            "kusp_datetime": self.kusp_dt.dateTime().toPyDateTime(),
            "check_grounds": self.grounds_ed.text().strip(),
            "applicant": self.app_ed.text().strip(),
            "crime_place": self.place_ed.text().strip(),
            "uk_code": uk_code,
            "uk_points": self.uk_pts_ed.text().strip(),
            "summary": self.sum_ed.toPlainText().strip(),
            "assignee_id": self.material.assignee_id if self.material else self.current_user.employee_id,
        }
        self.material = MaterialService.save_material(
            self.session, self.material, payload, self.current_user.employee_id
        )
        self._reload_all()
        QMessageBox.information(self, "Сохранено", f"Материал проверки КУСП № {self.material.kusp_number} сохранён.")

    def _require_saved(self) -> bool:
        """Проверяет, что материал КУСП предварительно сохранён в базе."""
        if not self.material:
            QMessageBox.warning(self, "Внимание", "Сначала сохраните карточку материала КУСП.")
            return False
        return True

    def _handle_decision(self, dtype: str):
        """Обрабатывает продление до 10/30 суток, отказ в ВУД или передачу по подследственности."""
        if not self._require_saved():
            return

        titles = {
            "extend_10": "Продление срока проверки до 10 суток (ч. 3 ст. 144 УПК РФ)",
            "extend_30": "Продление срока проверки до 30 суток (ч. 3 ст. 144 УПК РФ)",
            "refuse": "Отказ в возбуждении уголовного дела (ст. 148 УПК РФ)",
            "transfer": "Передача сообщения по подследственности (п. 3 ч. 1 ст. 145 УПК РФ)",
        }
        dlg = QDialog(self)
        dlg.setWindowTitle(titles.get(dtype, "Процессуальное решение"))
        dlg.resize(480, 220)
        f = QFormLayout(dlg)

        dt_ed = QDateEdit(QDate.currentDate())
        dt_ed.setCalendarPopup(True)
        art_ed = QLineEdit(
            "ч. 3 ст. 144 УПК РФ" if dtype in ("extend_10", "extend_30")
            else ("ст. 148 УПК РФ" if dtype == "refuse" else "п. 3 ч. 1 ст. 145 УПК РФ")
        )
        note_ed = QTextEdit()
        note_ed.setMaximumHeight(80)
        ok_b = QPushButton("💾 Зафиксировать решение")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Дата решения:", dt_ed)
        f.addRow("Норма УПК РФ:", art_ed)
        f.addRow("Основание / примечание:", note_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted:
            qd = dt_ed.date()
            try:
                MaterialService.add_decision(
                    self.session,
                    self.material,
                    {
                        "decision_type": dtype,
                        "decision_date": date(qd.year(), qd.month(), qd.day()),
                        "grounds_article": art_ed.text().strip(),
                        "authorized_by_id": self.current_user.employee_id,
                        "notes": note_ed.toPlainText().strip(),
                    },
                    self.current_user.employee_id,
                )
                self._reload_all()
            except ValueError as exc:
                QMessageBox.warning(self, "Ограничение УПК РФ", str(exc))

    def _open_cancel_refusal_dialog(self):
        """Открывает окно отмены отказа в ВУД руководителем с установкой срока доп. проверки и генерацией .docx."""
        if not self._require_saved():
            return
        if self.current_user.role not in ("chief", "admin"):
            QMessageBox.warning(self, "Доступ ограничен", "Отмена отказа в ВУД доступна только руководителю.")
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("Отмена отказа в ВУД и установление срока доп. проверки (ч. 6 ст. 148 УПК РФ)")
        dlg.resize(520, 260)
        f = QFormLayout(dlg)

        cancel_dt = QDateEdit(QDate.currentDate())
        cancel_dt.setCalendarPopup(True)
        days_sp = QSpinBox()
        days_sp.setRange(1, 30)
        days_sp.setValue(10)
        days_sp.setSuffix(" сут.")

        deadline_preview = QLabel()

        def _upd_preview():
            qd = cancel_dt.date().addDays(days_sp.value())
            deadline_preview.setText(f"Новый контрольный срок проверки: до <b>{qd.toString('dd.MM.yyyy')}</b> г.")

        cancel_dt.dateChanged.connect(_upd_preview)
        days_sp.valueChanged.connect(_upd_preview)
        _upd_preview()

        reason_ed = QTextEdit()
        reason_ed.setMaximumHeight(80)
        reason_ed.setPlaceholderText("Укажите, какие проверочные мероприятия необходимо выполнить дополнительно...")

        ok_b = QPushButton("💾 Отменить отказ и сформировать постановление (.docx)")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Дата отмены отказа:", cancel_dt)
        f.addRow("Срок доп. проверки:", days_sp)
        f.addRow("", deadline_preview)
        f.addRow("Указания по проверке:", reason_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted:
            qd = cancel_dt.date()
            c_date = date(qd.year(), qd.month(), qd.day())
            new_dl = c_date + timedelta(days=days_sp.value())
            dec = MaterialService.add_decision(
                self.session,
                self.material,
                {
                    "decision_type": "cancel_refusal",
                    "decision_date": c_date,
                    "grounds_article": "ч. 6 ст. 148 УПК РФ",
                    "authorized_by_id": self.current_user.employee_id,
                    "new_deadline_date": new_dl,
                    "notes": reason_ed.toPlainText().strip(),
                },
                self.current_user.employee_id,
            )
            doc_path = MaterialService.generate_cancel_refusal_docx(
                self.material, dec, self.current_user, days_sp.value()
            )
            self._reload_all()
            QMessageBox.information(
                self,
                "Постановление сформировано",
                f"Отказ в ВУД отменён, установлен срок проверки до {new_dl.strftime('%d.%m.%Y')} г.\n"
                f"Постановление сохранено:\n{doc_path}",
            )

    def _reassign_employee(self):
        """Открывает диалог передачи материала проверки КУСП другому сотруднику подразделения."""
        if not self._require_saved():
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Передача материала КУСП другому сотруднику")
        f = QFormLayout(dlg)
        cb = QComboBox()
        for e in self.session.query(Employee).filter(Employee.is_deleted.is_(False)).order_by(Employee.last_name.asc()).all():
            cb.addItem(f"{e.full_name} ({e.position})", e.id)
        ok_b = QPushButton("👤 Передать материал")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Новый исполнитель:", cb)
        f.addRow("", ok_b)
        if dlg.exec_() == QDialog.Accepted and cb.currentData():
            MaterialService.transfer_material_to_employee(
                self.session, self.material, cb.currentData(), self.current_user
            )
            self._reload_all()

    def _initiate_case_from_material(self):
        """Преобразует материал КУСП в уголовное дело с проверкой подследственности (ст. 151, 157 УПК РФ)."""
        if not self._require_saved():
            return
        emp = self.current_user.employee
        user_ag = emp.department.agency_type if (emp and emp.department) else "ovd_investigation"
        parts = [p for p in self.material.participants if not p.is_deleted]
        ok_jur, msg_jur, is_157 = UkJurisdictionService.validate_initiation_jurisdiction(
            user_ag, self.material.uk_code or 1580010, self.material.uk_points, parts, allow_inquirer_override=True
        )
        if not ok_jur:
            QMessageBox.critical(self, "Нарушение подследственности", msg_jur)
            return
        if is_157:
            QMessageBox.warning(self, "Неотложные следственные действия (ст. 157 УПК РФ)", msg_jur)

        dlg = QDialog(self)
        dlg.setWindowTitle("Возбуждение уголовного дела из материала КУСП (ст. 146 УПК РФ)")
        dlg.resize(480, 230)
        f = QFormLayout(dlg)
        num_ed = QLineEdit()
        dt_ed = QDateTimeEdit(QDateTime.currentDateTime())
        dt_ed.setCalendarPopup(True)
        place_ed = QLineEdit(self.material.crime_place or "г. Владивосток")
        form_cb = QComboBox()
        form_cb.addItem("Предварительное следствие", "preliminary_investigation")
        form_cb.addItem("Дознание", "inquiry")
        form_cb.addItem("Дознание в сокращённой форме", "short_inquiry")
        ok_b = QPushButton("📁 Возбудить уголовное дело")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Номер нового УД *:", num_ed)
        f.addRow("Дата и время ВУД:", dt_ed)
        f.addRow("Место вынесения:", place_ed)
        f.addRow("Форма расследования:", form_cb)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and num_ed.text().strip():
            case = MaterialService.convert_material_to_case(
                self.session,
                self.material,
                num_ed.text().strip(),
                dt_ed.dateTime().toPyDateTime(),
                place_ed.text().strip(),
                form_cb.currentData(),
                is_157,
                self.current_user,
            )
            self._reload_all()
            from sours.ui.case_card_window import CaseCardWindow
            CaseCardWindow(case.id, self.current_user, parent=self).exec_()

    def _add_participant(self):
        """Открывает диалог добавления участника проверки КУСП."""
        if not self._require_saved():
            return
        from sours.ui.participant_dialog import ParticipantDialog
        dlg = ParticipantDialog(material_mode=True, parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.save_participant(
                self.session, None, dlg.result_data, self.current_user.employee_id, material_id=self.material.id
            )
            self._reload_all()

    def _add_inspection(self):
        """Открывает диалог регистрации осмотра места происшествия по материалу КУСП."""
        if not self._require_saved():
            return
        from sours.ui.inspection_dialog import InspectionDialog
        dlg = InspectionDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.add_inspection(
                self.session, dlg.result_data, self.current_user.employee_id, material_id=self.material.id
            )
            self._reload_all()

    def _add_evidence(self):
        """Открывает диалог фиксации изъятого предмета по материалу КУСП."""
        if not self._require_saved():
            return
        from sours.ui.evidence_registry_window import EvidenceItemDialog
        dlg = EvidenceItemDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.save_evidence(
                self.session, None, dlg.result_data, self.current_user.employee_id, material_id=self.material.id
            )
            self._reload_all()

    def _open_file(self):
        """Открывает выбранный файл из папки материала КУСП в программе по умолчанию ОС."""
        row = self.files_tbl.currentRow()
        if row >= 0:
            fpath = self.files_tbl.item(row, 0).data(Qt.UserRole)
            if fpath and os.path.exists(fpath):
                if platform.system().lower().startswith("win"):
                    os.startfile(fpath)
                else:
                    subprocess.Popen(["xdg-open", fpath])
