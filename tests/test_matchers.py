import unittest

from mininuclei.matchers import evaluate, evaluate_request
from mininuclei.models import Matcher, Response, TemplateRequest

RESPONSE = Response(
    url="http://example.com/",
    status=200,
    reason="OK",
    headers={"server": "nginx", "content-type": "text/html"},
    body=b"<html>Hello APP_KEY=secret</html>",
    elapsed=0.01,
)


class MatcherTests(unittest.TestCase):
    def test_status(self):
        self.assertTrue(evaluate(RESPONSE, Matcher(type="status", status=(200,)))[0])
        self.assertFalse(evaluate(RESPONSE, Matcher(type="status", status=(404,)))[0])

    def test_word_or(self):
        matched, reason = evaluate(
            RESPONSE, Matcher(type="word", words=("nada", "APP_KEY"))
        )
        self.assertTrue(matched)
        self.assertIn("APP_KEY", reason)

    def test_word_and(self):
        self.assertFalse(
            evaluate(
                RESPONSE,
                Matcher(type="word", words=("Hello", "nada"), condition="and"),
            )[0]
        )
        self.assertTrue(
            evaluate(
                RESPONSE,
                Matcher(type="word", words=("Hello", "APP_KEY"), condition="and"),
            )[0]
        )

    def test_regex(self):
        self.assertTrue(
            evaluate(RESPONSE, Matcher(type="regex", regex=(r"APP_KEY=\w+",)))[0]
        )
        self.assertFalse(evaluate(RESPONSE, Matcher(type="regex", regex=(r"DB_",)))[0])

    def test_header_present(self):
        self.assertTrue(
            evaluate(RESPONSE, Matcher(type="header", header="server"))[0]
        )

    def test_header_with_words(self):
        self.assertTrue(
            evaluate(
                RESPONSE, Matcher(type="header", header="server", words=("nginx",))
            )[0]
        )

    def test_header_absent_with_negative(self):
        matched, _ = evaluate(
            RESPONSE, Matcher(type="header", header="x-frame-options", negative=True)
        )
        self.assertTrue(matched)

    def test_headers_part(self):
        matcher = Matcher(type="word", words=("content-type",), part="headers")
        self.assertTrue(evaluate(RESPONSE, matcher)[0])

    def test_request_condition_and(self):
        request = TemplateRequest(
            method="GET",
            paths=("/",),
            matchers=(
                Matcher(type="status", status=(200,)),
                Matcher(type="word", words=("no-existe",)),
            ),
            matchers_condition="and",
        )
        self.assertFalse(evaluate_request(RESPONSE, request)[0])

    def test_request_condition_or(self):
        request = TemplateRequest(
            method="GET",
            paths=("/",),
            matchers=(
                Matcher(type="status", status=(200,)),
                Matcher(type="word", words=("no-existe",)),
            ),
            matchers_condition="or",
        )
        self.assertTrue(evaluate_request(RESPONSE, request)[0])


if __name__ == "__main__":
    unittest.main()
