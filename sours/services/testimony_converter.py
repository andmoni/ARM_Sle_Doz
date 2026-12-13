#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 14.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import html
import re
from typing import Dict, Any, Optional, Tuple

try:
    import pymorphy3
    _MORPH = pymorphy3.MorphAnalyzer()
except Exception:
    _MORPH = None

# Соответствие русских названий месяцев в родительном и именительном падежах для сокращения дат
MONTHS_RU = {
    "января": "01", "январь": "01",
    "февраля": "02", "февраль": "02",
    "марта": "03", "март": "03",
    "апреля": "04", "апрель": "04",
    "мая": "05", "май": "05",
    "июня": "06", "июнь": "06",
    "июля": "07", "июль": "07",
    "августа": "08", "август": "08",
    "сентября": "09", "сентябрь": "09",
    "октября": "10", "октябрь": "10",
    "ноября": "11", "ноябрь": "11",
    "декабря": "12", "декабрь": "12",
}

# Устойчивые предложные сочетания 1-го лица (мужской род допрашиваемого)
PREP_PHRASES_M = {
    "ко мне": "к нему", "обо мне": "о нём", "во мне": "в нём", "со мной": "с ним", "со мною": "с ним",
    "от меня": "от него", "у меня": "у него", "для меня": "для него", "без меня": "без него",
    "до меня": "до него", "из меня": "из него", "к нам": "к ним", "о нас": "о них",
    "у нас": "у них", "с нами": "с ними", "от нас": "от них", "для нас": "для них", "в нашем": "в их",
}

# Устойчивые предложные сочетания 1-го лица (женский род допрашиваемого)
PREP_PHRASES_F = {
    "ко мне": "к ней", "обо мне": "о ней", "во мне": "в ней", "со мной": "с ней", "со мною": "с ней",
    "от меня": "от неё", "у меня": "у неё", "для меня": "для неё", "без меня": "без неё",
    "до меня": "до неё", "из меня": "из неё", "к нам": "к ним", "о нас": "о них",
    "у нас": "у них", "с нами": "с ними", "от нас": "от них", "для нас": "для них", "в нашем": "в их",
}

# Прямые замены местоимений 1-го лица единственного и множественного числа (мужской род)
PRONOUNS_1_TO_3_M = {
    "я": "он", "меня": "его", "мне": "ему", "мной": "им", "мною": "им",
    "мой": "его", "моя": "его", "моё": "его", "мое": "его", "мои": "его",
    "моего": "его", "моей": "его", "моих": "его", "моему": "его", "моим": "его",
    "мою": "его", "моими": "его", "моём": "его", "моем": "его",
    "мы": "они", "нас": "их", "нам": "им", "нами": "ими",
    "наш": "их", "наша": "их", "наше": "их", "наши": "их",
    "нашего": "их", "нашей": "их", "наших": "их", "нашему": "их",
    "нашим": "их", "нашу": "их", "нашими": "их", "нашем": "их",
}

# Прямые замены местоимений 1-го лица единственного и множественного числа (женский род)
PRONOUNS_1_TO_3_F = {
    "я": "она", "меня": "её", "мне": "ей", "мной": "ею", "мною": "ею",
    "мой": "её", "моя": "её", "моё": "её", "мое": "её", "мои": "её",
    "моего": "её", "моей": "её", "моих": "её", "моему": "её", "моим": "её",
    "мою": "её", "моими": "её", "моём": "её", "моем": "её",
    "мы": "они", "нас": "их", "нам": "им", "нами": "ими",
    "наш": "их", "наша": "их", "наше": "их", "наши": "их",
    "нашего": "их", "нашей": "их", "наших": "их", "нашему": "их",
    "нашим": "их", "нашу": "их", "нашими": "их", "нашем": "их",
}

