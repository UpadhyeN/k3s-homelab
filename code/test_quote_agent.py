"""Offline checks for the quote workflow; no API requests or model calls."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import httpx

import quote_agent


class QuoteAgentTests(unittest.TestCase):
    def response(self, payload, status=200):
        return httpx.Response(
            status, json=payload, request=httpx.Request("GET", quote_agent.QUOTE_URL)
        )

    @patch("quote_agent.httpx.get")
    def test_fetches_quote_and_author_without_html(self, get):
        get.return_value = self.response([
            {"q": " Small steps matter. ", "a": " A Writer ", "h": "<html>ignore</html>"}
        ])
        self.assertEqual(quote_agent.fetch_quote(), quote_agent.Quote("Small steps matter.", "A Writer"))
        get.assert_called_once()
        self.assertEqual(get.call_args.args[0], quote_agent.QUOTE_URL)
        self.assertEqual(get.call_args.kwargs["timeout"], 10)

    @patch("quote_agent.httpx.get")
    def test_rejects_bad_payloads(self, get):
        for payload in ({}, [], [None], [{"q": "Hello"}], [{"q": 1, "a": "A"}],
                        [{"q": " ", "a": "A"}], [{"q": "Q", "a": " "}]):
            with self.subTest(payload=payload):
                get.return_value = self.response(payload)
                with self.assertRaises(ValueError):
                    quote_agent.fetch_quote()

    @patch("quote_agent.httpx.get")
    def test_handles_invalid_json(self, get):
        get.return_value = httpx.Response(
            200, text="not JSON", request=httpx.Request("GET", quote_agent.QUOTE_URL)
        )
        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            quote_agent.fetch_quote()

    @patch("quote_agent.httpx.get")
    def test_rate_limit_does_not_retry(self, get):
        get.return_value = self.response({}, status=429)
        with self.assertRaisesRegex(ValueError, "rate limit"):
            quote_agent.fetch_quote()
        get.assert_called_once()

    @patch("quote_agent.httpx.get")
    def test_rejects_service_message_returned_as_quote(self, get):
        get.return_value = self.response([{"q": "Too many requests", "a": "zenquotes.io"}])
        with self.assertRaisesRegex(ValueError, "service message"):
            quote_agent.fetch_quote()

    @patch.dict("os.environ", {"OLLAMA_HOST": "http://test:11434", "OLLAMA_MODEL": "test-model"})
    @patch("quote_agent.Client")
    def test_sends_exact_quote_as_data_and_uses_configured_model(self, client):
        client.return_value.chat.return_value = SimpleNamespace(
            message=SimpleNamespace(content=json.dumps({
                "explanation": "  You can build something big with small steps. Add one toy block at a time. Soon you will have a tower.  "
            }))
        )
        quote = quote_agent.Quote("Small steps matter.", "A Writer")
        result = quote_agent.explain_quote(quote, timeout=45)
        self.assertEqual(result, "You can build something big with small steps. Add one toy block at a time. Soon you will have a tower.")
        client.assert_called_once_with(host="http://test:11434", timeout=45)
        args = client.return_value.chat.call_args.kwargs
        self.assertEqual(args["model"], "test-model")
        self.assertFalse(args["think"])
        self.assertEqual(args["options"]["num_predict"], 256)
        self.assertEqual(args["format"]["required"], ["explanation"])
        self.assertEqual(args["options"]["temperature"], 0)
        self.assertEqual(json.loads(args["messages"][-1]["content"]),
                         {"quote": quote.text, "author": quote.author})
        self.assertIn("five-year-old", args["messages"][0]["content"])

    @patch("quote_agent.Client")
    def test_empty_model_reply_is_an_error(self, client):
        client.return_value.chat.return_value = SimpleNamespace(message=SimpleNamespace(content='{"explanation": " "}'))
        with redirect_stderr(StringIO()), self.assertRaisesRegex(ValueError, "empty explanation"):
            quote_agent.explain_quote(quote_agent.Quote("Q", "A"))
        self.assertEqual(client.return_value.chat.call_count, 2)

    @patch("quote_agent.Client")
    def test_malformed_model_reply_is_an_error(self, client):
        client.return_value.chat.return_value = SimpleNamespace(message=SimpleNamespace(content="not JSON"))
        with redirect_stderr(StringIO()), self.assertRaisesRegex(ValueError, "invalid explanation JSON"):
            quote_agent.explain_quote(quote_agent.Quote("Q", "A"))

    def test_rejects_reported_placeholders_and_instruction_echoes(self):
        bad_answers = [
            "Your explanation here",
            "Your answer must be a JSON with one field: explanation. It should be 3 short sentences using easy words.",
            "Return JSON with an explanation string, as shown in the examples.",
        ]
        for answer in bad_answers:
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                quote_agent.parse_explanation(json.dumps({"explanation": answer}))

    def test_rejects_unfinished_answers_and_copied_examples(self):
        for answer in (
            "You can build a big tower by adding blocks one at a time and then",
            quote_agent.EXAMPLES[0][1],
        ):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                quote_agent.parse_explanation(json.dumps({"explanation": answer}))

    def test_accepts_natural_explanation_about_teamwork(self):
        answer = "We need to work together sometimes. You can ask a friend to help build a block house. Two friends can do more than one friend alone."
        self.assertEqual(quote_agent.parse_explanation(json.dumps({"explanation": answer})), answer)

    @patch("quote_agent.Client")
    def test_retries_placeholder_once_with_the_same_quote(self, client):
        answer = "A house needs lots of strong pieces to stand up. Your block house needs more than one block too. Working together helps us make bigger things."
        client.return_value.chat.side_effect = [
            SimpleNamespace(message=SimpleNamespace(content='{"explanation":"Your explanation here"}')),
            SimpleNamespace(message=SimpleNamespace(content=json.dumps({"explanation": answer}))),
        ]
        quote = quote_agent.Quote("One beam cannot support an entire house.", "Chinese Proverb")
        warning = StringIO()
        with redirect_stderr(warning):
            self.assertEqual(quote_agent.explain_quote(quote), answer)
        self.assertIn("retrying once", warning.getvalue())
        calls = client.return_value.chat.call_args_list
        self.assertEqual(len(calls), 2)
        for call in calls:
            self.assertEqual(json.loads(call.kwargs["messages"][-1]["content"]),
                             {"quote": quote.text, "author": quote.author})
        self.assertIn("placeholder", calls[1].kwargs["messages"][0]["content"])

    @patch("quote_agent.Client")
    def test_token_limit_retries_even_when_json_is_complete(self, client):
        client.return_value.chat.return_value = SimpleNamespace(
            done_reason="length",
            message=SimpleNamespace(content=json.dumps({
                "explanation": "You can build a tower with small steps. Add one toy block at a time. Keep going until your tower is tall."
            })),
        )
        with redirect_stderr(StringIO()), self.assertRaisesRegex(ValueError, "token limit"):
            quote_agent.explain_quote(quote_agent.Quote("Q", "A"))
        self.assertEqual(client.return_value.chat.call_count, 2)

    @patch("sys.argv", ["quote_agent.py"])
    @patch("quote_agent.Client")
    @patch("quote_agent.fetch_quote", return_value=quote_agent.Quote("Q", "A"))
    def test_two_bad_drafts_fail_without_printing_an_explanation(self, fetch, client):
        client.return_value.chat.return_value = SimpleNamespace(
            message=SimpleNamespace(content='{"explanation":"Your explanation here"}')
        )
        output, errors = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(quote_agent.main(), 1)
        self.assertEqual(client.return_value.chat.call_count, 2)
        fetch.assert_called_once_with()
        self.assertNotIn("Your explanation here", output.getvalue())
        self.assertNotIn("For a five-year-old:", output.getvalue())
        self.assertIn("after two attempts", errors.getvalue())

    @patch("quote_agent.explain_quote", return_value="Keep trying, like stacking blocks!")
    @patch("quote_agent.fetch_quote", return_value=quote_agent.Quote("Small steps matter.", "A Writer"))
    def test_workflow_prints_quote_author_source_and_explanation(self, fetch, explain):
        output = StringIO()
        with redirect_stdout(output):
            quote_agent.run_agent()
        for expected in ("Small steps matter.", "A Writer", "https://zenquotes.io/", "stacking blocks"):
            self.assertIn(expected, output.getvalue())
        fetch.assert_called_once_with()
        explain.assert_called_once_with(fetch.return_value, timeout=300)

    @patch("sys.argv", ["quote_agent.py"])
    @patch("quote_agent.run_agent")
    def test_cli_reports_connection_and_timeout_errors(self, run):
        for error in (ConnectionError("offline"), httpx.ReadTimeout("timed out"), ValueError("bad JSON")):
            with self.subTest(error=error):
                run.side_effect = error
                output = StringIO()
                with redirect_stderr(output):
                    self.assertEqual(quote_agent.main(), 1)
                self.assertTrue(output.getvalue().strip())


if __name__ == "__main__":
    unittest.main()
