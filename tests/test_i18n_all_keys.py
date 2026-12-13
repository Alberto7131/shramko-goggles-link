"""Every key of en.json is in all 8 language files with the same {placeholders} (lane 171-analog, stage 6c-2).

test_gui_i18n checks that what a language file has is valid; this one checks that nothing is missing, so a new key
cannot ship in English only. The analog panel's texts must also be translated, not English copied in.
"""
import json
import sys
from pathlib import Path

import pytest

from gui import i18n

I18N = Path(__file__).resolve().parents[1] / 'gui' / 'ui' / 'i18n'
LANGS = ('en', 'fr', 'hu', 'pl', 'ru', 'tr', 'uk', 'zh-Hans')
EN = json.loads((I18N / 'en.json').read_text(encoding='utf-8'))
# a value that may equal the English one in some languages (only model names, a number and a placeholder)
SAME_AS_EN_OK = {'analog.fw'}


def _table(lang):
    return json.loads((I18N / f'{lang}.json').read_text(encoding='utf-8'))


def test_the_language_folder_holds_exactly_the_eight_files():
    assert sorted(p.stem for p in I18N.glob('*.json')) == sorted(LANGS)


@pytest.mark.parametrize('lang', LANGS)
def test_every_english_key_is_there_with_the_same_placeholders(lang):
    table = _table(lang)
    missing = [k for k in EN if not isinstance(table.get(k), str) or not table[k].strip()]
    assert missing == [], (lang, len(missing), missing[:10])
    wrong = {k: (sorted(i18n.PLACEHOLDER.findall(table[k])), sorted(i18n.PLACEHOLDER.findall(v)))
             for k, v in EN.items()
             if sorted(i18n.PLACEHOLDER.findall(table[k])) != sorted(i18n.PLACEHOLDER.findall(v))}
    assert wrong == {}, (lang, wrong)


@pytest.mark.parametrize('lang', [lang for lang in LANGS if lang != 'en'])
def test_the_analog_texts_are_translated_not_copied(lang):
    table = _table(lang)
    keys = [k for k in EN if k.startswith(('analog.', 'py.stream.analog_')) and k not in SAME_AS_EN_OK]
    assert len(keys) > 150
    copied = [k for k in keys if len(EN[k]) > 20 and table.get(k) == EN[k]]
    assert copied == [], (lang, copied[:10])


def test_the_check_catches_a_missing_key_and_a_lost_placeholder(monkeypatch):
    """The checks above are not empty: a table without a key, or with one placeholder lost, fails them."""
    good = dict(EN)
    key = next(k for k, v in EN.items() if i18n.PLACEHOLDER.search(v))
    lost = dict(good, **{key: i18n.PLACEHOLDER.sub('', EN[key])})
    short = {k: v for k, v in good.items() if k != 'analog.title'}
    for bad in (lost, short):
        monkeypatch.setattr(sys.modules[__name__], '_table', lambda lang, bad=bad: bad)
        with pytest.raises(AssertionError):
            test_every_english_key_is_there_with_the_same_placeholders('fr')
