import re
import unittest
from src.utils.translations.final_features import TEXTS


def _placeholders(text: str) -> set[str]:
    return set(re.findall(r"\{(\w+)\}", text))


class TestFinalFeaturesTranslations(unittest.TestCase):
    def test_en_and_ar_exist(self):
        self.assertIn("en", TEXTS)
        self.assertIn("ar", TEXTS)

    def test_matching_keys(self):
        en_keys = set(TEXTS["en"].keys())
        ar_keys = set(TEXTS["ar"].keys())
        self.assertEqual(en_keys, ar_keys)

    def test_no_empty_values(self):
        for lang in ("en", "ar"):
            for key, value in TEXTS[lang].items():
                self.assertIsInstance(value, str, f"{lang}.{key} is not a string")
                self.assertTrue(value.strip(), f"{lang}.{key} is empty")

    def test_matching_placeholders(self):
        for key in TEXTS["en"]:
            self.assertEqual(
                _placeholders(TEXTS["en"][key]),
                _placeholders(TEXTS["ar"][key]),
                f"Placeholder mismatch for key: {key}",
            )


if __name__ == "__main__":
    unittest.main()
