#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 17.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import date
from PyQt5.QtWidgets import QDialog, QMessageBox
from PyQt5.QtCore import QDate

from sours.core.app_config import AppConfig
from sours.core.database_manager import DatabaseManager
from sours.core.labels_ru import LabelsRu
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.services.document_generator import DocumentGenerator
from sours.services.template_initializer import TemplateInitializer
from sours.ui.generator_window_ui import Ui_DocumentGeneratorWindow
from sours.ui.ui_helpers import open_file_in_os

class DocumentGeneratorWindow(QDialog):
    """Окно генерации процессуального документа Word (.docx) по шаблону с подстановкой реквизитов дела."""

    def __init__(self, case: CriminalCase, current_user: User, parent=None):
        """Инициализирует окно генератора документов, загружает доступные шаблоны и участников дела."""
        super().__init__(parent)
        self.ui = Ui_DocumentGeneratorWindow()
        self.ui.setupUi(self)

        self.case = case
        self.current_user = current_user
        self.session = DatabaseManager.instance().get_session()

        self.setWindowTitle(f"Генератор процессуальных документов — УД № {self.case.case_number}")
        self._bind_controls()

    def _bind_controls(self):
        """Заполняет отрисованные в форме списки шаблонов, папок, участников и подключает справочник тегов."""
        self.ui.btn_tags.clicked.connect(self._open_template_tags)

        TemplateInitializer.ensure_default_templates()
        templates_dir = getattr(AppConfig, "TEMPLATES_DIR", AppConfig.BASE_DIR / "templates")
        templates = sorted(p for p in templates_dir.glob("*.docx") if not p.name.startswith("~$"))
        for tpl_path in templates:
            self.ui.tpl_cb.addItem(tpl_path.stem.replace("_", " "), str(tpl_path))

        for folder_name in (
            "постановления",
            "протоколы допросов",
            "запросы и поручения",
            "обвинительное заключение",
        ):
            self.ui.folder_cb.addItem(folder_name, folder_name)

        self.ui.part_cb.addItem("— Без привязки к участнику —", None)
        for p in self.case.participants:
            if not p.is_deleted:
                self.ui.part_cb.addItem(f"{p.full_name} ({LabelsRu.participant_role(p.role_type)})", p)

        self.ui.dt_ed.setDate(QDate.currentDate())
        self.ui.tpl_cb.currentIndexChanged.connect(self._auto_select_folder)
        self.ui.btn_gen.clicked.connect(self._generate)
        self._auto_select_folder()

    def _open_template_tags(self):
        """Открывает интерактивный справочник тегов (спецслов) для шаблонов документов .docx."""
        from sours.ui.template_tags_dialog import TemplateTagsDialog
        TemplateTagsDialog(parent=self).exec_()

    def _auto_select_folder(self):
        """Автоматически подбирает целевую подпапку дела по наименованию выбранного шаблона."""
        tpl_title = self.ui.tpl_cb.currentText().lower()
        target = "постановления"
        if "протокол" in tpl_title or "допрос" in tpl_title or "очной ставки" in tpl_title:
            target = "протоколы допросов"
        elif "запрос" in tpl_title or "поручение" in tpl_title or "повестка" in tpl_title:
            target = "запросы и поручения"
        elif "обвинительн" in tpl_title:
            target = "обвинительное заключение"

        idx = self.ui.folder_cb.findData(target)
        if idx >= 0:
            self.ui.folder_cb.setCurrentIndex(idx)

    def _generate(self):
        """Формирует процессуальный документ .docx, контролирует права несовершеннолетних и открывает файл."""
        tpl_path = self.ui.tpl_cb.currentData()
        if not tpl_path:
            QMessageBox.warning(self, "Проверка", "Выберите шаблон документа из списка.")
            return

        part = self.ui.part_cb.currentData()
        qd = self.ui.dt_ed.date()
        doc_date = date(qd.year(), qd.month(), qd.day())

        tpl_low = self.ui.tpl_cb.currentText().lower()
        if part and part.birth_date and any(k in tpl_low for k in ("допрос", "очной ставки", "опознан")):
            age = doc_date.year - part.birth_date.year - (
                (doc_date.month, doc_date.day) < (part.birth_date.month, part.birth_date.day)
            )
            if age < 18:
                QMessageBox.warning(
                    self,
                    "Гарантии прав несовершеннолетнего (ст. 191, 425, 426 УПК РФ)",
                    f"Участник {part.full_name} является несовершеннолетним (возраст: {age} лет).\n"
                    "Обеспечьте обязательное участие законного представителя, педагога/психолога, "
                    "а для подозреваемого/обвиняемого — также защитника и соблюдение лимита времени допроса.",
                )

        out_path = DocumentGenerator.render_template_to_case(
            session=self.session,
            case=self.case,
            template_path=tpl_path,
            target_subfolder=self.ui.folder_cb.currentData(),
            participant=part,
            current_user=self.current_user,
            doc_date=doc_date,
        )
        QMessageBox.information(self, "Документ сформирован", f"Файл успешно сохранён:\n{out_path}")
        open_file_in_os(out_path)
        self.accept()
