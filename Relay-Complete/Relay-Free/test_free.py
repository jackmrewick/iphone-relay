import unittest, json, os
from unittest.mock import patch, Mock
import relay_ai as ai
from test_ai import fixture, url


def response(body, status=200):
    r = Mock(status_code=status)
    r.json.return_value = body
    return r


def gem(text):
    return response(
        {
            "candidates": [
                {"finishReason": "STOP", "content": {"parts": [{"text": text}]}}
            ]
        }
    )


class Providers(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ,
            dict(
                GEMINI_API_KEY="gem",
                OPENAI_API_KEY="paid",
                TAVILY_API_KEY="search",
                AI_PROVIDER="",
            ),
        )
        env.start()
        self.addCleanup(env.stop)
        req = patch.object(ai.requests, "post")
        self.post = req.start()
        self.addCleanup(req.stop)

    def test_default(self):
        self.assertEqual(ai.credential(), "gem")
        self.post.return_value = gem(json.dumps(fixture()))
        result = ai.extract(ai.credential(), "fictional", [b"\x89PNG\r\n\x1a\nabc"])
        self.assertEqual(result["ask"], 150)
        args, kw = self.post.call_args
        self.assertIn("generativelanguage.googleapis.com", args[0])
        self.assertEqual(kw["headers"], {"x-goog-api-key": "gem"})
        self.assertEqual(
            kw["json"]["generationConfig"]["responseJsonSchema"], ai.schema
        )
        self.assertEqual(
            kw["json"]["contents"][0]["parts"][1]["inlineData"]["mimeType"], "image/png"
        )

    def test_no_fallback(self):
        self.post.return_value = response({}, 429)
        with self.assertRaises(ai.Problem):
            ai.extract(ai.credential(), "fixture")
        self.assertEqual(self.post.call_count, 1)
        self.assertNotIn("openai.com", self.post.call_args.args[0])

    def test_no_search_token(self):
        os.environ["TAVILY_API_KEY"] = ""
        with self.assertRaises(ai.Problem):
            ai.indexed("gem", url)
        self.post.assert_not_called()

    def test_index(self):
        self.post.return_value = response(
            dict(
                results=[
                    dict(url=url + "1", content="other"),
                    dict(url=url + "?abc", title="right", content="phone"),
                ]
            )
        )
        self.assertEqual(ai.indexed("gem", url), "right phone")
        self.assertEqual(self.post.call_args.kwargs["json"]["search_depth"], "basic")
        self.assertFalse(self.post.call_args.kwargs["json"]["include_raw_content"])

    def test_no_match(self):
        self.post.return_value = response(
            dict(results=[dict(url=url + "0", content="wrong")])
        )
        with self.assertRaises(ai.Problem):
            ai.indexed("gem", url)

    def test_web(self):
        self.post.side_effect = [
            response(
                dict(results=[dict(url="https://example.com/phone", content="demo")])
            ),
            gem("answer [1]"),
        ]
        self.assertEqual(
            ai.api("gem", "rules", "question", mode="live"),
            ("answer [1]", ["https://example.com/phone"]),
        )
        self.assertEqual(
            self.post.call_args_list[0].kwargs["headers"]["Authorization"],
            "Bearer search",
        )
        self.assertNotIn("search", str(self.post.call_args_list[1].kwargs["headers"]))

    def test_invalid(self):
        self.post.return_value = gem(json.dumps(dict(fixture(), grade="perfect")))
        with self.assertRaises(ai.Problem):
            ai.extract("gem", "fixture")

    def test_upgrade(self):
        os.environ["AI_PROVIDER"] = "openai"
        self.assertEqual(ai.credential(), "paid")
        os.environ["AI_PROVIDER"] = "automatic"
        with self.assertRaises(ai.Problem):
            ai.credential()
