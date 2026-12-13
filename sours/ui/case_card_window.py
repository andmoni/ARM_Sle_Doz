#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import datetime, date
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QLineEdit, QDateTimeEdit, QComboBox, QCheckBox,
    QTextEdit, QPushButton, QTableWidgetItem, QMessageBox, QDateEdit
)
from PyQt5.QtGui import QColor, QBrush, QFont
from PyQt5.QtCore import Qt, QDateTime, QDate

from sours.core.audit_logger import AuditLogger
from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.work_plan import WorkPlan
from sours.models.supervisor_instruction import SupervisorInstruction
from sours.services.case_service import CaseService
from sours.services.participant_service import ParticipantAndEvidenceService, STORAGE_CATEGORY_LABELS
from sours.services.inventory_service import InventoryService
from sours.services.case_special_docs import CaseSpecialDocsService
from sours.services.report_service import ReportService
from sours.services.docx_helper import DocxHelper
from sours.ui.case_card_window_ui import Ui_CaseCardWindow
from sours.ui.ui_helpers import configure_table, open_file_in_os

class CaseCardWindow(QDialog):
    """Карточка уголовного дела (10 вкладок) на базе скомпилированного макета Ui_CaseCardWindow."""

    def __init__(self, case_id: str | None, current_user: User, parent=None):
        super().__init__(parent)
        self.ui = Ui_CaseCardWindow()
        self.ui.setupUi(self)

        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()
        self.case = (
            self.session.query(CriminalCase).filter(CriminalCase.id == case_id).first()
            if case_id else None
        )

        self.setWindowTitle(
            f"Уголовное дело № {self.case.case_number}" if self.case else "Возбуждение нового уголовного дела"
        )
        self._bind_controls()
        if self.case:
            self._reload_all()

    def _bind_controls(self):
        """Настраивает виджеты, автоширину всех 9 таблиц и привязывает сигналы формы."""
        self.ui.info_banner.setStyleSheet(
            "background-color: #EFF6FF; color: #1E3A8A; padding: 8px 12px; "
            "border: 1px solid #BFDBFE; border-radius: 6px; font-weight: bold;"
        )
        self.ui.dmg_ratio_lbl.setStyleSheet("font-weight: bold; color: #15803D;")
        self.ui.plan_progress_lbl.setStyleSheet("font-weight: bold; color: #1E3A8A;")
        self.ui.init_dt.setDateTime(QDateTime.currentDateTime())

        for label, code in (
            ("Предварительное следствие (2 мес.)", "preliminary_investigation"),
            ("Дознание (30 сут.)", "inquiry"),
            ("Дознание в сокращённой форме (15 сут.)", "short_inquiry"),
        ):
            self.ui.form_cb.addItem(label, code)

        for sp in (self.ui.dmg_sp, self.ui.susp_ops_sp, self.ui.seized_sp, self.ui.comp_sp):
            sp.setRange(0.0, 999_999_999_999.99)
            sp.setDecimals(2)
            sp.setSingleStep(1000.0)
            sp.setGroupSeparatorShown(True)
            sp.setSuffix(" руб.")
            sp.valueChanged.connect(self._update_damage_ratio)

        # Настройка всех таблиц с автоматической подгонкой заголовков
        configure_table(self.ui.dec_tbl, ["Дата", "Решение", "Основание (ст. УПК)", "Новый срок", "Примечание"], stretch_col=4, selectable_rows=False)
        configure_table(self.ui.ep_tbl, ["№ КУСП", "Дата КУСП", "Заявитель", "Квалификация (УК РФ)", "Тяжесть", "Срок давности"], stretch_col=3, selectable_rows=False)
        configure_table(self.ui.part_tbl, ["Статус", "ФИО", "Дата рожд.", "Адрес", "Мера пресечения", "Срок меры"], stretch_col=1, selectable_rows=False)
        configure_table(self.ui.insp_tbl, ["Вид осмотра", "Дата и время", "Место проведения", "Результаты"], stretch_col=3, selectable_rows=False)
        configure_table(self.ui.exam_tbl, ["Вид (Экспертиза / Запрос)", "Наименование", "Учреждение", "Дата направления", "Плановый срок ответа", "Статус"], stretch_col=1, selectable_rows=False)
        configure_table(self.ui.ev_tbl, ["Наименование объекта", "Категория хранения", "Детали места", "Статус"], stretch_col=0, selectable_rows=False)
        configure_table(self.ui.plan_tbl, ["Вып.", "Запланированная дата и время", "Запланированное мероприятие", "Исполнитель"], stretch_col=2)
        configure_table(self.ui.inv_tbl, ["Том", "№ п/п", "Наименование документа", "Дата", "Листы", "Доказательство / Справка"], stretch_col=2)
        configure_table(self.ui.doc_tbl, ["Дата изменения", "Файл в папке дела", "Каталог", "Размер (байт)"], stretch_col=1, selectable_rows=False)
        configure_table(self.ui.instr_tbl, ["Вып.", "Срок исполнения", "Содержание указания", "Кто дал указание", "Статус"], stretch_col=2, selectable_rows=False)

        self.ui.btn_save.clicked.connect(self._save_case)
        self.ui.btn_gen.clicked.connect(self._open_doc_gen)
        self.ui.btn_batch.clicked.connect(self._open_batch_gen)
        self.ui.btn_char.clicked.connect(self._open_char_requests)
        self.ui.btn_dec.clicked.connect(self._add_decision)
        self.ui.btn_join.clicked.connect(self._join_case)

        self.ui.btn_ep.clicked.connect(self._add_episode)
        self.ui.btn_p_add.clicked.connect(self._add_participant)
        self.ui.btn_p_ed.clicked.connect(self._edit_participant)
        self.ui.part_tbl.doubleClicked.connect(self._edit_participant)
        self.ui.btn_insp.clicked.connect(self._add_inspection)
        self.ui.btn_ex.clicked.connect(self._add_examination)
        self.ui.btn_ex_done.clicked.connect(self._complete_examination)
        self.ui.btn_ev.clicked.connect(self._add_evidence)

        self.ui.btn_add_wp.clicked.connect(lambda: self._open_work_plan_dialog(None))
        self.ui.btn_edit_wp.clicked.connect(self._edit_work_plan_item)
        self.ui.btn_del_wp.clicked.connect(self._delete_work_plan_item)
        self.ui.btn_exp_wp.clicked.connect(self._export_work_plan_docx)
        self.ui.plan_tbl.itemChanged.connect(self._on_plan_check_changed)
        self.ui.plan_tbl.doubleClicked.connect(self._edit_work_plan_item)

        self.ui.btn_add_inv.clicked.connect(self._add_inventory)
        self.ui.btn_up_inv.clicked.connect(lambda: self._move_inventory(-1))
        self.ui.btn_dn_inv.clicked.connect(lambda: self._move_inventory(1))
        self.ui.btn_recalc.clicked.connect(self._recalc_inventory)
        self.ui.inv_tbl.rows_reordered.connect(self._on_inventory_reordered)

        self.ui.btn_cov.clicked.connect(self._gen_cover)
        self.ui.btn_inv_doc.clicked.connect(self._gen_inventory_doc)
        self.ui.btn_chr.clicked.connect(self._gen_chronometry)
        self.ui.btn_ref.clicked.connect(self._gen_court_ref)
        self.ui.doc_tbl.doubleClicked.connect(self._open_selected_file)

        self.ui.btn_add_ins.setEnabled(self.current_user.role in ("chief", "admin"))
        self.ui.btn_add_ins.clicked.connect(self._add_supervisor_instruction)
        self.ui.instr_tbl.itemChanged.connect(self._on_instruction_toggled)

    def _update_damage_ratio(self):
        """Пересчитывает общую сумму обеспечения и возмещения ущерба в процентах."""
        dmg = self.ui.dmg_sp.value()
        total_sec = self.ui.susp_ops_sp.value() + self.ui.seized_sp.value() + self.ui.comp_sp.value()
        pct = round((total_sec / dmg) * 100, 1) if dmg > 0 else 0.0
        self.ui.dmg_ratio_lbl.setText(f"Обеспечено / возмещено: {total_sec:,.2f} руб. ({pct}%)".replace(",", " "))

    def _reload_all(self):
        """Загружает все данные уголовного дела во вкладки с русскоязычной локализацией статусов."""
        if not self.case:
            return
        self.session.refresh(self.case)
        self.setWindowTitle(f"Уголовное дело № {self.case.case_number}")

        status_ru = LabelsRu.case_status(self.case.status)
        form_ru = LabelsRu.investigation_form(self.case.investigation_form)
        dl_s = self.case.current_deadline.strftime("%d.%m.%Y") if self.case.current_deadline else "—"
        self.ui.info_banner.setText(
            f"УД № {self.case.case_number} | Статус: {status_ru} | Форма: {form_ru} | Срок до: {dl_s}"
        )

        self.ui.num_ed.setText(self.case.case_number)
        self.ui.init_dt.setDateTime(QDateTime(self.case.initiation_datetime))
        self.ui.place_ed.setText(self.case.initiation_place)
        self.ui.grounds_ed.setText(self.case.initiation_grounds or "")
        idx_f = self.ui.form_cb.findData(self.case.investigation_form)
        if idx_f >= 0:
            self.ui.form_cb.setCurrentIndex(idx_f)
        self.ui.urgent_chk.setChecked(bool(self.case.is_urgent_157))
        self.ui.sum_ed.setText(self.case.short_summary)
        self.ui.plot_ed.setPlainText(self.case.full_plot or "")

        self.ui.dmg_sp.setValue(float(self.case.damage_amount or 0.0))
        self.ui.susp_ops_sp.setValue(float(self.case.suspended_operations_amount or 0.0))
        self.ui.seized_sp.setValue(float(self.case.seized_property_amount or 0.0))
        self.ui.comp_sp.setValue(float(self.case.compensated_damage_amount or 0.0))
        self._update_damage_ratio()

        decs = sorted([d for d in self.case.decisions if not d.is_deleted], key=lambda x: x.decision_date)
        self.ui.dec_tbl.setRowCount(len(decs))
        for r, d in enumerate(decs):
            self.ui.dec_tbl.setItem(r, 0, QTableWidgetItem(d.decision_date.strftime("%d.%m.%Y")))
            self.ui.dec_tbl.setItem(r, 1, QTableWidgetItem(LabelsRu.decision_type(d.decision_type)))
            self.ui.dec_tbl.setItem(r, 2, QTableWidgetItem(d.grounds_article or LabelsRu.suspension_clause(d.suspension_clause)))
            self.ui.dec_tbl.setItem(r, 3, QTableWidgetItem(d.new_deadline_date.strftime("%d.%m.%Y") if d.new_deadline_date else "—"))
            self.ui.dec_tbl.setItem(r, 4, QTableWidgetItem(d.notes or ""))

        eps = [e for e in self.case.episodes if not e.is_deleted]
        self.ui.ep_tbl.setRowCount(len(eps))
        for r, e in enumerate(eps):
            self.ui.ep_tbl.setItem(r, 0, QTableWidgetItem(e.kusp_number))
            self.ui.ep_tbl.setItem(r, 1, QTableWidgetItem(e.kusp_date.strftime("%d.%m.%Y") if e.kusp_date else "—"))
            self.ui.ep_tbl.setItem(r, 2, QTableWidgetItem(e.applicant or "—"))
            self.ui.ep_tbl.setItem(r, 3, QTableWidgetItem(e.uk_qualification))
            self.ui.ep_tbl.setItem(r, 4, QTableWidgetItem(e.crime_severity or "—"))
            self.ui.ep_tbl.setItem(r, 5, QTableWidgetItem(e.statute_of_limitations_date.strftime("%d.%m.%Y") if e.statute_of_limitations_date else "—"))

        parts = [p for p in self.case.participants if not p.is_deleted]
        self.ui.part_tbl.setRowCount(len(parts))
        for r, p in enumerate(parts):
            it0 = QTableWidgetItem(LabelsRu.participant_role(p.role_type))
            it0.setData(Qt.UserRole, p.id)
            self.ui.part_tbl.setItem(r, 0, it0)
            self.ui.part_tbl.setItem(r, 1, QTableWidgetItem(p.full_name))
            self.ui.part_tbl.setItem(r, 2, QTableWidgetItem(p.birth_date.strftime("%d.%m.%Y") if p.birth_date else "—"))
            self.ui.part_tbl.setItem(r, 3, QTableWidgetItem(p.priority_address))
            self.ui.part_tbl.setItem(r, 4, QTableWidgetItem(p.preventive_measure or "—"))
            self.ui.part_tbl.setItem(r, 5, QTableWidgetItem(p.measure_deadline.strftime("%d.%m.%Y") if p.measure_deadline else "—"))

        insps = [i for i in self.case.inspections if not i.is_deleted]
        self.ui.insp_tbl.setRowCount(len(insps))
        for r, i in enumerate(insps):
            self.ui.insp_tbl.setItem(r, 0, QTableWidgetItem(i.inspection_type))
            self.ui.insp_tbl.setItem(r, 1, QTableWidgetItem(i.inspection_datetime.strftime("%d.%m.%Y %H:%M")))
            self.ui.insp_tbl.setItem(r, 2, QTableWidgetItem(i.location))
            self.ui.insp_tbl.setItem(r, 3, QTableWidgetItem(i.summary or ""))

        exams = [ex for ex in self.case.examinations if not ex.is_deleted]
        self.ui.exam_tbl.setRowCount(len(exams))
        today_d = date.today()
        for r, ex in enumerate(exams):
            kind_ru = "Ведомственный запрос" if getattr(ex, "request_type", "examination") == "request" else "Судебная экспертиза"
            it0 = QTableWidgetItem(kind_ru)
            it0.setData(Qt.UserRole, ex.id)
            self.ui.exam_tbl.setItem(r, 0, it0)
            self.ui.exam_tbl.setItem(r, 1, QTableWidgetItem(ex.exam_type))
            self.ui.exam_tbl.setItem(r, 2, QTableWidgetItem(ex.institution or "—"))
            self.ui.exam_tbl.setItem(r, 3, QTableWidgetItem(ex.appointment_date.strftime("%d.%m.%Y") if ex.appointment_date else "—"))
            self.ui.exam_tbl.setItem(r, 4, QTableWidgetItem(ex.expected_date.strftime("%d.%m.%Y") if ex.expected_date else "—"))
            self.ui.exam_tbl.setItem(r, 5, QTableWidgetItem(LabelsRu.exam_status(ex.status)))
            if ex.status != "completed" and ex.expected_date and ex.expected_date <= today_d:
                for c_idx in range(6):
                    self.ui.exam_tbl.item(r, c_idx).setBackground(QBrush(QColor("#FEE2E2")))

        evs = [ev for ev in self.case.evidence if not ev.is_deleted]
        self.ui.ev_tbl.setRowCount(len(evs))
        for r, ev in enumerate(evs):
            self.ui.ev_tbl.setItem(r, 0, QTableWidgetItem(ev.item_name))
            self.ui.ev_tbl.setItem(r, 1, QTableWidgetItem(STORAGE_CATEGORY_LABELS.get(ev.storage_category, ev.storage_category)))
            self.ui.ev_tbl.setItem(r, 2, QTableWidgetItem(ev.storage_location_detail or "—"))
            self.ui.ev_tbl.setItem(r, 3, QTableWidgetItem(LabelsRu.evidence_status(ev.status)))

        self._reload_work_plan()
        self._reload_inventory()
        self._reload_files()
        self._reload_instructions()

    def _reload_work_plan(self):
        """Заполняет вкладку '7. План расследования'."""
        plans = sorted([wp for wp in self.case.work_plans if not wp.is_deleted], key=lambda x: x.scheduled_datetime)
        total = len(plans)
        done = sum(1 for wp in plans if wp.is_completed)
        pct = round((done / total) * 100) if total > 0 else 0
        self.ui.plan_progress_lbl.setText(f"Выполнено: {done} из {total} ({pct}%)")

        self.ui.plan_tbl.blockSignals(True)
        self.ui.plan_tbl.setRowCount(total)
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

            self.ui.plan_tbl.setItem(r, 0, chk)
            self.ui.plan_tbl.setItem(r, 1, QTableWidgetItem(wp.scheduled_datetime.strftime("%d.%m.%Y %H:%M")))
            self.ui.plan_tbl.setItem(r, 2, title_it)
            self.ui.plan_tbl.setItem(r, 3, QTableWidgetItem(wp.assignee.full_name if wp.assignee else "—"))
        self.ui.plan_tbl.blockSignals(False)

    def _reload_inventory(self):
        """Заполняет таблицу внутренней описи томов."""
        InventoryService.recalculate_all_volumes(self.session, self.case.id)
        self.session.commit()
        items = sorted([it for it in self.case.inventory_items if not it.is_deleted], key=lambda x: (x.volume_number, x.order_number))
        self.ui.inv_tbl.setRowCount(len(items))
        for r, it in enumerate(items):
            it_v = QTableWidgetItem(str(it.volume_number))
            it_v.setData(Qt.UserRole, it.id)
            self.ui.inv_tbl.setItem(r, 0, it_v)
            self.ui.inv_tbl.setItem(r, 1, QTableWidgetItem(str(it.order_number)))
            self.ui.inv_tbl.setItem(r, 2, QTableWidgetItem(it.document_title))
            self.ui.inv_tbl.setItem(r, 3, QTableWidgetItem(it.document_date.strftime("%d.%m.%Y") if it.document_date else "—"))
            self.ui.inv_tbl.setItem(r, 4, QTableWidgetItem(f"{it.page_start}-{it.page_end} ({it.pages_count} л.)"))
            self.ui.inv_tbl.setItem(r, 5, QTableWidgetItem(it.evidence_text or it.reference_text or ""))

    def _reload_files(self):
        """Сканирует папку уголовного дела на диске и выводит список файлов."""
        case_dir = SettingsService.ensure_case_tree(self.case)
        files = sorted([f for f in case_dir.rglob("*") if f.is_file()], key=lambda x: x.stat().st_mtime, reverse=True)
        self.ui.doc_tbl.setRowCount(len(files))
        for r, f in enumerate(files):
            it_dt = QTableWidgetItem(datetime.fromtimestamp(f.stat().st_mtime).strftime("%d.%m.%Y %H:%M"))
            it_dt.setData(Qt.UserRole, str(f))
            rel_dir = f.parent.relative_to(case_dir).as_posix()
            self.ui.doc_tbl.setItem(r, 0, it_dt)
            self.ui.doc_tbl.setItem(r, 1, QTableWidgetItem(f.name))
            self.ui.doc_tbl.setItem(r, 2, QTableWidgetItem("Корневая папка дела" if rel_dir == "." else rel_dir))
            self.ui.doc_tbl.setItem(r, 3, QTableWidgetItem(str(f.stat().st_size)))

    def _reload_instructions(self):
        """Заполняет вкладку '10. Указания руководителя'."""
        instrs = sorted([x for x in self.case.instructions if not x.is_deleted], key=lambda x: x.created_at)
        self.ui.instr_tbl.blockSignals(True)
        self.ui.instr_tbl.setRowCount(len(instrs))
        for r, ins in enumerate(instrs):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if ins.is_completed else Qt.Unchecked)
            chk.setData(Qt.UserRole, ins.id)
            self.ui.instr_tbl.setItem(r, 0, chk)
            self.ui.instr_tbl.setItem(r, 1, QTableWidgetItem(ins.due_date.strftime("%d.%m.%Y") if ins.due_date else "—"))
            self.ui.instr_tbl.setItem(r, 2, QTableWidgetItem(ins.instruction_text))
            self.ui.instr_tbl.setItem(r, 3, QTableWidgetItem(ins.author.full_name if ins.author else "Руководитель"))
            self.ui.instr_tbl.setItem(r, 4, QTableWidgetItem("Исполнено" if ins.is_completed else "На контроле"))
        self.ui.instr_tbl.blockSignals(False)

    def _save_case(self):
        """Создаёт новое уголовное дело или сохраняет изменения в существующем деле."""
        num = self.ui.num_ed.text().strip()
        summary = self.ui.sum_ed.text().strip()
        if not num or not summary:
            QMessageBox.warning(self, "Проверка", "Укажите номер уголовного дела и краткую фабулу.")
            return

        payload = {
            "case_number": num,
            "initiation_datetime": self.ui.init_dt.dateTime().toPyDateTime(),
            "initiation_place": self.ui.place_ed.text().strip() or "г. Владивосток",
            "initiation_grounds": self.ui.grounds_ed.text().strip(),
            "investigation_form": self.ui.form_cb.currentData(),
            "is_urgent_157": self.ui.urgent_chk.isChecked(),
            "short_summary": summary,
            "full_plot": self.ui.plot_ed.toPlainText().strip(),
            "damage_amount": self.ui.dmg_sp.value(),
            "suspended_operations_amount": self.ui.susp_ops_sp.value(),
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
            CaseService.save_case(self.session, self.case, payload, self.current_user.employee_id)

        self._reload_all()
        QMessageBox.information(self, "Сохранено", f"Данные уголовного дела № {self.case.case_number} сохранены.")

    def _require_saved_case(self) -> bool:
        if self.case is None:
            QMessageBox.warning(self, "Внимание", "Сначала сохраните карточку уголовного дела.")
            return False
        return True

    def _add_episode(self):
        if not self._require_saved_case():
            return
        from sours.ui.episode_dialog import EpisodeDialog
        dlg = EpisodeDialog(self.current_user, parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            CaseService.add_episode(self.session, self.case, dlg.result_data, self.current_user.employee_id)
            self._reload_all()

    def _add_participant(self):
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
        row = self.ui.part_tbl.currentRow()
        if row < 0 or not self._require_saved_case():
            return
        pid = self.ui.part_tbl.item(row, 0).data(Qt.UserRole)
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
        row = self.ui.exam_tbl.currentRow()
        if row < 0 or not self._require_saved_case():
            return
        ex_id = self.ui.exam_tbl.item(row, 0).data(Qt.UserRole)
        from sours.models.examination import Examination
        ex = self.session.query(Examination).filter(Examination.id == ex_id).first()
        if ex:
            ex.status = "completed"
            ex.conclusion_date = date.today()
            AuditLogger.log_update(self.session, ex, self.current_user.employee_id, self.case.id)
            self.session.commit()
            self._reload_all()

    def _add_evidence(self):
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
        if not self._require_saved_case():
            return
        from sours.ui.decision_dialog import DecisionDialog
        dlg = DecisionDialog(self.case, parent=self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_data:
            CaseService.add_decision(self.session, self.case, dlg.result_data, self.current_user.employee_id)
            self._reload_all()

    def _join_case(self):
        if not self._require_saved_case():
            return
        others = self.session.query(CriminalCase).filter(
            CriminalCase.is_deleted.is_(False), CriminalCase.status == "in_progress", CriminalCase.id != self.case.id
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

    def _edit_work_plan_item(self):
        row = self.ui.plan_tbl.currentRow()
        if row >= 0:
            wp = self.session.query(WorkPlan).filter(WorkPlan.id == self.ui.plan_tbl.item(row, 0).data(Qt.UserRole)).first()
            if wp:
                self._open_work_plan_dialog(wp)

    def _delete_work_plan_item(self):
        row = self.ui.plan_tbl.currentRow()
        if row >= 0:
            wp = self.session.query(WorkPlan).filter(WorkPlan.id == self.ui.plan_tbl.item(row, 0).data(Qt.UserRole)).first()
            if wp:
                AuditLogger.soft_delete(self.session, wp, self.current_user.employee_id, self.case.id)
                self.session.commit()
                self._reload_work_plan()

    def _export_work_plan_docx(self):
        """Выгружает план расследования по делу в документ Word (.docx)."""
        if not self._require_saved_case():
            return
        doc = DocxHelper.create_centered_doc(f"ПЛАН РАССЛЕДОВАНИЯ\nпо уголовному делу № {self.case.case_number}")
        plans = sorted([x for x in self.case.work_plans if not x.is_deleted], key=lambda x: x.scheduled_datetime)
        rows_data = [
            [str(idx), wp.scheduled_datetime.strftime("%d.%m.%Y"), wp.action_title, "Выполнено" if wp.is_completed else "В работе"]
            for idx, wp in enumerate(plans, 1)
        ]
        DocxHelper.add_grid_table(doc, ["№ п/п", "Срок", "Запланированное мероприятие", "Статус"], rows_data)
        out_p = SettingsService.ensure_case_tree(self.case) / f"План_расследования_{SettingsService.sanitize_folder_name(self.case.case_number)}.docx"
        DocxHelper.finalize_and_save(doc, out_p, is_table_doc=True)
        QMessageBox.information(self, "План выгружен", f"Файл сохранён:\n{out_p}")
        open_file_in_os(out_p)

    def _add_inventory(self):
        if not self._require_saved_case():
            return
        from sours.ui.inventory_dialog import InventoryItemDialog
        if InventoryItemDialog(self.session, self.case, self.current_user.employee_id, parent=self).exec_() == QDialog.Accepted:
            self._reload_inventory()

    def _on_inventory_reordered(self, ordered_ids: list):
        InventoryService.apply_visual_order(self.session, self.case.id, ordered_ids)
        self.session.commit()
        self._reload_inventory()

    def _move_inventory(self, delta: int):
        row = self.ui.inv_tbl.currentRow()
        if row < 0 or not (0 <= row + delta < self.ui.inv_tbl.rowCount()):
            return
        ids = [self.ui.inv_tbl.item(r, 0).data(Qt.UserRole) for r in range(self.ui.inv_tbl.rowCount())]
        ids[row], ids[row + delta] = ids[row + delta], ids[row]
        self._on_inventory_reordered(ids)
        self.ui.inv_tbl.selectRow(row + delta)

    def _recalc_inventory(self):
        if self._require_saved_case():
            self._reload_inventory()

    def _add_supervisor_instruction(self):
        if not self._require_saved_case():
            return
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
                self.session, self.case, txt_ed.toPlainText().strip(),
                date(qd.year(), qd.month(), qd.day()), self.current_user.employee_id
            )
            self._reload_all()

    def _on_instruction_toggled(self, item: QTableWidgetItem):
        if item.column() != 0:
            return
        ins = self.session.query(SupervisorInstruction).filter(SupervisorInstruction.id == item.data(Qt.UserRole)).first()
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
        if self._require_saved_case():
            from sours.ui.generator_window import DocumentGeneratorWindow
            DocumentGeneratorWindow(self.case, self.current_user, parent=self).exec_()
            self._reload_files()

    def _open_batch_gen(self):
        if self._require_saved_case():
            from sours.ui.batch_generator_window import BatchDocumentGeneratorWindow
            BatchDocumentGeneratorWindow(self.case, self.current_user, parent=self).exec_()
            self._reload_files()

    def _open_char_requests(self):
        if self._require_saved_case():
            from sours.ui.character_request_dialog import CharacterRequestDialog
            CharacterRequestDialog(self.case, self.current_user, parent=self).exec_()
            self._reload_files()

    def _gen_cover(self):
        if self._require_saved_case():
            out = CaseSpecialDocsService.generate_cover_docx(self.session, self.case)
            self._reload_files()
            QMessageBox.information(self, "Обложка дела", f"Сформирована:\n{out}")

    def _gen_inventory_doc(self):
        if self._require_saved_case():
            out = CaseSpecialDocsService.generate_inventory_docx(self.session, self.case)
            self._reload_files()
            QMessageBox.information(self, "Внутренняя опись", f"Сформирована:\n{out}")

    def _gen_chronometry(self):
        if self._require_saved_case():
            out = CaseSpecialDocsService.generate_chronometry_docx(self.session, self.case)
            self._reload_files()
            QMessageBox.information(self, "Хронометраж", f"Сформирован:\n{out}")

    def _gen_court_ref(self):
        if self._require_saved_case():
            out = ReportService.generate_court_references_docx(self.session, self.case)
            self._reload_files()
            QMessageBox.information(self, "Свод доказательств и справки", f"Сформирован:\n{out}")

    def _open_selected_file(self):
        row = self.ui.doc_tbl.currentRow()
        if row >= 0:
            open_file_in_os(self.ui.doc_tbl.item(row, 0).data(Qt.UserRole))
