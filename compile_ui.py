#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 12.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import io
import sys
from pathlib import Path
from PyQt5 import uic

BASE_DIR = Path(__file__).resolve().parent
FORMS_DIR = BASE_DIR / "sours" / "ui" / "forms"
UI_OUT_DIR = BASE_DIR / "sours" / "ui"

HEADER_BANNER = """#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Автоматически сгенерировано скриптом compile_ui.py из файла {src_name}
# Не редактируйте вручную — вносите изменения в sours/ui/forms/{src_name}

"""

def compile_all_forms() -> int:
    """Компилирует все .ui-макеты из sours/ui/forms/ в модули sours/ui/*_ui.py."""
    FORMS_DIR.mkdir(parents=True, exist_ok=True)
    UI_OUT_DIR.mkdir(parents=True, exist_ok=True)

    ui_files = sorted(FORMS_DIR.glob("*.ui"))
    if not ui_files:
        print(f"В каталоге {FORMS_DIR} не найдено файлов .ui.")
        return 0

    compiled = 0
    for ui_path in ui_files:
        out_path = UI_OUT_DIR / f"{ui_path.stem}_ui.py"
        buf = io.StringIO()
        uic.compileUi(str(ui_path), buf, execute=False, indent=4)
        code_body = buf.getvalue()
        # Удаляем стандартный заголовок pyuic5 и подставляем наш UTF-8 заголовок
        lines = [ln for ln in code_body.splitlines() if not ln.startswith("# -*- coding:")]
        final_code = HEADER_BANNER.format(src_name=ui_path.name) + "\n".join(lines) + "\n"
        out_path.write_text(final_code, encoding="utf-8")
        print(f"[OK] {ui_path.name} -> {out_path.name}")
        compiled += 1

    print(f"\nУспешно скомпилировано форм: {compiled}")
    return 0

if __name__ == "__main__":
    sys.exit(compile_all_forms())
