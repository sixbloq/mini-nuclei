import unittest
from pathlib import Path

from mininuclei.templates import (
    TemplateError,
    filter_templates,
    load_templates,
    parse_template,
)

BUILTIN = Path(__file__).parent.parent / "mininuclei" / "templates"


class BuiltinTests(unittest.TestCase):
    def test_builtins_load_and_are_unique(self):
        templates = load_templates([BUILTIN])
        self.assertGreaterEqual(len(templates), 10)
        ids = [template.id for template in templates]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(template.requests for template in templates))


class ParseTests(unittest.TestCase):
    def test_minimal_template(self):
        template = parse_template(
            {
                "id": "demo",
                "info": {"severity": "low", "tags": "web, demo"},
                "requests": [
                    {
                        "paths": ["/"],
                        "matchers": [{"type": "status", "status": [200]}],
                    }
                ],
            }
        )
        self.assertEqual(template.id, "demo")
        self.assertEqual(template.severity, "low")
        self.assertEqual(template.tags, ("web", "demo"))
        self.assertEqual(template.requests[0].paths, ("/",))
        self.assertEqual(template.requests[0].method, "GET")

    def test_invalid_severity(self):
        with self.assertRaises(TemplateError):
            parse_template(
                {
                    "id": "demo",
                    "info": {"severity": "apocalíptico"},
                    "requests": [
                        {"matchers": [{"type": "status", "status": [200]}]}
                    ],
                }
            )

    def test_missing_requests(self):
        with self.assertRaises(TemplateError):
            parse_template({"id": "demo", "info": {}})

    def test_missing_matchers(self):
        with self.assertRaises(TemplateError):
            parse_template({"id": "demo", "requests": [{"paths": ["/"]}]})

    def test_unknown_matcher_type(self):
        with self.assertRaises(TemplateError):
            parse_template(
                {
                    "id": "demo",
                    "requests": [
                        {"matchers": [{"type": "telepatía"}]}
                    ],
                }
            )

    def test_load_missing_path(self):
        with self.assertRaises(TemplateError):
            load_templates([Path("/no/existe")])


class FilterTests(unittest.TestCase):
    def setUp(self):
        self.templates = [
            parse_template(
                {
                    "id": "a",
                    "info": {"severity": "high", "tags": ["config"]},
                    "requests": [{"matchers": [{"type": "status", "status": [200]}]}],
                }
            ),
            parse_template(
                {
                    "id": "b",
                    "info": {"severity": "low", "tags": ["recon"]},
                    "requests": [{"matchers": [{"type": "status", "status": [200]}]}],
                }
            ),
        ]

    def test_filter_by_severity(self):
        selected = filter_templates(self.templates, {"high"}, None, None)
        self.assertEqual([template.id for template in selected], ["a"])

    def test_filter_by_tags(self):
        selected = filter_templates(self.templates, None, {"config"}, None)
        self.assertEqual([template.id for template in selected], ["a"])

    def test_exclude_tags(self):
        selected = filter_templates(self.templates, None, None, {"config"})
        self.assertEqual([template.id for template in selected], ["b"])

    def test_no_filters_keeps_all(self):
        self.assertEqual(len(filter_templates(self.templates)), 2)


if __name__ == "__main__":
    unittest.main()
