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
    QMainWindow, QVBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QLineEdit, QDialog, QMessageBox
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
from sours.ui.main_window_ui import Ui_MainWindow
from sours.ui.ui_helpers import configure_table

class MainWindow(QMainWindow):
    """Главное окно АРМ Следователя (Дознавателя) с вертикальным разделителем и планировщиком."""

    def __init__(self, current_user: User, offline_mode: bool = True, parent=None):
        super().__init__(parent)
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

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

        self._bind_controls()
        self._refresh_all()

        QTimer.singleShot(450, self._check_login_deadline_warnings)
        if not offline_mode and SettingsService.load().get("auto_check_updates", True):
            QTimer.singleShot(1200, self._silent_check_updates)

    def _bind_controls(self):
        """Настраивает таблицы с автошириной заголовков, фильтры и сигналы скомпилированной формы."""
        is_chief = self.current_user.role in ("chief", "admin")
        self.ui.act_aud.setEnabled(is_chief)
        self.ui.btn_higher.setVisible(is_chief)

        self.ui.act_upd.triggered.connect(self._open_updates)
        self.ui.act_relogin.triggered.connect(self._relogin)
        self.ui.act_exit.triggered.connect(self.close)
        self.ui.act_conv.triggered.connect(self._open_converter)
        self.ui.act_tags.triggered.connect(self._open_template_tags)
        self.ui.act_bkp.triggered.connect(self._open_backup)
        self.ui.act_aud.triggered.connect(self._open_audit)
        self.ui.act_man.triggered.connect(lambda: self._open_help(0))
        self.ui.act_fb.triggered.connect(lambda: self._open_help(1))

        self.ui.btn_new_case.clicked.connect(self._create_new_case)
        self.ui.btn_new_kusp.clicked.connect(self._create_new_material)
        self.ui.btn_gsearch.clicked.connect(self._open_global_search)
        self.ui.btn_custody.clicked.connect(self._open_custody)
        self.ui.btn_evidence.clicked.connect(self._open_evidence_registry)
        self.ui.btn_stats.clicked.connect(self._open_stats_board)
        self.ui.btn_higher.clicked.connect(self._open_higher_agency)
        self.ui.btn_lib.clicked.connect(self._open_legal_library)
        self.ui.btn_dirs.clicked.connect(self._open_directories)
        self.ui.btn_settings.clicked.connect(self._open_settings)

        for label, code in (
            ("В производстве", "in_progress"),
            ("Приостановлены по п. 1 ч. 1 ст. 208 УПК", "suspended_1"),
            ("Приостановлены по п. 2 ч. 1 ст. 208 УПК", "suspended_2"),
            ("Приостановлены по п. 3 ч. 1 ст. 208 УПК", "suspended_3"),
            ("Приостановлены по п. 3.1 ч. 1 ст. 208 УПК", "suspended_3.1"),
            ("Приостановлены по п. 4 ч. 1 ст. 208 УПК", "suspended_4"),
            ("⏰ Истекает срок давности в ближайшие 2 месяца", "statute_2m"),
            ("Окончены / направлены в суд", "completed"),
            ("Соединены (ст. 153 УПК)", "joined"),
            ("Переданы по подследственности", "transferred"),
            ("Все дела", "all"),
        ):
            self.ui.case_status_cb.addItem(label, code)

        self.ui.case_all_dept_chk.setChecked(is_chief)
        self.ui.case_status_cb.currentIndexChanged.connect(self._refresh_cases)
        self.ui.case_all_dept_chk.stateChanged.connect(self._refresh_cases)
        self.ui.case_search_edit.textChanged.connect(self._refresh_cases)

        configure_table(
            self.ui.cases_table,
            ["№ Уголовного дела", "Дата ВУД", "Квалификация (УК РФ)", "Краткая фабула", "В производстве", "Срок расследования"],
            stretch_col=3,
        )
        self.ui.cases_table.doubleClicked.connect(self._open_selected_case)

        for label, code in (
            ("На проверке (3 / 10 / 30 сут.)", "in_check_all"),
            ("Возбуждено УД", "case_initiated"),
            ("Отказано в ВУД", "refused"),
            ("Передано по подследственности", "transferred"),
            ("Все материалы КУСП", "all"),
        ):
            self.ui.mat_status_cb.addItem(label, code)

        self.ui.mat_status_cb.currentIndexChanged.connect(self._refresh_materials)
        self.ui.mat_search_edit.textChanged.connect(self._refresh_materials)

        configure_table(
            self.ui.materials_table,
            ["№ КУСП", "Дата регистрации", "Заявитель", "Квалификация", "Исполнитель", "Срок проверки (ст. 144 УПК)"],
            stretch_col=2,
        )
        self.ui.materials_table.doubleClicked.connect(self._open_selected_material)

        self.ui.btn_toggle_planner.setStyleSheet(
            "QPushButton { background-color: #E2E8F0; color: #1E3A8A; border: 1px solid #94A3B8; "
            "border-radius: 4px; font-weight: bold; font-size: 11px; padding: 4px 1px; }"
            "QPushButton:hover { background-color: #CBD5E1; }"
        )
        self.ui.btn_toggle_planner.clicked.connect(self._toggle_right_planner)

        self.daily_planner = DailyPlannerWidget(self.session, self.current_user, parent=self)
        self.daily_planner.plan_changed.connect(self._refresh_all)
        self._last_planner_width = 430

        self.ui.main_splitter.setStyleSheet("QSplitter::handle { background-color: #94A3B8; }")
        self.ui.main_splitter.addWidget(self.daily_planner)
        self.ui.main_splitter.setStretchFactor(0, 3)
        self.ui.main_splitter.setStretchFactor(1, 1)
        self.ui.main_splitter.setSizes([930, 430])

    def _open_template_tags(self):
        """Открывает окно справочника тегов (спецслов) для шаблонов документов .docx."""
        from sours.ui.template_tags_dialog import TemplateTagsDialog
        TemplateTagsDialog(parent=self).exec_()

    def _toggle_right_planner(self):
        """Сворачивает или разворачивает вправо виджет ежедневного планирования."""
        if self.daily_planner.isVisible():
            sizes = self.ui.main_splitter.sizes()
            if len(sizes) > 1 and sizes[1] > 50:
                self._last_planner_width = sizes[1]
            self.daily_planner.hide()
            self.ui.btn_toggle_planner.setText("◀\nП\nЛ\nА\nН")
        else:
            self.daily_planner.show()
            total_w = max(800, self.ui.main_splitter.width())
            right_w = min(self._last_planner_width, total_w // 2)
            self.ui.main_splitter.setSizes([total_w - right_w, right_w])
            self.ui.btn_toggle_planner.setText("▶\nП\nЛ\nА\nН")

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
            show_all_department=self.ui.case_all_dept_chk.isChecked(),
            status_filter=self.ui.case_status_cb.currentData(),
            search_text=self.ui.case_search_edit.text(),
        )
        self.ui.cases_table.setRowCount(len(cases))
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

            self.ui.cases_table.setItem(r, 0, it_num)
            self.ui.cases_table.setItem(r, 1, QTableWidgetItem(c.initiation_datetime.strftime("%d.%m.%Y")))
            self.ui.cases_table.setItem(r, 2, QTableWidgetItem(qual))
            self.ui.cases_table.setItem(r, 3, QTableWidgetItem(c.short_summary or ""))
            self.ui.cases_table.setItem(r, 4, QTableWidgetItem(inv))
            self.ui.cases_table.setItem(r, 5, QTableWidgetItem(dl_text))
            self._apply_row_color(self.ui.cases_table, r, color)

    def _refresh_materials(self):
        """Заполняет таблицу материалов проверки КУСП."""
        mats = MaterialService.get_filtered_materials(
            self.session,
            self.current_user,
            show_all_department=self.ui.case_all_dept_chk.isChecked(),
            status_filter=self.ui.mat_status_cb.currentData(),
            search_text=self.ui.mat_search_edit.text(),
        )
        self.ui.materials_table.setRowCount(len(mats))
        for r, m in enumerate(mats):
            it_num = QTableWidgetItem(m.kusp_number)
            it_num.setData(Qt.UserRole, m.id)
            exec_name = m.assignee.full_name if m.assignee else "—"
            if m.status in ("in_check", "extended_10", "extended_30"):
                dl_text, color = DeadlineCalculator.get_deadline_indicator(m.check_deadline)
            else:
                dl_text, color = LabelsRu.material_status(m.status), "gray"

            self.ui.materials_table.setItem(r, 0, it_num)
            self.ui.materials_table.setItem(r, 1, QTableWidgetItem(m.kusp_datetime.strftime("%d.%m.%Y %H:%M")))
            self.ui.materials_table.setItem(r, 2, QTableWidgetItem(m.applicant or "—"))
            self.ui.materials_table.setItem(r, 3, QTableWidgetItem(m.uk_qualification))
            self.ui.materials_table.setItem(r, 4, QTableWidgetItem(exec_name))
            self.ui.materials_table.setItem(r, 5, QTableWidgetItem(dl_text))
            self._apply_row_color(self.ui.materials_table, r, color)

    def _check_login_deadline_warnings(self):
        """Проверяет предстоящие процессуальные сроки при входе и выводит сводное окно предупреждений."""
        warnings = DeadlineCalculator.collect_login_warnings(self.session, self.current_user)
        if not warnings:
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("⚠️ Контроль предстоящих процессуальных сроков при входе")
        dlg.resize(1060, 440)
        vl = QVBoxLayout(dlg)

        hdr = QLabel(f"<b>Обнаружены дела с приближающимся сроком расследования ({len(warnings)}):</b>")
        hdr.setStyleSheet("background-color: #FEF3C7; color: #92400E; padding: 10px; border-radius: 6px;")
        vl.addWidget(hdr)

        tbl = QTableWidget(len(warnings), 4)
        configure_table(tbl, ["№ УД", "Срок до (ост. дн.)", "Категория дела", "Суть предупреждения"], stretch_col=3)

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
        dlg.resize(1000, 500)
        vl = QVBoxLayout(dlg)

        q_ed = QLineEdit()
        q_ed.setPlaceholderText("Введите ФИО, номер телефона, серию паспорта, IMEI/приметы вещдока или фабулу...")
        vl.addWidget(q_ed)

        tbl = QTableWidget(0, 4)
        configure_table(tbl, ["Объект (УД / КУСП)", "Текущий статус", "Где найдено совпадение", "Фабула"], stretch_col=3)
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
            if rr >= 0:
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
        row = self.ui.cases_table.currentRow()
        if row >= 0:
            cid = self.ui.cases_table.item(row, 0).data(Qt.UserRole)
            from sours.ui.case_card_window import CaseCardWindow
            CaseCardWindow(cid, self.current_user, parent=self).exec_()
            self._refresh_all()

    def _create_new_material(self):
        from sours.ui.material_card_window import MaterialCardWindow
        MaterialCardWindow(None, self.current_user, parent=self).exec_()
        self._refresh_all()

    def _open_selected_material(self):
        row = self.ui.materials_table.currentRow()
        if row >= 0:
            mid = self.ui.materials_table.item(row, 0).data(Qt.UserRole)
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
