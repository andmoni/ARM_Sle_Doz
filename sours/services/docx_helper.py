#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 12.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from pathlib import Path
from typing import List
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

from sours.core.settings_service import SettingsService

class DocxHelper:
    """Фабрика формирования стандартных процессуальных и отчётных документов Word (.docx)."""

    @staticmethod
    def create_centered_doc(title_text: str) -> Document:
        """Создаёт новый документ Word с центрированным полужирным заголовком."""
        doc = Document()
        p_hdr = doc.add_paragraph()
        p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_hdr.add_run(title_text).bold = True
        return doc

    @staticmethod
    def add_grid_table(doc: Document, headers: List[str], rows_data: List[List[str]]) -> None:
        """Добавляет в документ таблицу с сеткой 'Table Grid' и полужирной шапкой."""
        tbl = doc.add_table(rows=1, cols=len(headers))
        tbl.style = "Table Grid"
        for idx, h in enumerate(headers):
            tbl.rows[0].cells[idx].paragraphs[0].add_run(h).bold = True
        for r_vals in rows_data:
            cells = tbl.add_row().cells
            for idx, val in enumerate(r_vals):
                cells[idx].text = str(val)

    @staticmethod
    def finalize_and_save(doc: Document, output_path: Path, is_table_doc: bool = False) -> Path:
        """Применяет ведомственные настройки страницы/шрифта и сохраняет .docx на диск."""
        SettingsService.apply_to_docx(doc, is_table_doc=is_table_doc)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(output_path))
        return output_path
