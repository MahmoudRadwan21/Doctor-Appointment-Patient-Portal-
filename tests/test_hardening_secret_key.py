import importlib
import types

import pytest


def _load():
    for name in ("app", "src.app"):
        try:
            return importlib.import_module(name)
        except ImportError:
            continue
    pytest.skip("application factory module is not importable")


@pytest.mark.parametrize("bad_key", ["", "dev-only-secret", "change-me"])
def test_production_refuses_default_secret_key(bad_key):
    mod = _load()
    fake_app = types.SimpleNamespace(config={"SECRET_KEY": bad_key})
    with pytest.raises(RuntimeError):
        mod._validate_production_config(fake_app)


def test_production_accepts_strong_secret_key():
    mod = _load()
    fake_app = types.SimpleNamespace(config={"SECRET_KEY": "x" * 48, "MAIL_ENABLED": False})
    mod._validate_production_config(fake_app)


def test_production_requires_public_base_url_when_mail_enabled():
    mod = _load()
    fake_app = types.SimpleNamespace(config={"SECRET_KEY": "x" * 48, "MAIL_ENABLED": True, "PUBLIC_BASE_URL": ""})
    with pytest.raises(RuntimeError):
        mod._validate_production_config(fake_app)