# Словарь устранения конфликта местоимений сторонних лиц (он/она/они -> тот/та/те)
THIRD_PERSON_DISAMBIGUATE = {
    "он": "тот", "она": "та", "оно": "то", "они": "те",
    "его": "того", "ее": "той", "её": "той", "ему": "тому", "ей": "той",
    "им": "тем", "ею": "тою", "ими": "теми", "их": "тех",
    "него": "того", "нее": "той", "неё": "той", "нему": "тому", "ней": "той",
    "ним": "тем", "нею": "тою", "ними": "теми", "них": "тех",
}

# Маркеры выделения изменённых фрагментов до финальной сборки HTML
MARK_START = "\uE000"
MARK_END = "\uE001"

class TestimonyConverter:
    """Сервис морфологического перевода показаний из 1-го лица в 3-е с типографикой и подсветкой."""

    @staticmethod
    def _preserve_case(original: str, replacement: str) -> str:
        """Сохраняет регистр первой буквы или всего слова при замене токена."""
        if not original or not replacement:
            return replacement
        if original.isupper() and len(original) > 1:
            return replacement.upper()
        if original[0].isupper():
            return replacement[0].upper() + replacement[1:]
        return replacement

    @staticmethod
    def _wrap_changed(text: str) -> str:
        """Оборачивает преобразованный фрагмент внутренними маркерами для последующей подсветки."""
        return f"{MARK_START}{text}{MARK_END}"

    @classmethod
    def _convert_dates_to_short(cls, text: str) -> str:
        """Преобразует словесно-цифровые даты ('01 января 2026 года') в '01.01.2026' с маркером изменения."""
        pattern = re.compile(
            r"\b(\d{1,2})\s+(" + "|".join(MONTHS_RU.keys()) + r")\s+(\d{4})(?:\s*(?:года|г\.))?",
            flags=re.IGNORECASE,
        )

        def _repl(match: re.Match) -> str:
            day_str = match.group(1).zfill(2)
            month_num = MONTHS_RU.get(match.group(2).lower(), "01")
            year_str = match.group(3)
            return cls._wrap_changed(f"{day_str}.{month_num}.{year_str}")

        return pattern.sub(_repl, text)

    @staticmethod
    def _apply_typography(text: str, opts: Dict[str, Any]) -> str:
        """Выполняет очистку от абзацев, табуляций и нормализацию пробелов вокруг знаков препинания."""
        if opts.get("remove_tabs", True):
            text = text.replace("\t", " ")

        if opts.get("remove_newlines", True):
            text = re.sub(r"[\r\n]+", " ", text)

        if opts.get("no_space_before_punct", True):
            text = re.sub(r"\s+([.,;:!?…\)\]\}»])", r"\1", text)
            text = re.sub(r"([\(\[\{«])\s+", r"\1", text)

        if opts.get("space_after_punct", True):
            protected_tokens: list[str] = []

            def _protect(m: re.Match) -> str:
                idx = len(protected_tokens)
                protected_tokens.append(m.group(0))
                return f"__PROT_{idx}__"

            # Защищаем даты (01.01.2026), время (14:30), устойчивые сокращения (г.р., т.к., т.е., т.п.) и инициалы
            protect_re = re.compile(
                r"\b\d{1,2}\.\d{1,2}\.\d{2,4}\b"
                r"|\b\d{1,2}:\d{2}\b"
                r"|\b(?:г\.р\.|т\.к\.|т\.е\.|т\.п\.|т\.д\.|и\.о\.|др\.|пр\.|ст\.|ч\.|п\.)"
                r"|\b[А-ЯЁ]\.[А-ЯЁ]\.",
                flags=re.IGNORECASE,
            )
            text = protect_re.sub(_protect, text)

            # Пробел после знака препинания, если дальше не закрывающая скобка/кавычка или другой знак
            text = re.sub(r"([.,;:!?])([^\s\)\]\}\"'».,;:!?])", r"\1 \2", text)
            # Если после закрывающей скобки/кавычки стоит знак препинания, пробел ставим только после знака
            text = re.sub(r"([\)\"'»])([.,;:!?])([^\s\)\]\}\"'».,;:!?])", r"\1\2 \3", text)

            for idx, orig_tok in enumerate(protected_tokens):
                text = text.replace(f"__PROT_{idx}__", orig_tok)

        if opts.get("collapse_spaces", True):
            text = re.sub(r" {2,}", " ", text)

        return text.strip()

    @staticmethod
    def _conjugate_verb_1_to_3(word: str) -> Optional[str]:
        """Преобразует личную форму глагола 1-го лица (ед./мн. число) в 3-е лицо через pymorphy3."""
        if not _MORPH or len(word) < 2:
            return None
        parses = _MORPH.parse(word)
        for p in parses:
            if "VERB" in p.tag and "1per" in p.tag:
                target_tags = {"3per"}
                if "plur" in p.tag:
                    target_tags.add("plur")
                else:
                    target_tags.add("sing")
                inflected = p.inflect(target_tags)
                if inflected and inflected.word.lower() != word.lower():
                    return inflected.word
        return None

    @classmethod
    def _convert_single_word(cls, word: str, gender: str, disambiguate: bool) -> Tuple[str, bool]:
        """Выполняет морфологическую и словарную замену одного слова; возвращает (слово, был_изменён)."""
        low = word.lower()
        p_map = PRONOUNS_1_TO_3_F if gender == "F" else PRONOUNS_1_TO_3_M

        # 1. Прямая замена местоимений 1-го лица (я, меня, мне, мой, мы, наш и др.)
        if low in p_map:
            return cls._preserve_case(word, p_map[low]), True

        # 2. Устранение двусмысленности сторонних лиц (он/она/они -> тот/та/те)
        if disambiguate and low in THIRD_PERSON_DISAMBIGUATE:
            # Различаем притяжательное 'его/её/их' (оставляем) и личное в родительном/винительном падеже
            is_possessive = False
            if low in ("его", "ее", "её", "их") and _MORPH:
                top_tag = str(_MORPH.parse(word)[0].tag)
                if "Apro" in top_tag or "Poss" in top_tag:
                    is_possessive = True
            if not is_possessive:
                return cls._preserve_case(word, THIRD_PERSON_DISAMBIGUATE[low]), True

        # 3. Морфологическое спряжение глаголов 1-го лица в 3-е лицо (вижу -> видит, поясняю -> поясняет)
        verb_3 = cls._conjugate_verb_1_to_3(word)
        if verb_3:
            return cls._preserve_case(word, verb_3), True

        return word, False

    @classmethod
    def convert_with_rich(
        cls,
        raw_text: str,
        gender: str = "M",
        options: Optional[Dict[str, Any]] = None,
    ) -> Tuple[str, str]:
        """Выполняет полный перевод текста в 3-е лицо; возвращает (чистый_текст, html_с_подсветкой_и_шрифтом)."""
        from sours.core.settings_service import SettingsService
        opts = dict(SettingsService.load().get("converter_options", {}))
        if options:
            opts.update(options)

        text = raw_text or ""
        if not text.strip():
            return "", ""

        # Шаг 1. Защищаем чужую прямую речь в кавычках («...» и "..."), чтобы не искажать цитаты
        quotes: list[str] = []

        def _hide_quote(m: re.Match) -> str:
            idx = len(quotes)
            quotes.append(m.group(0))
            return f"__QUOTE_{idx}__"

        text = re.sub(r"«[^»]*»|\"[^\"]*\"", _hide_quote, text)

        # Шаг 2. Сокращение дат (01 января 2026 года -> 01.01.2026)
        if opts.get("short_dates", True):
            text = cls._convert_dates_to_short(text)

        # Шаг 3. Замена устойчивых предложных оборотов (ко мне -> к нему, со мной -> с ним, у нас -> у них)
        prep_map = PREP_PHRASES_F if gender == "F" else PREP_PHRASES_M
        prep_re = re.compile(r"\b(" + "|".join(re.escape(k) for k in prep_map.keys()) + r")\b", flags=re.IGNORECASE)

        def _repl_prep(m: re.Match) -> str:
            orig = m.group(0)
            rep = cls._preserve_case(orig, prep_map[orig.lower()])
            return cls._wrap_changed(rep)

        text = prep_re.sub(_repl_prep, text)

        # Шаг 4. Пословный перевод местоимений и глаголов 1-го лица (не затрагивая уже обёрнутые маркеры)
        disamb = bool(opts.get("disambiguate_third_person", True))
        segments = re.split(f"({re.escape(MARK_START)}.*?{re.escape(MARK_END)})", text, flags=re.DOTALL)
        converted_segments: list[str] = []

        word_re = re.compile(r"[А-ЯЁа-яё]+(?:-[А-ЯЁа-яё]+)?")
        for seg in segments:
            if seg.startswith(MARK_START) and seg.endswith(MARK_END):
                converted_segments.append(seg)
                continue

            def _repl_word(wm: re.Match) -> str:
                w = wm.group(0)
                if w.startswith("__QUOTE_"):
                    return w
                new_w, changed = cls._convert_single_word(w, gender, disamb)
                return cls._wrap_changed(new_w) if changed else new_w

            converted_segments.append(word_re.sub(_repl_word, seg))

        text = "".join(converted_segments)

        # Шаг 5. Возвращаем защищённые цитаты в кавычках и применяем типографику
        for idx, q_orig in enumerate(quotes):
            text = text.replace(f"__QUOTE_{idx}__", q_orig)

        text = cls._apply_typography(text, opts)

        # Шаг 6. Добавляем вводную и заключительную фразы
        if opts.get("use_prefix", True):
            pref = opts.get("prefix_text", "о том, что ")
            if pref:
                if not pref.endswith(" ") and not text.startswith(" "):
                    pref += " "
                text = f"{cls._wrap_changed(pref.rstrip())} {text.lstrip()}"

        if opts.get("use_suffix", False):
            suff = (opts.get("suffix_text") or "").strip()
            if suff:
                text = f"{text} {cls._wrap_changed(suff)}"

        # Шаг 7. Формируем чистый текст (без маркеров) и HTML с подсветкой и единым шрифтом
        plain_result = text.replace(MARK_START, "").replace(MARK_END, "")

        hl_enabled = bool(opts.get("highlight_changes", True))
        hl_color = opts.get("highlight_color") or "#FEF08A"
        font_family = (opts.get("font_family") or "Times New Roman") if opts.get("normalize_font", True) else "Segoe UI"
        font_size = int(opts.get("font_size_pt") or 13) if opts.get("normalize_font", True) else 13

        escaped = html.escape(text)
        if hl_enabled:
            span_open = (
                f'<span style="background-color: {html.escape(hl_color)}; '
                f'color: #1E3A8A; font-weight: bold; border-radius: 3px; padding: 0 2px;">'
            )
            escaped = escaped.replace(html.escape(MARK_START), span_open).replace(html.escape(MARK_END), "</span>")
        else:
            escaped = escaped.replace(html.escape(MARK_START), "").replace(html.escape(MARK_END), "")

        escaped = escaped.replace("\n", "<br>")
        html_result = (
            f'<div style="font-family: \'{html.escape(font_family)}\', serif; '
            f'font-size: {font_size}pt; line-height: 1.35; color: #0F172A;">{escaped}</div>'
        )
        return plain_result, html_result

    @classmethod
    def convert_to_third_person(cls, raw_text: str, gender: str = "M") -> str:
        """Возвращает чистый преобразованный текст в 3-м лице (совместимый интерфейс)."""
        plain, _ = cls.convert_with_rich(raw_text, gender=gender)
        return plain
