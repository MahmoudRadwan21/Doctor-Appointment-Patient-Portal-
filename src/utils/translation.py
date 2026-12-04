import importlib
import os
import pkgutil

from flask import has_request_context, session

DEFAULT_LANG = "en"
TRANSLATIONS = {}


def load_translations():
    folder = os.path.join(os.path.dirname(__file__), "translations")
    for module_info in pkgutil.iter_modules([folder]):
        module = importlib.import_module("utils.translations." + module_info.name)
        for lang, texts in module.TEXTS.items():
            TRANSLATIONS.setdefault(lang, {}).update(texts)


def t(key, lang=None, **params):
    if lang is None:
        lang = session.get("lang", DEFAULT_LANG) if has_request_context() else DEFAULT_LANG
    text = TRANSLATIONS.get(lang, {}).get(key)
    if text is None:
        text = TRANSLATIONS.get(DEFAULT_LANG, {}).get(key, key)
    if params:
        text = text.format(**params)
    return text


load_translations()