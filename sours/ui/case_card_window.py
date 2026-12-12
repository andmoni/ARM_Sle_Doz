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
from datetime import datetime, date
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QTabWidget, QWidget,
    QLabel, QLineEdit, QDateTimeEdit, QComboBox, QCheckBox, QTextEdit,
    QDoubleSpinBox, QGroupBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QMessageBox
)
from PyQt5.QtGui import QColor, QBrush, QFont
from PyQt5.QtCore import Qt, QDateTime

from sours.core.audit_logger import AuditLogger
from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.work_plan import WorkPlan
from sours.models.supervisor_instruction import SupervisorInstruction
from sours.services.case_service import CaseService
from sours.services.deadline_calculator import DeadlineCalculator
from sours.services.participant_service import ParticipantAndEvidenceService, STORAGE_CATEGORY_LABELS
from sours.services.inventory_service import InventoryService
from sours.services.case_special_docs import CaseSpecialDocsService
from sours.services.report_service import ReportService
from sours.services.uk_jurisdiction_service import UkJurisdictionService
from sours.ui.inventory_table_widget import InventoryTableWidget

class CaseCardWindow(QDialog):
    """Карточка уголовного дела (10 вкладок: сроки, ущерб, эпизоды, участники, план, опись, указания)."""

    def __init__(self, case_id: str | None, current_user: User, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.case = (
            self.session.query(CriminalCase).filter(CriminalCase.id == case_id).first()
            if case_id else None
        )

        self.setWindowTitle(
            f"Уголовное дело № {self.case.case_number}" if self.case else "Возбуждение нового уголовного дела"
        )
        self.resize(1220, 760)
        self._init_ui()
        if self.case:
            self._reload_all()

    def _init_ui(self):
        """Создаёт верхнюю панель действий, информационный баннер и 10 тематических вкладок дела."""
        layout = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        btn_save = QPushButton("💾 Сохранить дело")
        btn_save.setObjectName("primaryBtn")
        btn_save.clicked.connect(self._save_case)

        btn_gen = QPushButton("📄 Создать документ")
        btn_gen.setObjectName("successBtn")
        btn_gen.clicked.connect(self._open_doc_gen)

        btn_batch = QPushButton("📑 Пакет документов")
        btn_batch.clicked.connect(self._open_batch_gen)

        btn_char = QPushButton("📋 Запросы характеристик")
        btn_char.clicked.connect(self._open_char_requests)

        btn_dec = QPushButton("⚖️ Решение по сроку / ст. 208 УПК")
        btn_dec.clicked.connect(self._add_decision)

        btn_join = QPushButton("🔗 Соединить дела (ст. 153 УПК)")
        btn_join.clicked.connect(self._join_case)

        for b in (btn_save, btn_gen, btn_batch, btn_char, btn_dec, btn_join):
            top_bar.addWidget(b)
        top_bar.addStretch()
        layout.addLayout(top_bar)

        self.info_banner = QLabel("Новое уголовное дело (заполните реквизиты и первоначальный эпизод)")
        self.info_banner.setStyleSheet(
            "background-color: #EFF6FF; color: #1E3A8A; padding: 8px 12px; "
            "border: 1px solid #BFDBFE; border-radius: 6px; font-weight: bold;"
        )
        layout.addWidget(self.info_banner)

        self.tabs = QTabWidget()
        self.tabs.tabBar().setUsesScrollButtons(True)

        # 1. Вкладка: Сроки, реквизиты и материальный ущерб
        t1 = QWidget()
        v1 = QVBoxLayout(t1)
        f1 = QFormLayout()

        self.num_ed = QLineEdit()
        self.init_dt = QDateTimeEdit(QDateTime.currentDateTime())
        self.init_dt.setCalendarPopup(True)
        self.place_ed = QLineEdit()
        self.grounds_ed = QLineEdit("Заявление о преступлении / материал КУСП")

        self.form_cb = QComboBox()
        self.form_cb.addItem("Предварительное следствие (2 мес.)", "preliminary_investigation")
        self.form_cb.addItem("Дознание (30 сут.)", "inquiry")
        self.form_cb.addItem("Дознание в сокращённой форме (15 сут.)", "short_inquiry")

        self.urgent_chk = QCheckBox("Возбуждено в порядке ст. 157 УПК РФ (неотложные следственные действия — 10 сут.)")
        self.sum_ed = QLineEdit()
        self.plot_ed = QTextEdit()
        self.plot_ed.setMaximumHeight(90)

        f1.addRow("Номер уголовного дела *:", self.num_ed)
        f1.addRow("Дата и время возбуждения:", self.init_dt)
        f1.addRow("Место вынесения постановления:", self.place_ed)
        f1.addRow("Повод и основание ВУД:", self.grounds_ed)
        f1.addRow("Форма расследования:", self.form_cb)
        f1.addRow("", self.urgent_chk)
        f1.addRow("Краткая фабула *:", self.sum_ed)
        f1.addRow("Подробная фабула (для ОЗ):", self.plot_ed)
        v1.addLayout(f1)

        # Блок учёта ущерба и обеспечительных мер
        dmg_group = QGroupBox("Сведения о материальном ущербе и его возмещении (ст. 115, 115.2 УПК РФ)")
        df = QFormLayout(dmg_group)

        def _make_money_spin() -> QDoubleSpinBox:
            sp = QDoubleSpinBox()
            sp.setRange(0.0, 999_999_999_999.99)
            sp.setDecimals(2)
            sp.setSingleStep(1000.0)
            sp.setGroupSeparatorShown(True)
            sp.setSuffix(" руб.")
            sp.valueChanged.connect(self._update_damage_ratio)
            return sp

        self.dmg_sp = _make_money_spin()
        self.susp_ops_sp = _make_money_spin()
        self.seized_sp = _make_money_spin()
        self.comp_sp = _make_money_spin()
        self.dmg_ratio_lbl = QLabel("Обеспечено / возмещено: 0.00 руб. (0.0%)")
        self.dmg_ratio_lbl.setStyleSheet("font-weight: bold; color: #15803D;")

        row_m1 = QHBoxLayout()
        row_m1.addWidget(QLabel("Ущерб:"))
        row_m1.addWidget(self.dmg_sp, stretch=1)
        row_m1.addWidget(QLabel("Приостановлено операций:"))
        row_m1.addWidget(self.susp_ops_sp, stretch=1)

        row_m2 = QHBoxLayout()
        row_m2.addWidget(QLabel("Наложен арест:"))
        row_m2.addWidget(self.seized_sp, stretch=1)
        row_m2.addWidget(QLabel("Возмещено вреда:"))
        row_m2.addWidget(self.comp_sp, stretch=1)

        df.addRow(row_m1)
        df.addRow(row_m2)
        df.addRow("Итоговое обеспечение:", self.dmg_ratio_lbl)
        v1.addWidget(dmg_group)

        self.dec_tbl = QTableWidget(0, 5)
        self.dec_tbl.setHorizontalHeaderLabels(["Дата", "Решение", "Основание (ст. УПК)", "Новый срок", "Примечание"])
        self.dec_tbl.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.dec_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v1.addWidget(QLabel("<b>История процессуальных решений по делу:</b>"))
        v1.addWidget(self.dec_tbl, stretch=1)
        self.tabs.addTab(t1, "1. Сроки и реквизиты")

        # 2. Эпизоды / КУСП
        t2 = QWidget()
        v2 = QVBoxLayout(t2)
        btn_ep = QPushButton("➕ Добавить эпизод преступления")
        btn_ep.clicked.connect(self._add_episode)
        self.ep_tbl = QTableWidget(0, 6)
        self.ep_tbl.setHorizontalHeaderLabels(["№ КУСП", "Дата КУСП", "Заявитель", "Квалификация (УК РФ)", "Тяжесть", "Срок давности"])
        self.ep_tbl.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.ep_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v2.addWidget(btn_ep, alignment=Qt.AlignLeft)
        v2.addWidget(self.ep_tbl)
        self.tabs.addTab(t2, "2. Эпизоды / КУСП")

        # 3. Участники процесса
        t3 = QWidget()
        v3 = QVBoxLayout(t3)
        b3 = QHBoxLayout()
        btn_p_add = QPushButton("➕ Добавить участника")
        btn_p_add.clicked.connect(self._add_participant)
        btn_p_ed = QPushButton("✏️ Редактировать участника")
        btn_p_ed.clicked.connect(self._edit_participant)
        b3.addWidget(btn_p_add)
        b3.addWidget(btn_p_ed)
        b3.addStretch()
        self.part_tbl = QTableWidget(0, 6)
        self.part_tbl.setHorizontalHeaderLabels(["Статус", "ФИО", "Дата рожд.", "Адрес", "Мера пресечения", "Срок меры"])
        self.part_tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.part_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.part_tbl.doubleClicked.connect(self._edit_participant)
        v3.addLayout(b3)
        v3.addWidget(self.part_tbl)
        self.tabs.addTab(t3, "3. Участники")

        # 4. Следственные осмотры
        t4 = QWidget()
        v4 = QVBoxLayout(t4)
        btn_insp = QPushButton("➕ Добавить протокол осмотра")
        btn_insp.clicked.connect(self._add_inspection)
        self.insp_tbl = QTableWidget(0, 4)
        self.insp_tbl.setHorizontalHeaderLabels(["Вид осмотра", "Дата и время", "Место проведения", "Результаты"])
        self.insp_tbl.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.insp_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v4.addWidget(btn_insp, alignment=Qt.AlignLeft)
        v4.addWidget(self.insp_tbl)
        self.tabs.addTab(t4, "4. Осмотры")

        # 5. Экспертизы и запросы
        t5 = QWidget()
        v5 = QVBoxLayout(t5)
        b5 = QHBoxLayout()
        btn_ex = QPushButton("➕ Назначить экспертизу / запрос")
        btn_ex.clicked.connect(self._add_examination)
        btn_ex_done = QPushButton("✅ Отметить получение заключения / ответа")
        btn_ex_done.clicked.connect(self._complete_examination)
        b5.addWidget(btn_ex)
        b5.addWidget(btn_ex_done)
        b5.addStretch()
        self.exam_tbl = QTableWidget(0, 6)
        self.exam_tbl.setHorizontalHeaderLabels([
            "Вид (Экспертиза / Запрос)", "Наименование", "Учреждение",
            "Дата направления", "Плановый срок ответа", "Статус"
        ])
        self.exam_tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.exam_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v5.addLayout(b5)
        v5.addWidget(self.exam_tbl)
        self.tabs.addTab(t5, "5. Экспертизы и запросы")

        # 6. Вещественные доказательства
        t6 = QWidget()
        v6 = QVBoxLayout(t6)
        btn_ev = QPushButton("➕ Приобщить вещественное доказательство")
        btn_ev.clicked.connect(self._add_evidence)
        self.ev_tbl = QTableWidget(0, 4)
        self.ev_tbl.setHorizontalHeaderLabels(["Наименование объекта", "Категория хранения", "Детали места", "Статус"])
        self.ev_tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.ev_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v6.addWidget(btn_ev, alignment=Qt.AlignLeft)
        v6.addWidget(self.ev_tbl)
        self.tabs.addTab(t6, "6. Вещдоки")

        # 7. План расследования (перед описью)
        t7 = QWidget()
        v7 = QVBoxLayout(t7)
        b7 = QHBoxLayout()
        btn_add_wp = QPushButton("➕ Добавить пункт плана")
        btn_add_wp.setObjectName("primaryBtn")
        btn_add_wp.clicked.connect(self._add_work_plan_item)

        btn_edit_wp = QPushButton("✏️ Редактировать пункт")
        btn_edit_wp.clicked.connect(self._edit_work_plan_item)

        btn_del_wp = QPushButton("🗑️ Удалить пункт")
        btn_del_wp.clicked.connect(self._delete_work_plan_item)

        btn_exp_wp = QPushButton("📄 Выгрузить план в Word (.docx)")
        btn_exp_wp.clicked.connect(self._export_work_plan_docx)

        self.plan_progress_lbl = QLabel("Выполнено: 0%")
        self.plan_progress_lbl.setStyleSheet("font-weight: bold; color: #1E3A8A;")

        for b in (btn_add_wp, btn_edit_wp, btn_del_wp, btn_exp_wp):
            b7.addWidget(b)
        b7.addStretch()
        b7.addWidget(self.plan_progress_lbl)
        v7.addLayout(b7)

        self.plan_tbl = QTableWidget(0, 4)
        self.plan_tbl.setHorizontalHeaderLabels(["Вып.", "Запланированная дата и время", "Запланированное мероприятие", "Исполнитель"])
        self.plan_tbl.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.plan_tbl.setColumnWidth(0, 52)
        self.plan_tbl.setColumnWidth(1, 175)
        self.plan_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.plan_tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.plan_tbl.itemChanged.connect(self._on_plan_check_changed)
        self.plan_tbl.doubleClicked.connect(self._edit_work_plan_item)
        v7.addWidget(self.plan_tbl)
        self.tabs.addTab(t7, "7. План расследования")

        # 8. Внутренняя опись (с Drag & Drop)
        t8 = QWidget()
        v8 = QVBoxLayout(t8)
        b8 = QHBoxLayout()
        btn_add_inv = QPushButton("➕ Добавить документ в опись")
        btn_add_inv.clicked.connect(self._add_inventory)
        btn_up_inv = QPushButton("⬆️ Выше")
        btn_up_inv.clicked.connect(lambda: self._move_inventory(-1))
        btn_dn_inv = QPushButton("⬇️ Ниже")
        btn_dn_inv.clicked.connect(lambda: self._move_inventory(1))
        btn_recalc = QPushButton("🔢 Пересчитать тома и листы")
        btn_recalc.clicked.connect(self._recalc_inventory)
        for b in (btn_add_inv, btn_up_inv, btn_dn_inv, btn_recalc):
            b8.addWidget(b)
        b8.addStretch()

        self.inv_tbl = InventoryTableWidget(0, 6)
        self.inv_tbl.setHorizontalHeaderLabels(["Том", "№ п/п", "Наименование документа", "Дата", "Листы", "Доказательство / Справка"])
        self.inv_tbl.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.inv_tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.inv_tbl.rows_reordered.connect(self._on_inventory_reordered)
        v8.addLayout(b8)
        v8.addWidget(self.inv_tbl)
        self.tabs.addTab(t8, "8. Внутренняя опись")

        # 9. Спецдокументы дела (Обложка, Опись, Хронометраж, Справки в суд)
        t9 = QWidget()
        v9 = QVBoxLayout(t9)
        b9 = QHBoxLayout()
        btn_cov = QPushButton("📕 Обложка дела")
        btn_cov.clicked.connect(self._gen_cover)
        btn_inv_doc = QPushButton("📋 Опись по томам")
        btn_inv_doc.clicked.connect(self._gen_inventory_doc)
        btn_chr = QPushButton("⏱️ Хронометраж")
        btn_chr.clicked.connect(self._gen_chronometry)
        btn_ref = QPushButton("📑 Свод доказательств и справки в суд")
        btn_ref.clicked.connect(self._gen_court_ref)
        for b in (btn_cov, btn_inv_doc, btn_chr, btn_ref):
            b9.addWidget(b)
        b9.addStretch()

        self.doc_tbl = QTableWidget(0, 4)
        self.doc_tbl.setHorizontalHeaderLabels(["Дата изменения", "Файл в папке дела", "Каталог", "Размер (байт)"])
        self.doc_tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.doc_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.doc_tbl.doubleClicked.connect(self._open_selected_file)
        v9.addLayout(b9)
        v9.addWidget(self.doc_tbl)
        self.tabs.addTab(t9, "9. Документы и спецотчёты")

        # 10. Указания руководителя / прокурора
        t10 = QWidget()
        v10 = QVBoxLayout(t10)
        b10 = QHBoxLayout()
        btn_add_ins = QPushButton("➕ Дать указание по делу")
        btn_add_ins.setObjectName("primaryBtn")
        btn_add_ins.setEnabled(self.current_user.role in ("chief", "admin"))
        btn_add_ins.clicked.connect(self._add_supervisor_instruction)
        b10.addWidget(btn_add_ins)
        b10.addStretch()

        self.instr_tbl = QTableWidget(0, 5)
        self.instr_tbl.setHorizontalHeaderLabels(["Вып.", "Срок исполнения", "Содержание указания", "Кто дал указание", "Статус"])
        self.instr_tbl.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.instr_tbl.setColumnWidth(0, 52)
        self.instr_tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.instr_tbl.itemChanged.connect(self._on_instruction_toggled)
        v10.addLayout(b10)
        v10.addWidget(self.instr_tbl)
        self.tabs.addTab(t10, "10. Указания руководителя")

        layout.addWidget(self.tabs, stretch=1)

    def _update_damage_ratio(self):
        """Пересчитывает общую сумму обеспечения и возмещения ущерба в процентах."""
        dmg = self.dmg_sp.value()
        total_sec = self.susp_ops_sp.value() + self.seized_sp.value() + self.comp_sp.value()
        pct = round((total_sec / dmg) * 100, 1) if dmg > 0 else 0.0
        self.dmg_ratio_lbl.setText(f"Обеспечено / возмещено: {total_sec:,.2f} руб. ({pct}%)".replace(",", " "))

    def _reload_all(self):
        """Загружает все данные уголовного дела во вкладки с русскоязычной локализацией статусов."""
        if not self.case:
            return
        self.session.refresh(self.case)
        self.setWindowTitle(f"Уголовное дело № {self.case.case_number}")

        status_ru = LabelsRu.case_status(self.case.status)
        form_ru = LabelsRu.investigation_form(self.case.investigation_form)
        dl_s = self.case.current_deadline.strftime("%d.%m.%Y") if self.case.current_deadline else "—"
        self.info_banner.setText(
            f"УД № {self.case.case_number} | Статус: {status_ru} | Форма: {form_ru} | Срок до: {dl_s}"
        )

        self.num_ed.setText(self.case.case_number)
        self.init_dt.setDateTime(QDateTime(self.case.initiation_datetime))
        self.place_ed.setText(self.case.initiation_place)
        self.grounds_ed.setText(self.case.initiation_grounds or "")
        idx_f = self.form_cb.findData(self.case.investigation_form)
        if idx_f >= 0:
            self.form_cb.setCurrentIndex(idx_f)
        self.urgent_chk.setChecked(bool(self.case.is_urgent_157))
        self.sum_ed.setText(self.case.short_summary)
        self.plot_ed.setPlainText(self.case.full_plot or "")

        self.dmg_sp.setValue(float(self.case.damage_amount or 0.0))
        self.susp_ops_sp.setValue(float(self.case.suspended_operations_amount or 0.0))
        self.seized_sp.setValue(float(self.case.seized_property_amount or 0.0))
        self.comp_sp.setValue(float(self.case.compensated_damage_amount or 0.0))
        self._update_damage_ratio()

        # История решений (с русскими наименованиями)
        decs = sorted([d for d in self.case.decisions if not d.is_deleted], key=lambda x: x.decision_date)
        self.dec_tbl.setRowCount(len(decs))
        for r, d in enumerate(decs):
            self.dec_tbl.setItem(r, 0, QTableWidgetItem(d.decision_date.strftime("%d.%m.%Y")))
            self.dec_tbl.setItem(r, 1, QTableWidgetItem(LabelsRu.decision_type(d.decision_type)))
            self.dec_tbl.setItem(r, 2, QTableWidgetItem(d.grounds_article or LabelsRu.suspension_clause(d.suspension_clause)))
            self.dec_tbl.setItem(r, 3, QTableWidgetItem(d.new_deadline_date.strftime("%d.%m.%Y") if d.new_deadline_date else "—"))
            self.dec_tbl.setItem(r, 4, QTableWidgetItem(d.notes or ""))

        # Эпизоды
        eps = [e for e in self.case.episodes if not e.is_deleted]
        self.ep_tbl.setRowCount(len(eps))
        for r, e in enumerate(eps):
            self.ep_tbl.setItem(r, 0, QTableWidgetItem(e.kusp_number))
            self.ep_tbl.setItem(r, 1, QTableWidgetItem(e.kusp_date.strftime("%d.%m.%Y") if e.kusp_date else "—"))
            self.ep_tbl.setItem(r, 2, QTableWidgetItem(e.applicant or "—"))
            self.ep_tbl.setItem(r, 3, QTableWidgetItem(e.uk_qualification))
            self.ep_tbl.setItem(r, 4, QTableWidgetItem(e.crime_severity or "—"))
            self.ep_tbl.setItem(r, 5, QTableWidgetItem(e.statute_of_limitations_date.strftime("%d.%m.%Y") if e.statute_of_limitations_date else "—"))

        # Участники
        parts = [p for p in self.case.participants if not p.is_deleted]
        self.part_tbl.setRowCount(len(parts))
        for r, p in enumerate(parts):
            it0 = QTableWidgetItem(LabelsRu.participant_role(p.role_type))
            it0.setData(Qt.UserRole, p.id)
            self.part_tbl.setItem(r, 0, it0)
            self.part_tbl.setItem(r, 1, QTableWidgetItem(p.full_name))
            self.part_tbl.setItem(r, 2, QTableWidgetItem(p.birth_date.strftime("%d.%m.%Y") if p.birth_date else "—"))
            self.part_tbl.setItem(r, 3, QTableWidgetItem(p.priority_address))
            self.part_tbl.setItem(r, 4, QTableWidgetItem(p.preventive_measure or "—"))
            self.part_tbl.setItem(r, 5, QTableWidgetItem(p.measure_deadline.strftime("%d.%m.%Y") if p.measure_deadline else "—"))

        # Осмотры
        insps = [i for i in self.case.inspections if not i.is_deleted]
        self.insp_tbl.setRowCount(len(insps))
        for r, i in enumerate(insps):
            self.insp_tbl.setItem(r, 0, QTableWidgetItem(i.inspection_type))
            self.insp_tbl.setItem(r, 1, QTableWidgetItem(i.inspection_datetime.strftime("%d.%m.%Y %H:%M")))
            self.insp_tbl.setItem(r, 2, QTableWidgetItem(i.location))
            self.insp_tbl.setItem(r, 3, QTableWidgetItem(i.summary or ""))

        # Экспертизы и запросы
        exams = [ex for ex in self.case.examinations if not ex.is_deleted]
        self.exam_tbl.setRowCount(len(exams))
        today_d = date.today()
        for r, ex in enumerate(exams):
            kind_ru = "Ведомственный запрос" if getattr(ex, "request_type", "examination") == "request" else "Судебная экспертиза"
            it0 = QTableWidgetItem(kind_ru)
            it0.setData(Qt.UserRole, ex.id)
            exp_s = ex.expected_date.strftime("%d.%m.%Y") if ex.expected_date else "—"
            self.exam_tbl.setItem(r, 0, it0)
            self.exam_tbl.setItem(r, 1, QTableWidgetItem(ex.exam_type))
            self.exam_tbl.setItem(r, 2, QTableWidgetItem(ex.institution or "—"))
            self.exam_tbl.setItem(r, 3, QTableWidgetItem(ex.appointment_date.strftime("%d.%m.%Y") if ex.appointment_date else "—"))
            self.exam_tbl.setItem(r, 4, QTableWidgetItem(exp_s))
            self.exam_tbl.setItem(r, 5, QTableWidgetItem(LabelsRu.exam_status(ex.status)))
            if ex.status != "completed" and ex.expected_date and ex.expected_date <= today_d:
                for c_idx in range(6):
                    self.exam_tbl.item(r, c_idx).setBackground(QBrush(QColor("#FEE2E2")))

        # Вещдоки
        evs = [ev for ev in self.case.evidence if not ev.is_deleted]
        self.ev_tbl.setRowCount(len(evs))
        for r, ev in enumerate(evs):
            self.ev_tbl.setItem(r, 0, QTableWidgetItem(ev.item_name))
            self.ev_tbl.setItem(r, 1, QTableWidgetItem(STORAGE_CATEGORY_LABELS.get(ev.storage_category, ev.storage_category)))
            self.ev_tbl.setItem(r, 2, QTableWidgetItem(ev.storage_location_detail or "—"))
            self.ev_tbl.setItem(r, 3, QTableWidgetItem(LabelsRu.evidence_status(ev.status)))

        self._reload_work_plan()
        self._reload_inventory()
        self._reload_files()
        self._reload_instructions()

    def _reload_work_plan(self):
        """Заполняет вкладку '7. План расследования' и обновляет индикатор процента выполнения."""
        plans = sorted([wp for wp in self.case.work_plans if not wp.is_deleted], key=lambda x: x.scheduled_datetime)
        total = len(plans)
        done = sum(1 for wp in plans if wp.is_completed)
        pct = round((done / total) * 100) if total > 0 else 0
        self.plan_progress_lbl.setText(f"Выполнено: {done} из {total} ({pct}%)")

        self.plan_tbl.blockSignals(True)
        self.plan_tbl.setRowCount(total)
        for r, wp in enumerate(plans):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if wp.is_completed else Qt.Unchecked)
            chk.setData(Qt.UserRole, wp.id)

            title_it = QTableWidgetItem(wp.action_title)
            if wp.is_completed:
                f = QFont()
                f.setStrikeOut(True)
                title_it.setFont(f)
                title_it.setForeground(QBrush(QColor("#64748B")))

            self.plan_tbl.setItem(r, 0, chk)
            self.plan_tbl.setItem(r, 1, QTableWidgetItem(wp.scheduled_datetime.strftime("%d.%m.%Y %H:%M")))
            self.plan_tbl.setItem(r, 2, title_it)
            self.plan_tbl.setItem(r, 3, QTableWidgetItem(wp.assignee.full_name if wp.assignee else "—"))
        self.plan_tbl.blockSignals(False)

    def _reload_inventory(self):
        """Заполняет таблицу внутренней описи томов."""
        InventoryService.recalculate_all_volumes(self.session, self.case.id)
        self.session.commit()
        items = sorted(
            [it for it in self.case.inventory_items if not it.is_deleted],
            key=lambda x: (x.volume_number, x.order_number),
        )
        self.inv_tbl.setRowCount(len(items))
        for r, it in enumerate(items):
            it_v = QTableWidgetItem(str(it.volume_number))
            it_v.setData(Qt.UserRole, it.id)
            self.inv_tbl.setItem(r, 0, it_v)
            self.inv_tbl.setItem(r, 1, QTableWidgetItem(str(it.order_number)))
            self.inv_tbl.setItem(r, 2, QTableWidgetItem(it.document_title))
            self.inv_tbl.setItem(r, 3, QTableWidgetItem(it.document_date.strftime("%d.%m.%Y") if it.document_date else "—"))
            self.inv_tbl.setItem(r, 4, QTableWidgetItem(f"{it.page_start}-{it.page_end} ({it.pages_count} л.)"))
            self.inv_tbl.setItem(r, 5, QTableWidgetItem(it.evidence_text or it.reference_text or ""))

    def _reload_files(self):
        """Сканирует папку уголовного дела на диске и выводит список сформированных файлов."""
        case_dir = SettingsService.ensure_case_tree(self.case)
        files = sorted([f for f in case_dir.rglob("*") if f.is_file()], key=lambda x: x.stat().st_mtime, reverse=True)
        self.doc_tbl.setRowCount(len(files))
        for r, f in enumerate(files):
            it_dt = QTableWidgetItem(datetime.fromtimestamp(f.stat().st_mtime).strftime("%d.%m.%Y %H:%M"))
            it_dt.setData(Qt.UserRole, str(f))
            rel_dir = f.parent.relative_to(case_dir).as_posix()
            self.doc_tbl.setItem(r, 0, it_dt)
            self.doc_tbl.setItem(r, 1, QTableWidgetItem(f.name))
            self.doc_tbl.setItem(r, 2, QTableWidgetItem("Корневая папка дела" if rel_dir == "." else rel_dir))
            self.doc_tbl.setItem(r, 3, QTableWidgetItem(str(f.stat().st_size)))

    def _reload_instructions(self):
        """Заполняет вкладку '10. Указания руководителя'."""
        instrs = sorted([x for x in self.case.instructions if not x.is_deleted], key=lambda x: x.created_at)
        self.instr_tbl.blockSignals(True)
        self.instr_tbl.setRowCount(len(instrs))
        for r, ins in enumerate(instrs):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if ins.is_completed else Qt.Unchecked)
            chk.setData(Qt.UserRole, ins.id)
            self.instr_tbl.setItem(r, 0, chk)
            self.instr_tbl.setItem(r, 1, QTableWidgetItem(ins.due_date.strftime("%d.%m.%Y") if ins.due_date else "—"))
            self.instr_tbl.setItem(r, 2, QTableWidgetItem(ins.instruction_text))
            self.instr_tbl.setItem(r, 3, QTableWidgetItem(ins.author.full_name if ins.author else "Руководитель"))
            self.instr_tbl.setItem(r, 4, QTableWidgetItem("Исполнено" if ins.is_completed else "На контроле"))
        self.instr_tbl.blockSignals(False)

    def _save_case(self):
        """Создаёт новое уголовное дело или сохраняет изменения в существующем деле (включая суммы ущерба)."""
        num = self.num_ed.text().strip()
        summary = self.sum_ed.text().strip()
        if not num or not summary:
            QMessageBox.warning(self, "Проверка", "Укажите номер уголовного дела и краткую фабулу.")
            return

        payload = {
            "case_number": num,
            "initiation_datetime": self.init_dt.dateTime().toPyDateTime(),
            "initiation_place": self.place_ed.text().strip() or "г. Владивосток",
            "initiation_grounds": self.grounds_ed.text().strip(),
            "investigation_form": self.form_cb.currentData(),
            "is_urgent_157": self.urgent_chk.isChecked(),
            "short_summary": summary,
            "full_plot": self.plot_ed.toPlainText().strip(),
            "damage_amount": self.dmg_sp.value(),
            "suspended_operations_amount": self.susp_ops_sp.value(),
            "seized_property_amount": self.seized_sp.value(),
            "compensated_damage_amount": self.comp_sp.value(),
        }

        if self.case is None:
            from sours.ui.episode_dialog import EpisodeDialog
            ep_dlg = EpisodeDialog(self.current_user, parent=self)
            if ep_dlg.exec_() != QDialog.Accepted or not ep_dlg.result_data:
                return
            self.case = CaseService.create_new_case(self.session, payload, ep_dlg.result_data, self.current_user)
        else:
            CaseService.save_case(self.session, self.case, payload, self.current_user.employee_id)

        self._reload_all()
        QMessageBox.information(self, "Сохранено", f"Данные уголовного дела № {self.case.case_number} сохранены.")

    def _require_saved_case(self) -> bool:
        """Проверяет, что уголовное дело предварительно сохранено в базе данных."""
        if self.case is None:
            QMessageBox.warning(self, "Внимание", "Сначала сохраните карточку уголовного дела.")
            return False
        return True

    def _add_episode(self):
        """Открывает диалог добавления нового эпизода преступной деятельности."""
        if not self._require_saved_case():
            return
        from sours.ui.episode_dialog import EpisodeDialog
        dlg = EpisodeDialog(self.current_user, parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            CaseService.add_episode(self.session, self.case, dlg.result_data, self.current_user.employee_id)
            self._reload_all()

    def _add_participant(self):
        """Добавляет нового участника процесса и автоматически пополняет план расследования."""
        if not self._require_saved_case():
            return
        from sours.ui.participant_dialog import ParticipantDialog
        dlg = ParticipantDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            new_p = ParticipantAndEvidenceService.save_participant(
                self.session, None, dlg.result_data, self.current_user.employee_id, case_id=self.case.id
            )
            CaseService.sync_work_plan_for_participant(self.session, self.case, new_p, self.current_user.employee_id)
            self._reload_all()

    def _edit_participant(self):
        """Открывает карточку выбранного участника для редактирования."""
        row = self.part_tbl.currentRow()
        if row < 0 or not self._require_saved_case():
            return
        pid = self.part_tbl.item(row, 0).data(Qt.UserRole)
        from sours.models.participant import Participant
        part = self.session.query(Participant).filter(Participant.id == pid).first()
        if part:
            from sours.ui.participant_dialog import ParticipantDialog
            dlg = ParticipantDialog(participant=part, parent=self)
            if dlg.exec_() == QDialog.Accepted and dlg.result_data:
                ParticipantAndEvidenceService.save_participant(
                    self.session, part, dlg.result_data, self.current_user.employee_id, case_id=self.case.id
                )
                self._reload_all()

    def _add_inspection(self):
        """Открывает диалог регистрации следственного осмотра."""
        if not self._require_saved_case():
            return
        from sours.ui.inspection_dialog import InspectionDialog
        dlg = InspectionDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.add_inspection(
                self.session, dlg.result_data, self.current_user.employee_id, case_id=self.case.id
            )
            self._reload_all()

    def _add_examination(self):
        """Открывает диалог назначения судебной экспертизы или ведомственного запроса."""
        if not self._require_saved_case():
            return
        from sours.ui.examination_dialog import ExaminationDialog
        dlg = ExaminationDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.add_examination(
                self.session, dlg.result_data, self.current_user.employee_id, case_id=self.case.id
            )
            self._reload_all()

    def _complete_examination(self):
        """Отмечает поступление заключения эксперта или ответа на запрос."""
        row = self.exam_tbl.currentRow()
        if row < 0 or not self._require_saved_case():
            return
        ex_id = self.exam_tbl.item(row, 0).data(Qt.UserRole)
        from sours.models.examination import Examination
        ex = self.session.query(Examination).filter(Examination.id == ex_id).first()
        if ex:
            ex.status = "completed"
            ex.conclusion_date = date.today()
            AuditLogger.log_update(self.session, ex, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_all()

    def _add_evidence(self):
        """Открывает диалог приобщения вещественного доказательства."""
        if not self._require_saved_case():
            return
        from sours.ui.evidence_registry_window import EvidenceItemDialog
        dlg = EvidenceItemDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.save_evidence(
                self.session, None, dlg.result_data, self.current_user.employee_id, case_id=self.case.id
            )
            self._reload_all()

    def _add_decision(self):
        """Открывает диалог вынесения процессуального решения по сроку или ст. 208 УПК РФ."""
        if not self._require_saved_case():
            return
        from sours.ui.decision_dialog import DecisionDialog
        dlg = DecisionDialog(self.case, parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            CaseService.add_decision(self.session, self.case, dlg.result_data, self.current_user.employee_id)
            self._reload_all()

    def _join_case(self):
        """Соединяет текущее уголовное дело с другим делом в одно производство по ст. 153 УПК РФ."""
        if not self._require_saved_case():
            return
        others = self.session.query(CriminalCase).filter(
            CriminalCase.is_deleted.is_(False),
            CriminalCase.status == "in_progress",
            CriminalCase.id != self.case.id,
        ).all()
        if not others:
            QMessageBox.information(self, "Соединение дел", "Нет других активных уголовных дел в производстве.")
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("Соединение уголовных дел (ст. 153 УПК РФ)")
        f = QFormLayout(dlg)
        cb = QComboBox()
        for o in others:
            cb.addItem(f"УД № {o.case_number} — {o.short_summary[:40]}", o.id)
        ok_b = QPushButton("🔗 Соединить с текущим делом")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Присоединяемое дело:", cb)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted:
            target = next((x for x in others if x.id == cb.currentData()), None)
            if target:
                CaseService.join_cases(self.session, self.case, target, date.today(), self.current_user.employee_id)
                self._reload_all()

    def _on_plan_check_changed(self, item: QTableWidgetItem):
        """Фиксирует отметку выполнения пункта плана расследования."""
        if item.column() != 0:
            return
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == item.data(Qt.UserRole)).first()
        if wp:
            wp.is_completed = (item.checkState() == Qt.Checked)
            AuditLogger.log_update(self.session, wp, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_work_plan()

    def _open_work_plan_dialog(self, wp=None):
        """Открывает диалог создания или редактирования пункта плана расследования."""
        if not self._require_saved_case():
            return
        from sours.models.employee import Employee
        dlg = QDialog(self)
        dlg.setWindowTitle("Редактирование пункта плана" if wp else "Новый пункт плана расследования")
        dlg.resize(540, 250)
        f = QFormLayout(dlg)

        title_ed = QLineEdit(wp.action_title if wp else "")
        dt_ed = QDateTimeEdit(QDateTime(wp.scheduled_datetime) if wp else QDateTime.currentDateTime())
        dt_ed.setCalendarPopup(True)

        emp_cb = QComboBox()
        for e in self.session.query(Employee).filter(Employee.is_deleted.is_(False)).all():
            emp_cb.addItem(f"{e.full_name} ({e.position})", e.id)
        target_eid = wp.assignee_id if wp else (self.case.lead_investigator_id or self.current_user.employee_id)
        if target_eid:
            idx = emp_cb.findData(target_eid)
            if idx >= 0:
                emp_cb.setCurrentIndex(idx)

        done_chk = QCheckBox("Мероприятие выполнено")
        done_chk.setChecked(bool(wp.is_completed) if wp else False)
        ok_b = QPushButton("💾 Сохранить")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Мероприятие *:", title_ed)
        f.addRow("Срок исполнения:", dt_ed)
        f.addRow("Ответственный:", emp_cb)
        f.addRow("", done_chk)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and title_ed.text().strip():
            if wp is None:
                wp = WorkPlan(
                    case_id=self.case.id,
                    action_title=title_ed.text().strip(),
                    scheduled_datetime=dt_ed.dateTime().toPyDateTime(),
                    duration_minutes=60,
                    assignee_id=emp_cb.currentData(),
                    is_completed=done_chk.isChecked(),
                )
                self.session.add(wp)
                self.session.flush()
                AuditLogger.log_create(self.session, wp, self.current_user.employee_id, self.case.id)
            else:
                wp.action_title = title_ed.text().strip()
                wp.scheduled_datetime = dt_ed.dateTime().toPyDateTime()
                wp.assignee_id = emp_cb.currentData()
                wp.is_completed = done_chk.isChecked()
                AuditLogger.log_update(self.session, wp, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_work_plan()

    def _add_work_plan_item(self):
        self._open_work_plan_dialog(None)

    def _edit_work_plan_item(self):
        row = self.plan_tbl.currentRow()
        if row >= 0:
            wp = self.session.query(WorkPlan).filter(WorkPlan.id == self.plan_tbl.item(row, 0).data(Qt.UserRole)).first()
            if wp:
                self._open_work_plan_dialog(wp)

    def _delete_work_plan_item(self):
        row = self.plan_tbl.currentRow()
        if row >= 0:
            wp = self.session.query(WorkPlan).filter(WorkPlan.id == self.plan_tbl.item(row, 0).data(Qt.UserRole)).first()
            if wp:
                AuditLogger.soft_delete(self.session, wp, self.current_user.employee_id, self.case.id)
                self.session.commit()
                self._reload_work_plan()

    def _export_work_plan_docx(self):
        """Выгружает план расследования по делу в документ Word (.docx)."""
        if not self._require_saved_case():
            return
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        doc = Document()
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(f"ПЛАН РАССЛЕДОВАНИЯ\nпо уголовному делу № {self.case.case_number}").bold = True

        tbl = doc.add_table(rows=1, cols=4)
        tbl.style = "Table Grid"
        for i, h in enumerate(["№ п/п", "Срок", "Запланированное мероприятие", "Статус"]):
            tbl.rows[0].cells[i].paragraphs[0].add_run(h).bold = True

        plans = sorted([x for x in self.case.work_plans if not x.is_deleted], key=lambda x: x.scheduled_datetime)
        for idx, wp in enumerate(plans, 1):
            c = tbl.add_row().cells
            c[0].text = str(idx)
            c[1].text = wp.scheduled_datetime.strftime("%d.%m.%Y")
            c[2].text = wp.action_title
            c[3].text = "Выполнено" if wp.is_completed else "В работе"

        SettingsService.apply_to_docx(doc, is_table_doc=True)
        out_p = SettingsService.ensure_case_tree(self.case) / f"План_расследования_{SettingsService.sanitize_folder_name(self.case.case_number)}.docx"
        doc.save(str(out_p))
        QMessageBox.information(self, "План выгружен", f"Файл сохранён:\n{out_p}")

    def _add_inventory(self):
        """Открывает диалог добавления нового документа во внутреннюю опись дела."""
        if not self._require_saved_case():
            return
        from sours.ui.inventory_dialog import InventoryItemDialog
        dlg = InventoryItemDialog(self.session, self.case, self.current_user.employee_id, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            self._reload_inventory()

    def _on_inventory_reordered(self, ordered_ids: list):
        """Применяет новый визуальный порядок строк описи после перетаскивания и пересчитывает тома."""
        InventoryService.apply_visual_order(self.session, self.case.id, ordered_ids)
        self.session.commit()
        self._reload_inventory()

    def _move_inventory(self, delta: int):
        """Сдвигает выбранную строку внутренней описи выше (-1) или ниже (+1)."""
        row = self.inv_tbl.currentRow()
        if row < 0:
            return
        target_row = row + delta
        if target_row < 0 or target_row >= self.inv_tbl.rowCount():
            return
        ids = [self.inv_tbl.item(r, 0).data(Qt.UserRole) for r in range(self.inv_tbl.rowCount())]
        ids[row], ids[target_row] = ids[target_row], ids[row]
        self._on_inventory_reordered(ids)
        self.inv_tbl.selectRow(target_row)

    def _recalc_inventory(self):
        """Выполняет принудительный пересчёт томов и номеров листов внутренней описи."""
        if self._require_saved_case():
            self._reload_inventory()

    def _add_supervisor_instruction(self):
        """Открывает диалог постановки указания руководителя / прокурора с автодобавлением в план дела."""
        if not self._require_saved_case():
            return
        from PyQt5.QtWidgets import QDateEdit
        from PyQt5.QtCore import QDate

        dlg = QDialog(self)
        dlg.setWindowTitle("Новое указание руководителя по делу")
        dlg.resize(520, 220)
        f = QFormLayout(dlg)

        txt_ed = QTextEdit()
        due_ed = QDateEdit(QDate.currentDate().addDays(5))
        due_ed.setCalendarPopup(True)
        ok_b = QPushButton("💾 Поставить на контроль")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)

        f.addRow("Текст указания *:", txt_ed)
        f.addRow("Срок исполнения:", due_ed)
        f.addRow("", ok_b)

        if dlg.exec_() == QDialog.Accepted and txt_ed.toPlainText().strip():
            qd = due_ed.date()
            CaseService.add_supervisor_instruction(
                self.session,
                self.case,
                txt_ed.toPlainText().strip(),
                date(qd.year(), qd.month(), qd.day()),
                self.current_user.employee_id,
            )
            self._reload_all()

    def _on_instruction_toggled(self, item: QTableWidgetItem):
        """Синхронизирует отметку выполнения указания руководителя и связанного пункта плана."""
        if item.column() != 0:
            return
        ins = self.session.query(SupervisorInstruction).filter(
            SupervisorInstruction.id == item.data(Qt.UserRole)
        ).first()
        if ins:
            ins.is_completed = (item.checkState() == Qt.Checked)
            if ins.work_plan_id:
                wp = self.session.query(WorkPlan).filter(WorkPlan.id == ins.work_plan_id).first()
                if wp:
                    wp.is_completed = ins.is_completed
            AuditLogger.log_update(self.session, ins, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_instructions()
            self._reload_work_plan()

    def _open_doc_gen(self):
        """Открывает окно индивидуальной генерации процессуального документа .docx."""
        if self._require_saved_case():
            from sours.ui.generator_window import DocumentGeneratorWindow
            DocumentGeneratorWindow(self.case, self.current_user, parent=self).exec_()
            self._reload_files()

    def _open_batch_gen(self):
        """Открывает окно пакетной генерации документов по 31 каталогу дела."""
        if self._require_saved_case():
            from sours.ui.batch_generator_window import BatchDocumentGeneratorWindow
            BatchDocumentGeneratorWindow(self.case, self.current_user, parent=self).exec_()
            self._reload_files()

    def _open_char_requests(self):
        """Открывает диалог пакетного формирования запросов характеризующего материала."""
        if self._require_saved_case():
            from sours.ui.character_request_dialog import CharacterRequestDialog
            CharacterRequestDialog(self.case, self.current_user, parent=self).exec_()
            self._reload_files()

    def _gen_cover(self):
        """Формирует титульный лист (Обложку) уголовного дела."""
        if self._require_saved_case():
            out = CaseSpecialDocsService.generate_cover_docx(self.session, self.case)
            self._reload_files()
            QMessageBox.information(self, "Обложка дела", f"Сформирована:\n{out}")

    def _gen_inventory_doc(self):
        """Формирует печатную форму внутренней описи документов по томам."""
        if self._require_saved_case():
            out = CaseSpecialDocsService.generate_inventory_docx(self.session, self.case)
            self._reload_files()
            QMessageBox.information(self, "Внутренняя опись", f"Сформирована:\n{out}")

    def _gen_chronometry(self):
        """Формирует сводный хронометраж следственных действий по делу."""
        if self._require_saved_case():
            out = CaseSpecialDocsService.generate_chronometry_docx(self.session, self.case)
            self._reload_files()
            QMessageBox.information(self, "Хронометраж", f"Сформирован:\n{out}")

    def _gen_court_ref(self):
        """Формирует свод доказательств и справку по делу для направления в суд."""
        if self._require_saved_case():
            out = ReportService.generate_court_references_docx(self.session, self.case)
            self._reload_files()
            QMessageBox.information(self, "Свод доказательств и справки", f"Сформирован:\n{out}")

    def _open_selected_file(self):
        """Открывает выбранный файл из папки дела в программе по умолчанию ОС."""
        row = self.doc_tbl.currentRow()
        if row >= 0:
            fpath = self.doc_tbl.item(row, 0).data(Qt.UserRole)
            if fpath and os.path.exists(fpath):
                if platform.system().lower().startswith("win"):
                    os.startfile(fpath)
                else:
                    subprocess.Popen(["xdg-open", fpath])
