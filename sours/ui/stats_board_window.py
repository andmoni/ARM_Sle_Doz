#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import datetime
from PyQt5.QtWidgets import QDialog, QVBoxLayout, QTableWidget, QTableWidgetItem, QMessageBox
from PyQt5.QtGui import QColor, QBrush, QFont
from PyQt5.QtCore import Qt

from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.department import Department
from sours.services.stats_service import StatsService
from sours.ui.stats_board_window_ui import Ui_StatsBoardWindow
from sours.ui.ui_helpers import configure_table, open_file_in_os

MONTH_NAMES = ["Янв", "Фев", "Мар", "Апр", "Май", "Июн", "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"]

class StatsBoardWindow(QDialog):
    """Отчётная доска руководителя: помесячная сводка, ущерб и возмещение, «Светофор» и Drill-Down."""

    def __init__(self, current_user: User, parent=None):
        super().__init__(parent)
        self.ui = Ui_StatsBoardWindow()
        self.ui.setupUi(self)
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self._bind_controls()
        self._refresh_all()

    def _bind_controls(self):
        """Настраивает фильтры, таблицы с автоподгонкой заголовков и привязывает сигналы."""
        self.ui.year_sp.setRange(2020, 2050)
        self.ui.year_sp.setValue(datetime.now().year)
        self.ui.year_sp.valueChanged.connect(self._refresh_all)

        for label, code in (
            ("Все формы расследования", "all"),
            ("Предварительное следствие", "preliminary_investigation"),
            ("Дознание", "inquiry"),
            ("Дознание в сокращённой форме", "short_inquiry"),
        ):
            self.ui.form_cb.addItem(label, code)
        self.ui.form_cb.currentIndexChanged.connect(self._refresh_all)

        self.ui.dept_cb.addItem("Все подразделения", "all")
        for d in self.session.query(Department).filter(
            Department.is_deleted.is_(False),
            Department.agency_type.notin_(("prosecutor", "court")),
        ).order_by(Department.name.asc()).all():
            self.ui.dept_cb.addItem(d.short_name or d.name, d.id)
        if self.current_user.employee and self.current_user.employee.department_id:
            idx = self.ui.dept_cb.findData(self.current_user.employee.department_id)
            if idx >= 0 and self.current_user.role != "admin":
                self.ui.dept_cb.setCurrentIndex(idx)
        self.ui.dept_cb.currentIndexChanged.connect(self._refresh_all)

        self.ui.btn_export.clicked.connect(self._export_current_tab)
        self.ui.hint_lbl.setStyleSheet("color: #475569; font-style: italic;")

        configure_table(self.ui.m_tbl, ["Показатель работы"] + MONTH_NAMES + ["ИТОГО"], stretch_col=0, selectable_rows=False)
        configure_table(
            self.ui.tl_tbl,
            ["Сотрудник", "Должность", "УД в произв.", "УД > 2 мес.", "Просрочено УД", "КУСП в работе", "КУСП > 3 сут.", "КУСП > 10 сут.", "План / Указания"],
            stretch_col=0,
            selectable_rows=False,
        )
        self.ui.m_tbl.doubleClicked.connect(lambda idx: self._open_drilldown(self.ui.m_tbl, idx.row(), idx.column()))
        self.ui.e_tbl.doubleClicked.connect(lambda idx: self._open_drilldown(self.ui.e_tbl, idx.row(), idx.column()))

    def _refresh_all(self):
        """Пересчитывает и обновляет помесячную сводку, сводку по сотрудникам и «Светофор» нагрузки."""
        year = self.ui.year_sp.value()
        form_f = self.ui.form_cb.currentData()
        dept_f = self.ui.dept_cb.currentData()

        rep_m = StatsService.get_monthly_report(self.session, year, form_f, dept_f)
        rows_m, mat_m, money_codes = rep_m["rows"], rep_m["matrix"], rep_m["money_codes"]

        self.ui.m_tbl.setRowCount(len(rows_m))
        for r, (code, title) in enumerate(rows_m):
            is_money = code in money_codes
            it_title = QTableWidgetItem(title)
            if is_money:
                f = QFont()
                f.setBold(True)
                it_title.setFont(f)
            self.ui.m_tbl.setItem(r, 0, it_title)

            all_year_cases = {}
            for m in range(1, 13):
                c_list = mat_m[code][m]
                for c in c_list:
                    all_year_cases[c.id] = c
                val_s = f"{StatsService.sum_money_for_cases(code, c_list):,.2f}".replace(",", " ") if is_money else str(len(c_list))
                it = QTableWidgetItem(val_s)
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if is_money else Qt.AlignCenter)
                it.setData(Qt.UserRole, (code, title, c_list))
                self.ui.m_tbl.setItem(r, m, it)

            uniq_list = list(all_year_cases.values())
            tot_s = f"{StatsService.sum_money_for_cases(code, uniq_list):,.2f}".replace(",", " ") if is_money else str(len(uniq_list))
            it_tot = QTableWidgetItem(tot_s)
            it_tot.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if is_money else Qt.AlignCenter)
            it_tot.setData(Qt.UserRole, (code, f"{title} (Итого за {year} г.)", uniq_list))
            self.ui.m_tbl.setItem(r, 13, it_tot)

        rep_e = StatsService.get_employees_report(self.session, year, form_f, dept_f)
        emps, mat_e = rep_e["employees"], rep_e["matrix"]
        configure_table(self.ui.e_tbl, ["Показатель"] + [e.full_name for e in emps] + ["ИТОГО"], stretch_col=0, selectable_rows=False)
        self.ui.e_tbl.setRowCount(len(rows_m))

        for r, (code, title) in enumerate(rows_m):
            is_money = code in money_codes
            self.ui.e_tbl.setItem(r, 0, QTableWidgetItem(title))
            row_cases = {}
            for idx_e, emp in enumerate(emps):
                c_list = mat_e[code][emp.id]
                for c in c_list:
                    row_cases[c.id] = c
                val_s = f"{StatsService.sum_money_for_cases(code, c_list):,.2f}".replace(",", " ") if is_money else str(len(c_list))
                it = QTableWidgetItem(val_s)
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if is_money else Qt.AlignCenter)
                it.setData(Qt.UserRole, (code, f"{title} — {emp.full_name}", c_list))
                self.ui.e_tbl.setItem(r, idx_e + 1, it)

            uniq_e = list(row_cases.values())
            tot_e = f"{StatsService.sum_money_for_cases(code, uniq_e):,.2f}".replace(",", " ") if is_money else str(len(uniq_e))
            it_etot = QTableWidgetItem(tot_e)
            it_etot.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if is_money else Qt.AlignCenter)
            it_etot.setData(Qt.UserRole, (code, f"{title} (Итого)", uniq_e))
            self.ui.e_tbl.setItem(r, len(emps) + 1, it_etot)

        tl_rows = StatsService.get_workload_traffic_light(self.session, dept_f)
        self.ui.tl_tbl.setRowCount(len(tl_rows))
        palette = {"red": "#FEE2E2", "yellow": "#FEF3C7", "green": "#DCFCE7"}
        for r, item in enumerate(tl_rows):
            vals = [
                item["full_name"], item["position"], str(item["in_progress_count"]),
                str(item["over_2m_count"]), str(item["overdue_cases_count"]), str(item["kusp_total"]),
                str(item["kusp_over_3"]), str(item["kusp_over_10"]),
                f"{item['plan_pct']}% / указ.: {item['pending_instructions']}",
            ]
            brush = QBrush(QColor(palette.get(item["level"], "#FFFFFF")))
            for c_idx, v in enumerate(vals):
                cell = QTableWidgetItem(v)
                if c_idx >= 2:
                    cell.setTextAlignment(Qt.AlignCenter)
                cell.setBackground(brush)
                self.ui.tl_tbl.setItem(r, c_idx, cell)

    def _open_drilldown(self, table: QTableWidget, row: int, col: int):
        """Открывает расшифровку (Drill-Down) списка уголовных дел по выбранной ячейке."""
        if col <= 0:
            return
        payload = table.item(row, col).data(Qt.UserRole)
        if not payload:
            return
        _, label_title, cases_list = payload
        if not cases_list:
            QMessageBox.information(self, "Расшифровка", "По выбранному показателю уголовные дела отсутствуют.")
            return

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Расшифровка: {label_title} ({len(cases_list)} дел)")
        dlg.resize(1020, 440)
        vl = QVBoxLayout(dlg)

        tbl = QTableWidget(len(cases_list), 6)
        configure_table(tbl, ["№ УД", "Дата ВУД", "Статус", "Фабула", "Ущерб (руб.)", "Возмещено / Арест (руб.)"], stretch_col=3)

        for r, c in enumerate(cases_list):
            it0 = QTableWidgetItem(c.case_number)
            it0.setData(Qt.UserRole, c.id)
            sec_sum = float(c.compensated_damage_amount or 0.0) + float(c.seized_property_amount or 0.0) + float(c.suspended_operations_amount or 0.0)
            tbl.setItem(r, 0, it0)
            tbl.setItem(r, 1, QTableWidgetItem(c.initiation_datetime.strftime("%d.%m.%Y")))
            tbl.setItem(r, 2, QTableWidgetItem(LabelsRu.case_status(c.status)))
            tbl.setItem(r, 3, QTableWidgetItem(c.short_summary or ""))
            tbl.setItem(r, 4, QTableWidgetItem(f"{float(c.damage_amount or 0.0):,.2f}".replace(",", " ")))
            tbl.setItem(r, 5, QTableWidgetItem(f"{sec_sum:,.2f}".replace(",", " ")))

        def _open_c():
            rr = tbl.currentRow()
            if rr >= 0:
                from sours.ui.case_card_window import CaseCardWindow
                CaseCardWindow(tbl.item(rr, 0).data(Qt.UserRole), self.current_user, parent=dlg).exec_()
                self._refresh_all()

        tbl.doubleClicked.connect(_open_c)
        vl.addWidget(tbl)
        dlg.exec_()

    def _export_current_tab(self):
        """Выгружает активную таблицу Отчётной доски в документ Word (.docx) и открывает файл."""
        idx = self.ui.tabs.currentIndex()
        tbl = [self.ui.m_tbl, self.ui.e_tbl, self.ui.tl_tbl][idx]
        title = self.ui.tabs.tabText(idx)
        headers = [tbl.horizontalHeaderItem(c).text() for c in range(tbl.columnCount())]
        rows = [
            [tbl.item(r, c).text() if tbl.item(r, c) else "" for c in range(tbl.columnCount())]
            for r in range(tbl.rowCount())
        ]
        out_path = StatsService.export_report_docx(f"{title} ({self.ui.year_sp.value()} г.)", headers, rows)
        QMessageBox.information(self, "Отчёт выгружен", f"Документ сохранён:\n{out_path}")
        open_file_in_os(out_path)
