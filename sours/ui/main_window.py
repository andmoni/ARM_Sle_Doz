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
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QComboBox, QCheckBox, QLineEdit, QSplitter, QDialog, QMessageBox
)
from PyQt5.QtGui import QColor, QBrush
from PyQt5.QtCore import Qt, QTimer

from sours.core.app_config import AppConfig
from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.services.case_service import CaseService
from sours.services.material_service import MaterialService
from sours.services.deadline_calculator import DeadlineCalculator
from sours.services.update_service import UpdateService
from sours.ui.daily_planner_widget import DailyPlannerWidget

class MainWindow(QMainWindow):
    """Главное окно АРМ Следователя (Дознавателя) с вертикальным разделителем и ежедневным планировщиком."""

    def __init__(self, current_user: User, offline_mode: bool = True, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.offline_mode = offline_mode
        self.relogin_requested = False
        self.session = DatabaseManager.instance().get_session()

        emp = current_user.employee
        fio = emp.full_name if emp else current_user.login
        role_ru = LabelsRu.user_role(current_user.role)
        mode_str = "Автономный режим (SQLite)" if offline_mode else "Сетевой режим (PostgreSQL)"
        self.setWindowTitle(
            f"{AppConfig.APP_TITLE} v{AppConfig.APP_VERSION} — {fio} ({role_ru}) | {mode_str}"
        )
        self.resize(1380, 780)

        self._init_menus()
        self._init_ui()
        self._refresh_all()

        QTimer.singleShot(450, self._check_login_deadline_warnings)
        if not offline_mode and SettingsService.load().get("auto_check_updates", True):
            QTimer.singleShot(1200, self._silent_check_updates)

    def _init_menus(self):
        """Формирует верхнее главное меню приложения (Файл, Инструменты, Помощь)."""
        mb = self.menuBar()

        m_file = mb.addMenu("Файл")
        act_upd = m_file.addAction("🔄 Проверить обновления программы")
        act_upd.triggered.connect(self._open_updates)
        act_relogin = m_file.addAction("🔒 Заблокировать экран / Сменить пользователя")
        act_relogin.triggered.connect(self._relogin)
        m_file.addSeparator()
        act_exit = m_file.addAction("🚪 Выход")
        act_exit.triggered.connect(self.close)

        m_tools = mb.addMenu("Инструменты")
        act_conv = m_tools.addAction("🗣️ Конвертер показаний (1-е лицо → 3-е лицо)")
        act_conv.triggered.connect(self._open_converter)
        act_bkp = m_tools.addAction("🛡️ Резервное копирование БД (.armbak)")
        act_bkp.triggered.connect(self._open_backup)
        act_aud = m_tools.addAction("📜 Журнал аудита безопасности")
        act_aud.setEnabled(self.current_user.role in ("chief", "admin"))
        act_aud.triggered.connect(self._open_audit)

        m_help = mb.addMenu("Помощь")
        act_man = m_help.addAction("📖 О программе и руководство пользователя")
        act_man.triggered.connect(lambda: self._open_help(0))
        act_fb = m_help.addAction("📧 Связь с разработчиком (andmoni@yandex.ru)")
        act_fb.triggered.connect(lambda: self._open_help(1))

    def _init_ui(self):
        """Создаёт панель быстрого доступа, вертикальный сплиттер, реестры УД/КУСП и правый планировщик."""
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        top_bar = QHBoxLayout()
        btn_new_case = QPushButton("➕ Возбудить УД")
        btn_new_case.setObjectName("primaryBtn")
        btn_new_case.clicked.connect(self._create_new_case)

        btn_new_kusp = QPushButton("📋 Новый материал КУСП")
        btn_new_kusp.setObjectName("successBtn")
        btn_new_kusp.clicked.connect(self._create_new_material)

        btn_gsearch = QPushButton("🔍 Сквозной поиск")
        btn_gsearch.clicked.connect(self._open_global_search)

        btn_custody = QPushButton("⏳ Контроль стражи")
        btn_custody.clicked.connect(self._open_custody)

        btn_evidence = QPushButton("📦 Вещдоки")
        btn_evidence.clicked.connect(self._open_evidence_registry)

        btn_stats = QPushButton("📊 Отчётная доска")
        btn_stats.clicked.connect(self._open_stats_board)

        btn_higher = QPushButton("📡 Вышестоящий орган")
        btn_higher.setVisible(self.current_user.role in ("chief", "admin"))
        btn_higher.clicked.connect(self._open_higher_agency)

        btn_lib = QPushButton("📚 Библиотека")
        btn_lib.clicked.connect(self._open_legal_library)

        btn_dirs = QPushButton("🏛️ Справочники")
        btn_dirs.clicked.connect(self._open_directories)

        btn_settings = QPushButton("⚙️ Настройки")
        btn_settings.clicked.connect(self._open_settings)

        for b in (
            btn_new_case, btn_new_kusp, btn_gsearch, btn_custody, btn_evidence,
            btn_stats, btn_higher, btn_lib, btn_dirs, btn_settings
        ):
            top_bar.addWidget(b)
        main_layout.addLayout(top_bar)
        self.main_splitter = QSplitter(Qt.Horizontal)
        self.main_splitter.setHandleWidth(4)
        self.main_splitter.setStyleSheet("QSplitter::handle { background-color: #94A3B8; }")

        left_container = QWidget()
        left_hbox = QHBoxLayout(left_container)
        left_hbox.setContentsMargins(0, 0, 0, 0)
        left_hbox.setSpacing(2)

        self.tabs = QTabWidget()

        # Вкладка 1: Уголовные дела
        tab_cases = QWidget()
        v1 = QVBoxLayout(tab_cases)
        f1_bar = QHBoxLayout()

        self.case_status_cb = QComboBox()
        self.case_status_cb.addItem("В производстве", "in_progress")
        self.case_status_cb.addItem("Приостановлены по п. 1 ч. 1 ст. 208 УПК", "suspended_1")
        self.case_status_cb.addItem("Приостановлены по п. 2 ч. 1 ст. 208 УПК", "suspended_2")
        self.case_status_cb.addItem("Приостановлены по п. 3 ч. 1 ст. 208 УПК", "suspended_3")
        self.case_status_cb.addItem("Приостановлены по п. 3.1 ч. 1 ст. 208 УПК", "suspended_3.1")
        self.case_status_cb.addItem("Приостановлены по п. 4 ч. 1 ст. 208 УПК", "suspended_4")
        self.case_status_cb.addItem("⏰ Истекает срок давности в ближайшие 2 месяца", "statute_2m")
        self.case_status_cb.addItem("Окончены / направлены в суд", "completed")
        self.case_status_cb.addItem("Соединены (ст. 153 УПК)", "joined")
        self.case_status_cb.addItem("Переданы по подследственности", "transferred")
        self.case_status_cb.addItem("Все дела", "all")
        self.case_status_cb.currentIndexChanged.connect(self._refresh_cases)

        self.case_all_dept_chk = QCheckBox("Показать дела всего отдела")
        self.case_all_dept_chk.setChecked(self.current_user.role in ("chief", "admin"))
        self.case_all_dept_chk.stateChanged.connect(self._refresh_cases)

        self.case_search_edit = QLineEdit()
        self.case_search_edit.setPlaceholderText("Поиск по № УД, статье УК, ФИО участника или фабуле...")
        self.case_search_edit.textChanged.connect(self._refresh_cases)

        f1_bar.addWidget(QLabel("Статус:"))
        f1_bar.addWidget(self.case_status_cb)
        f1_bar.addWidget(self.case_all_dept_chk)
        f1_bar.addWidget(self.case_search_edit, stretch=1)
        v1.addLayout(f1_bar)

        self.cases_table = QTableWidget(0, 6)
        self.cases_table.setHorizontalHeaderLabels([
            "№ Уголовного дела", "Дата ВУД", "Квалификация (УК РФ)",
            "Краткая фабула", "В производстве", "Срок расследования"
        ])
        self.cases_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.cases_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.cases_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.cases_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.cases_table.doubleClicked.connect(self._open_selected_case)
        v1.addWidget(self.cases_table)
        self.tabs.addTab(tab_cases, "📁 Уголовные дела")

        # Вкладка 2: Материалы проверки КУСП
        tab_mat = QWidget()
        v2 = QVBoxLayout(tab_mat)
        f2_bar = QHBoxLayout()

        self.mat_status_cb = QComboBox()
        self.mat_status_cb.addItem("На проверке (3 / 10 / 30 сут.)", "in_check_all")
        self.mat_status_cb.addItem("Возбуждено УД", "case_initiated")
        self.mat_status_cb.addItem("Отказано в ВУД", "refused")
        self.mat_status_cb.addItem("Передано по подследственности", "transferred")
        self.mat_status_cb.addItem("Все материалы КУСП", "all")
        self.mat_status_cb.currentIndexChanged.connect(self._refresh_materials)

        self.mat_search_edit = QLineEdit()
        self.mat_search_edit.setPlaceholderText("Поиск по № КУСП, заявителю, статье УК или фабуле...")
        self.mat_search_edit.textChanged.connect(self._refresh_materials)

        f2_bar.addWidget(QLabel("Статус проверки:"))
        f2_bar.addWidget(self.mat_status_cb)
        f2_bar.addWidget(self.mat_search_edit, stretch=1)
        v2.addLayout(f2_bar)

        self.materials_table = QTableWidget(0, 6)
        self.materials_table.setHorizontalHeaderLabels([
            "№ КУСП", "Дата регистрации", "Заявитель",
            "Квалификация", "Исполнитель", "Срок проверки (ст. 144 УПК)"
        ])
        self.materials_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.materials_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.materials_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.materials_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.materials_table.doubleClicked.connect(self._open_selected_material)
        v2.addWidget(self.materials_table)
        self.tabs.addTab(tab_mat, "📋 Материалы проверки (КУСП)")

        # Вертикальная кнопка сворачивания/разворачивания на границе левой панели
        self.btn_toggle_planner = QPushButton("▶\nП\nЛ\nА\nН")
        self.btn_toggle_planner.setFixedWidth(24)
        self.btn_toggle_planner.setToolTip("Свернуть / развернуть панель ежедневного планирования")
        self.btn_toggle_planner.setStyleSheet(
            "QPushButton { background-color: #E2E8F0; color: #1E3A8A; border: 1px solid #94A3B8; "
            "border-radius: 4px; font-weight: bold; font-size: 11px; padding: 4px 1px; }"
            "QPushButton:hover { background-color: #CBD5E1; }"
        )
        self.btn_toggle_planner.clicked.connect(self._toggle_right_planner)

        left_hbox.addWidget(self.tabs, stretch=1)
        left_hbox.addWidget(self.btn_toggle_planner)

        # Правая панель: почасовой ежедневный планировщик
        self.daily_planner = DailyPlannerWidget(self.session, self.current_user, parent=self)
        self.daily_planner.plan_changed.connect(self._refresh_all)
        self._last_planner_width = 430

        self.main_splitter.addWidget(left_container)
        self.main_splitter.addWidget(self.daily_planner)
        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setSizes([930, 430])

        main_layout.addWidget(self.main_splitter, stretch=1)

    def _toggle_right_planner(self):
        """Сворачивает или разворачивает вправо виджет ежедневного планирования."""
        if self.daily_planner.isVisible():
            sizes = self.main_splitter.sizes()
            if len(sizes) > 1 and sizes[1] > 50:
                self._last_planner_width = sizes[1]
            self.daily_planner.hide()
            self.btn_toggle_planner.setText("◀\nП\nЛ\nА\nН")
        else:
            self.daily_planner.show()
            total_w = max(800, self.main_splitter.width())
            right_w = min(self._last_planner_width, total_w // 2)
            self.main_splitter.setSizes([total_w - right_w, right_w])
            self.btn_toggle_planner.setText("▶\nП\nЛ\nА\nН")

    def _refresh_all(self):
        """Обновляет таблицы уголовных дел, материалов КУСП и ежедневный планировщик."""
        self._refresh_cases()
        self._refresh_materials()
        if hasattr(self, "daily_planner"):
            self.daily_planner.refresh_plan()

    @staticmethod
    def _apply_row_color(table: QTableWidget, row: int, color_code: str):
        """Применяет мягкую цветовую подсветку строки по индикатору срока."""
        palette = {"red": "#FEE2E2", "yellow": "#FEF3C7", "green": "#DCFCE7"}
        hex_col = palette.get(color_code)
        if not hex_col:
            return
        brush = QBrush(QColor(hex_col))
        for col in range(table.columnCount()):
            it = table.item(row, col)
            if it:
                it.setBackground(brush)

    def _refresh_cases(self):
        """Заполняет таблицу уголовных дел с русскоязычными статусами и индикаторами сроков."""
        cases = CaseService.get_filtered_cases(
            self.session,
            self.current_user,
            show_all_department=self.case_all_dept_chk.isChecked(),
            status_filter=self.case_status_cb.currentData(),
            search_text=self.case_search_edit.text(),
        )
        self.cases_table.setRowCount(len(cases))
        for r, c in enumerate(cases):
            it_num = QTableWidgetItem(c.case_number)
            it_num.setData(Qt.UserRole, c.id)
            eps = [e.uk_qualification for e in c.episodes if not e.is_deleted]
            qual = ", ".join(dict.fromkeys(eps)) or "—"
            inv = c.lead_investigator.full_name if c.lead_investigator else "—"

            if c.status == "in_progress":
                dl_text, color = DeadlineCalculator.get_deadline_indicator(c.current_deadline)
            else:
                dl_text, color = LabelsRu.case_status(c.status), "gray"

            self.cases_table.setItem(r, 0, it_num)
            self.cases_table.setItem(r, 1, QTableWidgetItem(c.initiation_datetime.strftime("%d.%m.%Y")))
            self.cases_table.setItem(r, 2, QTableWidgetItem(qual))
            self.cases_table.setItem(r, 3, QTableWidgetItem(c.short_summary or ""))
            self.cases_table.setItem(r, 4, QTableWidgetItem(inv))
            self.cases_table.setItem(r, 5, QTableWidgetItem(dl_text))
            self._apply_row_color(self.cases_table, r, color)

    def _refresh_materials(self):
        """Заполняет таблицу материалов проверки КУСП."""
        mats = MaterialService.get_filtered_materials(
            self.session,
            self.current_user,
            show_all_department=self.case_all_dept_chk.isChecked(),
            status_filter=self.mat_status_cb.currentData(),
            search_text=self.mat_search_edit.text(),
        )
        self.materials_table.setRowCount(len(mats))
        for r, m in enumerate(mats):
            it_num = QTableWidgetItem(m.kusp_number)
            it_num.setData(Qt.UserRole, m.id)
            exec_name = m.assignee.full_name if m.assignee else "—"
            if m.status in ("in_check", "extended_10", "extended_30"):
                dl_text, color = DeadlineCalculator.get_deadline_indicator(m.check_deadline)
            else:
                dl_text, color = LabelsRu.material_status(m.status), "gray"

            self.materials_table.setItem(r, 0, it_num)
            self.materials_table.setItem(r, 1, QTableWidgetItem(m.kusp_datetime.strftime("%d.%m.%Y %H:%M")))
            self.materials_table.setItem(r, 2, QTableWidgetItem(m.applicant or "—"))
            self.materials_table.setItem(r, 3, QTableWidgetItem(m.uk_qualification))
            self.materials_table.setItem(r, 4, QTableWidgetItem(exec_name))
            self.materials_table.setItem(r, 5, QTableWidgetItem(dl_text))
            self._apply_row_color(self.materials_table, r, color)

    def _check_login_deadline_warnings(self):
        """Проверяет предстоящие процессуальные сроки при входе и выводит сводное окно предупреждений."""
        warnings = DeadlineCalculator.collect_login_warnings(self.session, self.current_user)
        if not warnings:
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("⚠️ Контроль предстоящих процессуальных сроков при входе")
        dlg.resize(1040, 440)
        vl = QVBoxLayout(dlg)

        hdr = QLabel(f"<b>Обнаружены дела с приближающимся сроком расследования ({len(warnings)}):</b>")
        hdr.setStyleSheet("background-color: #FEF3C7; color: #92400E; padding: 10px; border-radius: 6px;")
        vl.addWidget(hdr)

        tbl = QTableWidget(len(warnings), 4)
        tbl.setHorizontalHeaderLabels([
            "№ уголовного дела", "Срок до (ост. дн.)", "Категория дела", "Суть предупреждения"
        ])
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        tbl.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tbl.setSelectionBehavior(QAbstractItemView.SelectRows)

        for r, w in enumerate(warnings):
            it0 = QTableWidgetItem(w["case_number"])
            it0.setData(Qt.UserRole, w["case_id"])
            tbl.setItem(r, 0, it0)
            tbl.setItem(r, 1, QTableWidgetItem(f"{w['deadline']} ({w['days_left']} дн.)"))
            tbl.setItem(r, 2, QTableWidgetItem(w["category"]))
            tbl.setItem(r, 3, QTableWidgetItem(w["message"]))

        def _open_w():
            rr = tbl.currentRow()
            if rr >= 0:
                cid = tbl.item(rr, 0).data(Qt.UserRole)
                from sours.ui.case_card_window import CaseCardWindow
                CaseCardWindow(cid, self.current_user, parent=dlg).exec_()
                self._refresh_all()

        tbl.doubleClicked.connect(_open_w)
        vl.addWidget(tbl, stretch=1)
        ok_b = QPushButton("Ознакомлен")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)
        vl.addWidget(ok_b, alignment=Qt.AlignRight)
        dlg.exec_()

    def _open_global_search(self):
        """Открывает окно сквозного поиска по всем УД, архиву, материалам КУСП, участникам и вещдокам."""
        dlg = QDialog(self)
        dlg.setWindowTitle("🔍 Сквозной поиск по отделу, архиву, КУСП и вещественным доказательствам")
        dlg.resize(980, 500)
        vl = QVBoxLayout(dlg)

        q_ed = QLineEdit()
        q_ed.setPlaceholderText("Введите ФИО, номер телефона, серию паспорта, IMEI/приметы вещдока или фабулу...")
        vl.addWidget(q_ed)

        tbl = QTableWidget(0, 4)
        tbl.setHorizontalHeaderLabels(["Объект (УД / КУСП)", "Текущий статус", "Где найдено совпадение", "Фабула"])
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        tbl.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        vl.addWidget(tbl, stretch=1)

        def _do_search():
            hits = CaseService.global_search(self.session, q_ed.text())
            tbl.setRowCount(len(hits))
            for r, h in enumerate(hits):
                it0 = QTableWidgetItem(h["number"])
                it0.setData(Qt.UserRole, (h["kind"], h["id"]))
                st_ru = LabelsRu.case_status(h["status"]) if h["kind"] == "case" else LabelsRu.material_status(h["status"])
                tbl.setItem(r, 0, it0)
                tbl.setItem(r, 1, QTableWidgetItem(st_ru))
                tbl.setItem(r, 2, QTableWidgetItem(h["match_details"]))
                tbl.setItem(r, 3, QTableWidgetItem(h["summary"]))

        def _open_hit():
            rr = tbl.currentRow()
            if rr < 0:
                return
            kind, obj_id = tbl.item(rr, 0).data(Qt.UserRole)
            if kind == "case":
                from sours.ui.case_card_window import CaseCardWindow
                CaseCardWindow(obj_id, self.current_user, parent=dlg).exec_()
            else:
                from sours.ui.material_card_window import MaterialCardWindow
                MaterialCardWindow(obj_id, self.current_user, parent=dlg).exec_()
            self._refresh_all()

        q_ed.textChanged.connect(_do_search)
        tbl.doubleClicked.connect(_open_hit)
        dlg.exec_()

    def _create_new_case(self):
        from sours.ui.case_card_window import CaseCardWindow
        CaseCardWindow(None, self.current_user, parent=self).exec_()
        self._refresh_all()

    def _open_selected_case(self):
        row = self.cases_table.currentRow()
        if row >= 0:
            cid = self.cases_table.item(row, 0).data(Qt.UserRole)
            from sours.ui.case_card_window import CaseCardWindow
            CaseCardWindow(cid, self.current_user, parent=self).exec_()
            self._refresh_all()

    def _create_new_material(self):
        from sours.ui.material_card_window import MaterialCardWindow
        MaterialCardWindow(None, self.current_user, parent=self).exec_()
        self._refresh_all()

    def _open_selected_material(self):
        row = self.materials_table.currentRow()
        if row >= 0:
            mid = self.materials_table.item(row, 0).data(Qt.UserRole)
            from sours.ui.material_card_window import MaterialCardWindow
            MaterialCardWindow(mid, self.current_user, parent=self).exec_()
            self._refresh_all()

    def _open_custody(self):
        from sours.ui.custody_control_window import CustodyControlWindow
        CustodyControlWindow(self.current_user, parent=self).exec_()

    def _open_evidence_registry(self):
        from sours.ui.evidence_registry_window import EvidenceRegistryWindow
        EvidenceRegistryWindow(self.current_user, parent=self).exec_()

    def _open_stats_board(self):
        from sours.ui.stats_board_window import StatsBoardWindow
        StatsBoardWindow(self.current_user, parent=self).exec_()

    def _open_higher_agency(self):
        from sours.ui.higher_agency_dialog import HigherAgencyDialog
        HigherAgencyDialog(self.current_user, parent=self).exec_()
        self._refresh_all()

    def _open_legal_library(self):
        from sours.ui.legal_library_window import LegalLibraryWindow
        LegalLibraryWindow(self.current_user, parent=self).exec_()

    def _open_directories(self):
        from sours.ui.directories_window import DirectoriesWindow
        DirectoriesWindow(self.current_user, parent=self).exec_()

    def _open_settings(self):
        from sours.ui.settings_dialog import SettingsDialog
        SettingsDialog(self.current_user, parent=self).exec_()

    def _open_converter(self):
        from sours.ui.converter_window import ConverterWindow
        ConverterWindow(parent=self).exec_()

    def _open_backup(self):
        from sours.ui.backup_dialog import BackupDialog
        BackupDialog(self.current_user, parent=self).exec_()
        self._refresh_all()

    def _open_audit(self):
        from sours.ui.audit_window import AuditLogWindow
        AuditLogWindow(parent=self).exec_()

    def _open_updates(self):
        from sours.ui.update_dialog import UpdateDialog
        UpdateDialog(parent=self).exec_()

    def _open_help(self, tab_idx: int = 0):
        from sours.ui.help_dialog import HelpDialog
        HelpDialog(initial_tab=tab_idx, parent=self).exec_()

    def _silent_check_updates(self):
        has_upd, msg, _ = UpdateService.check_for_updates()
        if has_upd:
            QMessageBox.information(self, "Обновление программы", f"{msg}\nОткройте «Файл → Проверить обновления программы».")

    def _relogin(self):
        self.relogin_requested = True
        self.close()
