#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 16.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import datetime, date
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QLabel, QLineEdit, QDateTimeEdit, QDateEdit,
    QComboBox, QTextEdit, QPushButton, QTreeWidgetItem, QTableWidgetItem,
    QListWidgetItem, QAbstractItemView, QMenu, QMessageBox
)
from PyQt5.QtGui import QColor, QBrush, QFont
from PyQt5.QtCore import Qt, QDateTime, QDate

from sours.core.audit_logger import AuditLogger
from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.case_inventory import CaseInventory
from sours.models.work_plan import WorkPlan
from sours.models.supervisor_instruction import SupervisorInstruction
from sours.services.case_service import CaseService
from sours.services.participant_service import ParticipantAndEvidenceService, STORAGE_CATEGORY_LABELS
from sours.services.inventory_service import InventoryService
from sours.services.case_special_docs import CaseSpecialDocsService
from sours.services.report_service import ReportService
from sours.services.uk_jurisdiction_service import UkJurisdictionService
from sours.ui.case_card_window_ui import Ui_CaseCardWindow
from sours.ui.ui_helpers import configure_table, open_file_in_os

class CaseCardWindow(QDialog):
    """Карточка уголовного дела (10 вкладок: сроки, эпизоды, участники, опись с навигацией и отчёты)."""

    def __init__(self, case_id: str | None, current_user: User, parent=None):
        """Инициализирует карточку уголовного дела и загружает сведения при открытии существующего УД."""
        super().__init__(parent)
        self.ui = Ui_CaseCardWindow()
        self.ui.setupUi(self)

        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.case = (
            self.session.query(CriminalCase).filter(CriminalCase.id == case_id).first()
            if case_id else None
        )
        self._inv_clipboard: list[dict] = []
        self._inv_cut_mode: bool = False

        self.setWindowTitle(
            f"Карточка уголовного дела № {self.case.case_number}" if self.case else "Возбуждение нового уголовного дела"
        )
        self._bind_controls()
        if self.case:
            self._reload_all()

    def _bind_controls(self):
        """Настраивает таблицы всех 10 вкладок, левую навигацию по томам и привязывает сигналы кнопок."""
        if not hasattr(self.ui, "banner"):
            self.ui.banner = QLabel("Новое уголовное дело (первоначальный срок расследования)")
            if self.layout() is not None:
                self.layout().insertWidget(1, self.ui.banner)

        self.ui.banner.setStyleSheet(
            "background-color: #EFF6FF; color: #1E3A8A; padding: 8px 12px; "
            "border: 1px solid #BFDBFE; border-radius: 6px; font-weight: bold;"
        )
        self.ui.inv_stats_lbl.setStyleSheet("font-weight: bold; color: #1E3A8A;")
        self.ui.dmg_lbl.setStyleSheet("font-weight: bold; color: #15803D;")
        self.ui.plan_progress_lbl.setStyleSheet("font-weight: bold; color: #1E3A8A;")

        self.ui.init_dt.setDateTime(QDateTime.currentDateTime())
        self.ui.form_cb.addItem("Предварительное следствие (2 мес.)", "preliminary_investigation")
        self.ui.form_cb.addItem("Дознание (30 сут.)", "inquiry")
        self.ui.form_cb.addItem("Дознание в сокращённой форме (15 сут.)", "short_inquiry")

        for sp in (self.ui.dmg_sp, self.ui.susp_op_sp, self.ui.seized_sp, self.ui.comp_sp):
            sp.setRange(0.0, 999_999_999.99)
            sp.setDecimals(2)
            sp.setSuffix(" руб.")

        # Настройка таблиц всех вкладок с автошириной заголовков по жирному тексту (+2 px)
        configure_table(self.ui.dec_tbl, ["Дата", "Решение", "Норма УПК", "Новый срок", "Примечание"], stretch_col=4, selectable_rows=False)
        configure_table(self.ui.ep_tbl, ["№ КУСП", "Дата КУСП", "Квалификация (УК РФ)", "Заявитель", "Место"], stretch_col=2, selectable_rows=False)
        configure_table(self.ui.part_tbl, ["Процессуальный статус", "ФИО / Наименование", "Дата рожд.", "Мера пресечения / Срок", "Адрес / Телефон"], stretch_col=1, selectable_rows=False)
        configure_table(self.ui.insp_tbl, ["Вид осмотра", "Дата и время", "Место", "Понятые / Тех. средства"], stretch_col=2, selectable_rows=False)
        configure_table(self.ui.exam_tbl, ["Категория", "Вид экспертизы / запроса", "Учреждение", "Дата напр.", "План. срок", "Статус"], stretch_col=1, selectable_rows=False)
        configure_table(self.ui.ev_tbl, ["Наименование вещдока", "Категория хранения", "Признаки", "Статус"], stretch_col=0, selectable_rows=False)
        configure_table(self.ui.plan_tbl, ["Вып.", "Дата и время", "Следственное действие", "Исполнитель", "Кабинет"], stretch_col=2)
        configure_table(self.ui.inv_tbl, ["Том", "№ п/п", "Наименование документа", "Дата", "Листы", "Доказательство / Справка"], stretch_col=2, selectable_rows=True)
        configure_table(self.ui.instr_tbl, ["Вып.", "Срок", "Содержание указания руководителя", "От кого"], stretch_col=2)

        # Кнопки верхней панели и генераторов документов
        self.ui.btn_save.clicked.connect(self._save_main)
        self.ui.btn_doc.clicked.connect(self._open_single_generator)
        self.ui.btn_batch.clicked.connect(self._open_batch_generator)
        self.ui.btn_char.clicked.connect(self._open_char_requests)
        self.ui.btn_dec.clicked.connect(self._add_decision)
        self.ui.btn_join.clicked.connect(self._join_cases)
        self.ui.btn_157.clicked.connect(self._transfer_157)

        # Кнопки вкладок 2–7
        self.ui.btn_ep.clicked.connect(self._add_episode)
        self.ui.btn_p_add.clicked.connect(self._add_participant)
        self.ui.btn_p_edit.clicked.connect(self._edit_participant)
        self.ui.btn_insp.clicked.connect(self._add_inspection)
        self.ui.btn_exam.clicked.connect(self._add_examination)
        self.ui.btn_ev.clicked.connect(self._add_evidence)
        self.ui.btn_wp.clicked.connect(self._add_work_plan)
        self.ui.plan_tbl.itemChanged.connect(self._on_plan_check_changed)

        # Вкладка 8: внутренняя опись, навигация по томам, поиск и контекстное меню
        self.ui.btn_add_inv.clicked.connect(self._add_inventory)
        self.ui.btn_up_inv.clicked.connect(lambda: self._move_inventory(-1))
        self.ui.btn_dn_inv.clicked.connect(lambda: self._move_inventory(1))
        self.ui.inv_search_ed.textChanged.connect(self._filter_inventory_rows)
        self.ui.vol_nav_list.itemClicked.connect(self._scroll_to_volume)
        self.ui.inv_tbl.setContextMenuPolicy(Qt.CustomContextMenu)
        self.ui.inv_tbl.customContextMenuRequested.connect(self._show_inventory_context_menu)
        self.ui.inv_tbl.doubleClicked.connect(self._edit_selected_inventory)
        self.ui.inv_tbl.rows_reordered.connect(self._on_inventory_reordered)

        # Вкладки 9 и 10: спецотчёты, дерево файлов и указания руководителя
        self.ui.btn_cov.clicked.connect(self._gen_cover)
        self.ui.btn_inv_doc.clicked.connect(self._gen_inventory_doc)
        self.ui.btn_chr.clicked.connect(self._gen_chronometry)
        self.ui.btn_ref.clicked.connect(self._gen_court_refs)
        self.ui.files_tree.doubleClicked.connect(self._open_tree_file)
        self.ui.btn_instr.clicked.connect(self._add_instruction)
        self.ui.instr_tbl.itemChanged.connect(self._on_instr_check_changed)

    def _reload_all(self):
        """Загружает актуальные сведения уголовного дела во все 10 вкладок карточки."""
        if not self.case:
            return
        self.session.refresh(self.case)
        self.setWindowTitle(f"Карточка уголовного дела № {self.case.case_number}")

        st_ru = LabelsRu.case_status(self.case.status)
        dl_s = self.case.current_deadline.strftime("%d.%m.%Y") if self.case.current_deadline else "—"
        self.ui.banner.setText(f"УД № {self.case.case_number} | Статус: {st_ru} | Текущий срок расследования до: {dl_s}")

        self.ui.num_ed.setText(self.case.case_number)
        self.ui.init_dt.setDateTime(QDateTime(self.case.initiation_datetime))
        self.ui.place_ed.setText(self.case.initiation_place or "")
        idx_f = self.ui.form_cb.findData(self.case.investigation_form)
        if idx_f >= 0:
            self.ui.form_cb.setCurrentIndex(idx_f)
        self.ui.urg_chk.setChecked(bool(self.case.is_urgent_157))
        self.ui.grounds_ed.setText(self.case.initiation_grounds or "")
        self.ui.short_ed.setText(self.case.short_summary or "")
        self.ui.plot_ed.setPlainText(self.case.full_plot or "")

        # Показатели ущерба и обеспечительных мер (ст. 115, 115.2 УПК РФ)
        dmg = float(self.case.damage_amount or 0.0)
        susp = float(self.case.suspended_operations_amount or 0.0)
        seiz = float(self.case.seized_property_amount or 0.0)
        comp = float(self.case.compensated_damage_amount or 0.0)
        self.ui.dmg_sp.setValue(dmg)
        self.ui.susp_op_sp.setValue(susp)
        self.ui.seized_sp.setValue(seiz)
        self.ui.comp_sp.setValue(comp)
        secured = susp + seiz + comp
        pct = round((secured / dmg) * 100, 1) if dmg > 0 else 0.0
        self.ui.dmg_lbl.setText(f"Обеспечено / возмещено: {secured:.2f} руб. из {dmg:.2f} руб. ({pct}%)")

        # Вкладка 1: процессуальные решения
        decs = sorted([d for d in self.case.decisions if not d.is_deleted], key=lambda x: x.decision_date)
        self.ui.dec_tbl.setRowCount(len(decs))
        for r, d in enumerate(decs):
            self.ui.dec_tbl.setItem(r, 0, QTableWidgetItem(d.decision_date.strftime("%d.%m.%Y")))
            self.ui.dec_tbl.setItem(r, 1, QTableWidgetItem(LabelsRu.decision_type(d.decision_type)))
            self.ui.dec_tbl.setItem(r, 2, QTableWidgetItem(d.grounds_article or "—"))
            self.ui.dec_tbl.setItem(r, 3, QTableWidgetItem(d.new_deadline_date.strftime("%d.%m.%Y") if d.new_deadline_date else "—"))
            self.ui.dec_tbl.setItem(r, 4, QTableWidgetItem(d.notes or ""))

        # Вкладка 2: эпизоды преступлений
        eps = [e for e in self.case.episodes if not e.is_deleted]
        self.ui.ep_tbl.setRowCount(len(eps))
        for r, e in enumerate(eps):
            qual = UkJurisdictionService.format_qualification(e.uk_code, e.uk_points)
            self.ui.ep_tbl.setItem(r, 0, QTableWidgetItem(e.kusp_number))
            self.ui.ep_tbl.setItem(r, 1, QTableWidgetItem(e.kusp_date.strftime("%d.%m.%Y") if e.kusp_date else "—"))
            self.ui.ep_tbl.setItem(r, 2, QTableWidgetItem(qual))
            self.ui.ep_tbl.setItem(r, 3, QTableWidgetItem(e.applicant or "—"))
            self.ui.ep_tbl.setItem(r, 4, QTableWidgetItem(e.crime_place or "—"))

        # Вкладка 3: участники процесса
        parts = [p for p in self.case.participants if not p.is_deleted]
        self.ui.part_tbl.setRowCount(len(parts))
        for r, p in enumerate(parts):
            it_r = QTableWidgetItem(LabelsRu.participant_role(p.role_type))
            it_r.setData(Qt.UserRole, p.id)
            meas_txt = p.preventive_measure or "—"
            if p.measure_deadline:
                meas_txt += f" (до {p.measure_deadline.strftime('%d.%m.%Y')})"
            self.ui.part_tbl.setItem(r, 0, it_r)
            self.ui.part_tbl.setItem(r, 1, QTableWidgetItem(p.full_name))
            self.ui.part_tbl.setItem(r, 2, QTableWidgetItem(p.birth_date.strftime("%d.%m.%Y") if p.birth_date else "—"))
            self.ui.part_tbl.setItem(r, 3, QTableWidgetItem(meas_txt))
            self.ui.part_tbl.setItem(r, 4, QTableWidgetItem(f"{p.priority_address} {p.mobile_phones or ''}".strip()))

        # Вкладка 4: осмотры
        insps = [i for i in self.case.inspections if not i.is_deleted]
        self.ui.insp_tbl.setRowCount(len(insps))
        for r, i in enumerate(insps):
            self.ui.insp_tbl.setItem(r, 0, QTableWidgetItem(i.inspection_type))
            self.ui.insp_tbl.setItem(r, 1, QTableWidgetItem(i.inspection_datetime.strftime("%d.%m.%Y %H:%M")))
            self.ui.insp_tbl.setItem(r, 2, QTableWidgetItem(i.location))
            self.ui.insp_tbl.setItem(r, 3, QTableWidgetItem(i.attestors or "—"))

        # Вкладка 5: экспертизы и запросы
        exams = [ex for ex in self.case.examinations if not ex.is_deleted]
        self.ui.exam_tbl.setRowCount(len(exams))
        for r, ex in enumerate(exams):
            kind_lbl = "Экспертиза" if ex.request_type == "examination" else "Запрос"
            self.ui.exam_tbl.setItem(r, 0, QTableWidgetItem(kind_lbl))
            self.ui.exam_tbl.setItem(r, 1, QTableWidgetItem(ex.exam_type))
            self.ui.exam_tbl.setItem(r, 2, QTableWidgetItem(ex.institution or "—"))
            self.ui.exam_tbl.setItem(r, 3, QTableWidgetItem(ex.appointment_date.strftime("%d.%m.%Y") if ex.appointment_date else "—"))
            self.ui.exam_tbl.setItem(r, 4, QTableWidgetItem(ex.expected_date.strftime("%d.%m.%Y") if ex.expected_date else "—"))
            self.ui.exam_tbl.setItem(r, 5, QTableWidgetItem(LabelsRu.exam_status(ex.status)))

        # Вкладка 6: вещественные доказательства
        evs = [ev for ev in self.case.evidence if not ev.is_deleted]
        self.ui.ev_tbl.setRowCount(len(evs))
        for r, ev in enumerate(evs):
            self.ui.ev_tbl.setItem(r, 0, QTableWidgetItem(ev.item_name))
            self.ui.ev_tbl.setItem(r, 1, QTableWidgetItem(STORAGE_CATEGORY_LABELS.get(ev.storage_category, ev.storage_category)))
            self.ui.ev_tbl.setItem(r, 2, QTableWidgetItem(ev.individual_features or "—"))
            self.ui.ev_tbl.setItem(r, 3, QTableWidgetItem(LabelsRu.evidence_status(ev.status)))

        # Вкладка 7: план расследования
        plans = sorted([wp for wp in self.case.work_plans if not wp.is_deleted], key=lambda x: x.scheduled_datetime)
        done_wp = sum(1 for wp in plans if wp.is_completed)
        pct_wp = round((done_wp / len(plans)) * 100) if plans else 0
        self.ui.plan_progress_lbl.setText(f"Выполнено: {done_wp} из {len(plans)} ({pct_wp}%)")

        self.ui.plan_tbl.blockSignals(True)
        self.ui.plan_tbl.setRowCount(len(plans))
        for r, wp in enumerate(plans):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if wp.is_completed else Qt.Unchecked)
            chk.setData(Qt.UserRole, wp.id)
            t_it = QTableWidgetItem(wp.action_title)
            if wp.is_completed:
                f = QFont()
                f.setStrikeOut(True)
                t_it.setFont(f)
                t_it.setForeground(QBrush(QColor("#64748B")))
            self.ui.plan_tbl.setItem(r, 0, chk)
            self.ui.plan_tbl.setItem(r, 1, QTableWidgetItem(wp.scheduled_datetime.strftime("%d.%m.%Y %H:%M")))
            self.ui.plan_tbl.setItem(r, 2, t_it)
            self.ui.plan_tbl.setItem(r, 3, QTableWidgetItem(wp.assignee.full_name if wp.assignee else "—"))
            self.ui.plan_tbl.setItem(r, 4, QTableWidgetItem(wp.room_number or "—"))
        self.ui.plan_tbl.blockSignals(False)

        # Вкладки 8, 9, 10: внутренняя опись, файлы дела и указания руководителя
        self._reload_inventory()
        self._reload_files_tree()
        self._reload_instructions()

    def _reload_inventory(self):
        """Пересчитывает тома, обновляет левую панель навигации по томам и таблицу внутренней описи."""
        InventoryService.recalculate_all_volumes(self.session, case_id=self.case.id)
        self.session.commit()

        items = (
            self.session.query(CaseInventory)
            .filter(CaseInventory.case_id == self.case.id, CaseInventory.is_deleted.is_(False))
            .order_by(CaseInventory.volume_number.asc(), CaseInventory.order_number.asc())
            .all()
        )

        vol_pages: dict[int, int] = {}
        vol_first_row: dict[int, int] = {}
        total_sheets = 0

        self.ui.inv_tbl.setRowCount(len(items))
        for r, it in enumerate(items):
            v_num = int(it.volume_number or 1)
            p_cnt = int(it.pages_count or 1)
            vol_pages[v_num] = vol_pages.get(v_num, 0) + p_cnt
            vol_first_row.setdefault(v_num, r)
            total_sheets += p_cnt

            vol_label = f"Том № {v_num}" + (" [Новый том]" if getattr(it, "force_new_volume", False) else "")
            it_vol = QTableWidgetItem(vol_label)
            it_vol.setData(Qt.UserRole, it.id)
            it_vol.setData(Qt.UserRole + 1, v_num)

            pages_str = (
                f"{it.page_start} (1 л.)"
                if it.page_start == it.page_end
                else f"{it.page_start}-{it.page_end} ({p_cnt} л.)"
            )
            info_txt = " | ".join(x for x in (it.evidence_text, it.reference_text) if x)

            self.ui.inv_tbl.setItem(r, 0, it_vol)
            self.ui.inv_tbl.setItem(r, 1, QTableWidgetItem(str(it.order_number)))
            self.ui.inv_tbl.setItem(r, 2, QTableWidgetItem(it.document_title))
            self.ui.inv_tbl.setItem(r, 3, QTableWidgetItem(it.document_date.strftime("%d.%m.%Y") if it.document_date else "—"))
            self.ui.inv_tbl.setItem(r, 4, QTableWidgetItem(pages_str))
            self.ui.inv_tbl.setItem(r, 5, QTableWidgetItem(info_txt))

        self.ui.vol_nav_list.clear()
        for v_num in sorted(vol_pages.keys()):
            nav_item = QListWidgetItem(f"Том № {v_num} - {vol_pages[v_num]} л.")
            nav_item.setData(Qt.UserRole, vol_first_row[v_num])
            self.ui.vol_nav_list.addItem(nav_item)

        last_vol_pages = vol_pages[max(vol_pages.keys())] if vol_pages else 0
        self.ui.inv_stats_lbl.setText(
            f"Томов: {len(vol_pages) or 1} | Всего листов: {total_sheets} | В последнем томе: {last_vol_pages} / 250 л."
        )
        self._filter_inventory_rows()

    def _scroll_to_volume(self, nav_item: QListWidgetItem):
        """Прокручивает таблицу описи к первому документу выбранного тома и выделяет его."""
        target_row = nav_item.data(Qt.UserRole)
        if target_row is not None and 0 <= target_row < self.ui.inv_tbl.rowCount():
            self.ui.inv_tbl.selectRow(target_row)
            self.ui.inv_tbl.scrollToItem(self.ui.inv_tbl.item(target_row, 0), QAbstractItemView.PositionAtTop)

    def _filter_inventory_rows(self):
        """Скрывает строки описи, не подходящие под строку поиска по названию документа или номеру листа."""
        q = self.ui.inv_search_ed.text().strip().lower()
        for r in range(self.ui.inv_tbl.rowCount()):
            if not q:
                self.ui.inv_tbl.setRowHidden(r, False)
                continue
            title_txt = (self.ui.inv_tbl.item(r, 2).text() if self.ui.inv_tbl.item(r, 2) else "").lower()
            pages_txt = (self.ui.inv_tbl.item(r, 4).text() if self.ui.inv_tbl.item(r, 4) else "").lower()
            info_txt = (self.ui.inv_tbl.item(r, 5).text() if self.ui.inv_tbl.item(r, 5) else "").lower()
            self.ui.inv_tbl.setRowHidden(r, not (q in title_txt or q in pages_txt or q in info_txt))

    def _reload_files_tree(self):
        """Отображает дерево каталогов и файлов уголовного дела на вкладке 9."""
        self.ui.files_tree.clear()
        root_dir = SettingsService.ensure_case_tree(self.case)
        for sub in sorted(root_dir.iterdir()):
            if not sub.is_dir():
                continue
            d_node = QTreeWidgetItem([sub.name, ""])
            self.ui.files_tree.addTopLevelItem(d_node)
            d_node.setExpanded(True)
            for f in sorted(sub.iterdir()):
                if f.is_file():
                    f_node = QTreeWidgetItem([f.name, datetime.fromtimestamp(f.stat().st_mtime).strftime("%d.%m.%Y %H:%M")])
                    f_node.setData(0, Qt.UserRole, str(f))
                    d_node.addChild(f_node)
        for f in sorted(root_dir.iterdir()):
            if f.is_file():
                f_node = QTreeWidgetItem([f.name, datetime.fromtimestamp(f.stat().st_mtime).strftime("%d.%m.%Y %H:%M")])
                f_node.setData(0, Qt.UserRole, str(f))
                self.ui.files_tree.addTopLevelItem(f_node)

    def _reload_instructions(self):
        """Отображает письменные указания руководителя СО / ОД на вкладке 10."""
        instrs = sorted([ins for ins in self.case.instructions if not ins.is_deleted], key=lambda x: x.created_at)
        self.ui.instr_tbl.blockSignals(True)
        self.ui.instr_tbl.setRowCount(len(instrs))
        for r, ins in enumerate(instrs):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if ins.is_completed else Qt.Unchecked)
            chk.setData(Qt.UserRole, ins.id)
            self.ui.instr_tbl.setItem(r, 0, chk)
            self.ui.instr_tbl.setItem(r, 1, QTableWidgetItem(ins.deadline_date.strftime("%d.%m.%Y") if ins.deadline_date else "—"))
            self.ui.instr_tbl.setItem(r, 2, QTableWidgetItem(ins.instruction_text))
            self.ui.instr_tbl.setItem(r, 3, QTableWidgetItem(ins.author.full_name if ins.author else "Руководитель"))
        self.ui.instr_tbl.blockSignals(False)

    def _require_saved(self) -> bool:
        """Проверяет, что уголовное дело сохранено перед добавлением вложенных записей."""
        if not self.case:
            QMessageBox.warning(self, "Внимание", "Сначала сохраните карточку уголовного дела.")
            return False
        return True

    def _save_main(self):
        """Создаёт новое уголовное дело или сохраняет изменения реквизитов и показателей ущерба."""
        c_num = self.ui.num_ed.text().strip()
        if not c_num:
            QMessageBox.warning(self, "Проверка", "Укажите номер уголовного дела.")
            return
        payload = {
            "case_number": c_num,
            "initiation_datetime": self.ui.init_dt.dateTime().toPyDateTime(),
            "initiation_place": self.ui.place_ed.text().strip(),
            "investigation_form": self.ui.form_cb.currentData(),
            "is_urgent_157": self.ui.urg_chk.isChecked(),
            "initiation_grounds": self.ui.grounds_ed.text().strip(),
            "short_summary": self.ui.short_ed.text().strip(),
            "full_plot": self.ui.plot_ed.toPlainText().strip(),
            "damage_amount": self.ui.dmg_sp.value(),
            "suspended_operations_amount": self.ui.susp_op_sp.value(),
            "seized_property_amount": self.ui.seized_sp.value(),
            "compensated_damage_amount": self.ui.comp_sp.value(),
        }
        if self.case is None:
            from sours.ui.episode_dialog import EpisodeDialog
            ep_dlg = EpisodeDialog(self.current_user, parent=self)
            if ep_dlg.exec_() != QDialog.Accepted or not ep_dlg.result_data:
                return
            self.case = CaseService.create_new_case(self.session, payload, ep_dlg.result_data, self.current_user)
        else:
            CaseService.update_case_main(self.session, self.case, payload, self.current_user.employee_id)
        self._reload_all()
        QMessageBox.information(self, "Сохранено", f"Уголовное дело № {self.case.case_number} сохранено.")

    def _add_inventory(self):
        """Открывает диалог добавления нового документа во внутреннюю опись дела."""
        if not self._require_saved():
            return
        from sours.ui.inventory_dialog import InventoryItemDialog
        if InventoryItemDialog(self.session, self.case, self.current_user.employee_id, parent=self).exec_() == QDialog.Accepted:
            self._reload_inventory()

    def _edit_selected_inventory(self):
        """Открывает диалог редактирования выделенной позиции описи по двойному клику или из меню."""
        row = self.ui.inv_tbl.currentRow()
        if row < 0:
            return
        item = self.session.query(CaseInventory).filter(
            CaseInventory.id == self.ui.inv_tbl.item(row, 0).data(Qt.UserRole)
        ).first()
        if not item:
            return
        from sours.ui.inventory_dialog import InventoryItemDialog
        if InventoryItemDialog(self.session, self.case, self.current_user.employee_id, edit_item=item, parent=self).exec_() == QDialog.Accepted:
            self._reload_inventory()

    def _show_inventory_context_menu(self, pos):
        """Отображает контекстное меню таблицы описи (изменить, вырезать, копировать, вставить, разрыв тома, удалить)."""
        menu = QMenu(self)
        has_sel = self.ui.inv_tbl.currentRow() >= 0
        act_edit = menu.addAction("✏️ Изменить")
        act_edit.setEnabled(has_sel)
        menu.addSeparator()
        act_cut = menu.addAction("✂️ Вырезать")
        act_cut.setEnabled(has_sel)
        act_copy = menu.addAction("📋 Копировать")
        act_copy.setEnabled(has_sel)
        act_paste = menu.addAction("📥 Вставить")
        act_paste.setEnabled(bool(self._inv_clipboard))
        menu.addSeparator()
        act_break = menu.addAction("📖 Начать новый том с этой строки / Снять разрыв")
        act_break.setEnabled(has_sel)
        menu.addSeparator()
        act_del = menu.addAction("🗑️ Удалить")
        act_del.setEnabled(has_sel)

        chosen = menu.exec_(self.ui.inv_tbl.viewport().mapToGlobal(pos))
        if chosen == act_edit:
            self._edit_selected_inventory()
        elif chosen == act_cut:
            self._copy_or_cut_inventory(cut=True)
        elif chosen == act_copy:
            self._copy_or_cut_inventory(cut=False)
        elif chosen == act_paste:
            self._paste_inventory()
        elif chosen == act_break:
            self._toggle_inventory_volume_break()
        elif chosen == act_del:
            self._delete_selected_inventory()

    def _selected_inventory_ids(self) -> list[str]:
        """Возвращает упорядоченный список ID выделенных строк описи."""
        rows = sorted({idx.row() for idx in self.ui.inv_tbl.selectionModel().selectedRows()})
        return [self.ui.inv_tbl.item(r, 0).data(Qt.UserRole) for r in rows if self.ui.inv_tbl.item(r, 0)]

    def _copy_or_cut_inventory(self, cut: bool):
        """Копирует или вырезает выделенные позиции описи во внутренний буфер обмена."""
        ids = self._selected_inventory_ids()
        if not ids:
            return
        by_id = {x.id: x for x in self.session.query(CaseInventory).filter(CaseInventory.id.in_(ids)).all()}
        self._inv_clipboard = [
            {
                "source_id": by_id[iid].id,
                "document_title": by_id[iid].document_title,
                "document_date": by_id[iid].document_date,
                "chronometry_time": by_id[iid].chronometry_time,
                "pages_count": by_id[iid].pages_count,
                "participant_id": by_id[iid].participant_id,
                "evidence_text": by_id[iid].evidence_text,
                "reference_text": by_id[iid].reference_text,
                "force_new_volume": bool(getattr(by_id[iid], "force_new_volume", False)),
            }
            for iid in ids if iid in by_id
        ]
        self._inv_cut_mode = cut

    def _paste_inventory(self):
        """Вставляет скопированные или вырезанные документы после текущей выделенной строки описи."""
        if not self._inv_clipboard:
            return
        current_ids = [self.ui.inv_tbl.item(r, 0).data(Qt.UserRole) for r in range(self.ui.inv_tbl.rowCount())]
        cur_row = self.ui.inv_tbl.currentRow()
        insert_pos = (cur_row + 1) if cur_row >= 0 else len(current_ids)

        if self._inv_cut_mode:
            cut_ids = [d["source_id"] for d in self._inv_clipboard]
            remaining = [x for x in current_ids if x not in cut_ids]
            insert_pos = min(insert_pos, len(remaining))
            merged = remaining[:insert_pos] + cut_ids + remaining[insert_pos:]
            InventoryService.apply_visual_order(self.session, self.case.id, merged)
            self._inv_clipboard.clear()
            self._inv_cut_mode = False
        else:
            new_ids: list[str] = []
            for d in self._inv_clipboard:
                clone = CaseInventory(
                    case_id=self.case.id, volume_number=1, order_number=9999,
                    force_new_volume=d["force_new_volume"], document_title=d["document_title"],
                    document_date=d["document_date"], chronometry_time=d["chronometry_time"],
                    pages_count=d["pages_count"], page_start=1, page_end=d["pages_count"],
                    participant_id=d["participant_id"], evidence_text=d["evidence_text"], reference_text=d["reference_text"],
                )
                self.session.add(clone)
                self.session.flush()
                AuditLogger.log_create(self.session, clone, self.current_user.employee_id, self.case.id)
                new_ids.append(clone.id)
            merged = current_ids[:insert_pos] + new_ids + current_ids[insert_pos:]
            InventoryService.apply_visual_order(self.session, self.case.id, merged)

        self.session.commit()
        self._reload_inventory()

    def _toggle_inventory_volume_break(self):
        """Переключает флаг принудительного начала нового тома на выбранной позиции описи."""
        row = self.ui.inv_tbl.currentRow()
        if row < 0:
            return
        item = self.session.query(CaseInventory).filter(
            CaseInventory.id == self.ui.inv_tbl.item(row, 0).data(Qt.UserRole)
        ).first()
        if item:
            item.force_new_volume = not bool(getattr(item, "force_new_volume", False))
            AuditLogger.log_update(self.session, item, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_inventory()

    def _delete_selected_inventory(self):
        """Удаляет выделенные позиции из внутренней описи дела с пересчётом томов и листов."""
        ids = self._selected_inventory_ids()
        if not ids:
            return
        if QMessageBox.question(self, "Удаление", f"Удалить выбранные позиции ({len(ids)} шт.)?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            for it in self.session.query(CaseInventory).filter(CaseInventory.id.in_(ids)).all():
                AuditLogger.soft_delete(self.session, it, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_inventory()

    def _on_inventory_reordered(self, ordered_ids: list):
        """Пересчитывает нумерацию и листы после перетаскивания строк описи."""
        InventoryService.apply_visual_order(self.session, self.case.id, ordered_ids)
        self.session.commit()
        self._reload_inventory()

    def _move_inventory(self, delta: int):
        """Сдвигает выделенную позицию описи вверх или вниз."""
        row = self.ui.inv_tbl.currentRow()
        if row < 0 or not (0 <= row + delta < self.ui.inv_tbl.rowCount()):
            return
        ids = [self.ui.inv_tbl.item(r, 0).data(Qt.UserRole) for r in range(self.ui.inv_tbl.rowCount())]
        ids[row], ids[row + delta] = ids[row + delta], ids[row]
        self._on_inventory_reordered(ids)
        self.ui.inv_tbl.selectRow(row + delta)

    def _gen_inventory_doc(self):
        """Проверяет полноту заполнения и выгружает единый файл внутренней описи Word (.docx)."""
        if not self._require_saved():
            return
        warnings = InventoryService.validate_completeness(self.session, case_id=self.case.id)
        if warnings:
            ans = QMessageBox.question(
                self, "Контроль полноты описи",
                "Обнаружены незаполненные реквизиты:\n\n" + "\n".join(warnings[:10]) + "\n\nПродолжить выгрузку описи?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
        out = CaseSpecialDocsService.generate_inventory_docx(self.session, self.case)
        self._reload_files_tree()
        open_file_in_os(out)

    def _open_single_generator(self):
        if self._require_saved():
            from sours.ui.generator_window import DocumentGeneratorWindow
            DocumentGeneratorWindow(self.case, self.current_user, parent=self).exec_()
            self._reload_files_tree()

    def _open_batch_generator(self):
        if self._require_saved():
            from sours.ui.batch_generator_window import BatchDocumentGeneratorWindow
            BatchDocumentGeneratorWindow(self.case, self.current_user, parent=self).exec_()
            self._reload_files_tree()

    def _open_char_requests(self):
        if self._require_saved():
            from sours.ui.character_request_dialog import CharacterRequestDialog
            CharacterRequestDialog(self.case, self.current_user, parent=self).exec_()
            self._reload_files_tree()

    def _add_decision(self):
        """Регистрирует процессуальное решение по сроку, ст. 208 или ст. 211 УПК РФ."""
        if not self._require_saved():
            return
        from sours.ui.decision_dialog import DecisionDialog
        dlg = DecisionDialog(self.case, parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            CaseService.add_decision(self.session, self.case, dlg.result_data, self.current_user.employee_id)
            self._reload_all()

    def _join_cases(self):
        """Открывает диалог соединения двух уголовных дел в одно производство (ст. 153 УПК РФ)."""
        if not self._require_saved():
            return
        other_cases = (
            self.session.query(CriminalCase)
            .filter(
                CriminalCase.is_deleted.is_(False),
                CriminalCase.status == "in_progress",
                CriminalCase.id != self.case.id,
            )
            .order_by(CriminalCase.case_number.asc())
            .all()
        )
        if not other_cases:
            QMessageBox.information(self, "Соединение дел", "Нет других уголовных дел в производстве.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Соединение уголовных дел (ст. 153 УПК РФ)")
        f = QFormLayout(dlg)
        cb = QComboBox()
        for c in other_cases:
            cb.addItem(f"УД № {c.case_number} — {c.short_summary[:40]}", c.id)
        dt_ed = QDateEdit(QDate.currentDate())
        dt_ed.setCalendarPopup(True)
        ok_b = QPushButton("🔗 Соединить дела")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Присоединяемое УД:", cb)
        f.addRow("Дата постановления:", dt_ed)
        f.addRow("", ok_b)
        if dlg.exec_() == QDialog.Accepted and cb.currentData():
            qd = dt_ed.date()
            CaseService.join_cases(
                self.session,
                self.case.id,
                cb.currentData(),
                date(qd.year(), qd.month(), qd.day()),
                self.current_user.employee_id,
            )
            self._reload_all()

    def _transfer_157(self):
        """Оформляет направление дела по подследственности после неотложных следственных действий (ст. 157 УПК РФ)."""
        if self._require_saved():
            CaseService.transfer_case_by_jurisdiction(
                self.session,
                self.case,
                "Направлено по подследственности в порядке ч. 3 ст. 157 УПК РФ",
                self.current_user.employee_id,
            )
            self._reload_all()

    def _add_episode(self):
        """Добавляет эпизод преступной деятельности в уголовное дело."""
        if not self._require_saved():
            return
        from sours.ui.episode_dialog import EpisodeDialog
        dlg = EpisodeDialog(self.current_user, parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            CaseService.add_episode(self.session, self.case, dlg.result_data, self.current_user.employee_id)
            self._reload_all()

    def _add_participant(self):
        """Добавляет участника уголовного процесса."""
        if not self._require_saved():
            return
        from sours.ui.participant_dialog import ParticipantDialog
        dlg = ParticipantDialog(material_mode=False, parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.save_participant(
                self.session,
                None,
                dlg.result_data,
                self.current_user.employee_id,
                case_id=self.case.id,
            )
            self._reload_all()

    def _edit_participant(self):
        """Редактирует карточку выбранного участника дела."""
        row = self.ui.part_tbl.currentRow()
        if row < 0:
            return
        pid = self.ui.part_tbl.item(row, 0).data(Qt.UserRole)
        from sours.models.participant import Participant
        part = self.session.query(Participant).filter(Participant.id == pid).first()
        if not part:
            return
        from sours.ui.participant_dialog import ParticipantDialog
        dlg = ParticipantDialog(participant=part, material_mode=False, parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.save_participant(
                self.session,
                part,
                dlg.result_data,
                self.current_user.employee_id,
                case_id=self.case.id,
            )
            self._reload_all()

    def _add_inspection(self):
        """Регистрирует протокол следственного осмотра по делу."""
        if not self._require_saved():
            return
        from sours.ui.inspection_dialog import InspectionDialog
        dlg = InspectionDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.add_inspection(
                self.session,
                dlg.result_data,
                self.current_user.employee_id,
                case_id=self.case.id,
            )
            self._reload_all()

    def _add_examination(self):
        """Регистрирует постановление о назначении судебной экспертизы или ведомственный запрос."""
        if not self._require_saved():
            return
        from sours.ui.examination_dialog import ExaminationDialog
        dlg = ExaminationDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.add_examination(
                self.session,
                self.case.id,
                dlg.result_data,
                self.current_user.employee_id,
            )
            self._reload_all()

    def _add_evidence(self):
        """Регистрирует вещественное доказательство по делу."""
        if not self._require_saved():
            return
        from sours.ui.evidence_registry_window import EvidenceItemDialog
        dlg = EvidenceItemDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            ParticipantAndEvidenceService.save_evidence(
                self.session,
                None,
                dlg.result_data,
                self.current_user.employee_id,
                case_id=self.case.id,
            )
            self._reload_all()

    def _add_work_plan(self):
        """Добавляет пункт плана расследования по делу."""
        if not self._require_saved():
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Новый пункт плана расследования")
        dlg.resize(520, 220)
        f = QFormLayout(dlg)
        title_ed = QLineEdit()
        dt_ed = QDateTimeEdit(QDateTime.currentDateTime())
        dt_ed.setCalendarPopup(True)
        room_ed = QLineEdit()
        ok_b = QPushButton("💾 Добавить в план")
        ok_b.setObjectName("successBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Следственное действие *:", title_ed)
        f.addRow("Дата и время:", dt_ed)
        f.addRow("Кабинет / место:", room_ed)
        f.addRow("", ok_b)
        if dlg.exec_() == QDialog.Accepted and title_ed.text().strip():
            wp = WorkPlan(
                case_id=self.case.id,
                action_title=title_ed.text().strip(),
                scheduled_datetime=dt_ed.dateTime().toPyDateTime(),
                duration_minutes=60,
                assignee_id=self.current_user.employee_id,
                room_number=room_ed.text().strip() or None,
                is_completed=False,
            )
            self.session.add(wp)
            self.session.flush()
            AuditLogger.log_create(self.session, wp, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_all()

    def _on_plan_check_changed(self, item: QTableWidgetItem):
        """Обновляет статус выполнения пункта плана расследования."""
        if item.column() != 0:
            return
        wp = self.session.query(WorkPlan).filter(WorkPlan.id == item.data(Qt.UserRole)).first()
        if wp:
            wp.is_completed = (item.checkState() == Qt.Checked)
            AuditLogger.log_update(self.session, wp, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_all()

    def _gen_cover(self):
        """Формирует обложку уголовного дела в формате .docx."""
        if self._require_saved():
            out = CaseSpecialDocsService.generate_cover_docx(self.session, self.case)
            self._reload_files_tree()
            open_file_in_os(out)

    def _gen_chronometry(self):
        """Формирует хронометраж расследования в формате .docx."""
        if self._require_saved():
            out = CaseSpecialDocsService.generate_chronometry_docx(self.session, self.case)
            self._reload_files_tree()
            open_file_in_os(out)

    def _gen_court_refs(self):
        """Формирует свод доказательств и справки в суд в формате .docx."""
        if self._require_saved():
            out = ReportService.generate_court_references_docx(self.session, self.case)
            self._reload_files_tree()
            open_file_in_os(out)

    def _open_tree_file(self):
        """Открывает выбранный файл из дерева каталогов дела в программе по умолчанию."""
        curr = self.ui.files_tree.currentItem()
        if curr and curr.data(0, Qt.UserRole):
            open_file_in_os(curr.data(0, Qt.UserRole))

    def _add_instruction(self):
        """Добавляет письменное указание руководителя СО / ОД по делу."""
        if not self._require_saved():
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Новое указание руководителя по уголовному делу")
        dlg.resize(520, 240)
        f = QFormLayout(dlg)
        txt_ed = QTextEdit()
        dl_ed = QDateEdit(QDate.currentDate().addDays(7))
        dl_ed.setCalendarPopup(True)
        ok_b = QPushButton("💾 Поставить на контроль")
        ok_b.setObjectName("primaryBtn")
        ok_b.clicked.connect(dlg.accept)
        f.addRow("Содержание указания *:", txt_ed)
        f.addRow("Срок исполнения:", dl_ed)
        f.addRow("", ok_b)
        if dlg.exec_() == QDialog.Accepted and txt_ed.toPlainText().strip():
            qd = dl_ed.date()
            ins = SupervisorInstruction(
                case_id=self.case.id,
                author_id=self.current_user.employee_id,
                instruction_text=txt_ed.toPlainText().strip(),
                deadline_date=date(qd.year(), qd.month(), qd.day()),
                is_completed=False,
            )
            self.session.add(ins)
            self.session.flush()
            AuditLogger.log_create(self.session, ins, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_instructions()

    def _on_instr_check_changed(self, item: QTableWidgetItem):
        """Отмечает исполнение письменного указания руководителя."""
        if item.column() != 0:
            return
        ins = self.session.query(SupervisorInstruction).filter(
            SupervisorInstruction.id == item.data(Qt.UserRole)
        ).first()
        if ins:
            ins.is_completed = (item.checkState() == Qt.Checked)
            AuditLogger.log_update(self.session, ins, self.current_user.employee_id, self.case.id)
            self.session.commit()
