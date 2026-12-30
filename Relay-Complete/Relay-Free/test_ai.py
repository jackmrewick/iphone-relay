from unittest.mock import patch
import unittest, tempfile, os, json, time
from pathlib import Path
import relay_ai as ai, engine as e, storage as db, daily
from streamlit.testing.v1 import AppTest

url = "https://www.facebook.com/marketplace/item/849301"


def fixture():
    return dict(
        phone="iPhone 15 · 128 GB",
        ask=150.0,
        shipping=0.0,
        grade="Good",
        network="Unlocked",
        ownership_warning="No explicit warning",
        **{k: "Unknown" for k in ai.details}
    )


class AI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in [
            patch.object(db, "LOCAL", Path(tmp.name) / "ai.db"),
            patch.dict(
                os.environ,
                {
                    "DATABASE_URL": os.getenv("TEST_DATABASE_URL", ""),
                    "OPENAI_API_KEY": "fake",
                    "GEMINI_API_KEY": "test-key",
                    "AI_PROVIDER": "gemini",
                },
            ),
        ]:
            p.start()
            self.addCleanup(p.stop)

    def test_url(self):
        self.assertEqual(ai.canonical(url + "/?x=1")[1], url)
        for v in [
            "http://127.0.0.1",
            url.replace(".com", ".com.evil"),
            url + "x",
            "https://www.facebook.com/share/xx",
        ]:
            with self.assertRaises(ai.Problem):
                ai.canonical(v)

    def test_evidence(self):
        with patch.object(ai, "api", return_value=("some phone", [url + "8"])):
            with self.assertRaises(ai.Problem):
                ai.indexed("fake", url)
        with patch.object(ai, "api", return_value=("some phone", [url + "?ref=a"])):
            self.assertEqual(ai.indexed("fake", url), "some phone")

    @patch.dict(os.environ, {"AI_PROVIDER": "openai"})
    def test_api(self):
        with patch.object(ai.requests, "post") as post:
            r = post.return_value
            r.status_code = 200
            r.json.return_value = {
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {"type": "output_text", "text": json.dumps(fixture())}
                        ],
                    }
                ],
            }
            self.assertEqual(ai.extract("x", "text", [b"\xff\xd8\xfftest"])["ask"], 150)
            payload = post.call_args.kwargs["json"]
            self.assertFalse(payload["store"])
            self.assertNotIn("tools", payload)
            self.assertTrue(payload["text"]["format"]["strict"])
            ai.api("x", "guard", url, mode="cached")
            self.assertFalse(
                post.call_args.kwargs["json"]["tools"][0]["external_web_access"]
            )
            r.status_code = 401
            with self.assertRaises(ai.Problem):
                ai.extract("x", "x")

    def test_import(self):
        at = AppTest.from_file("app.py", default_timeout=20)
        at.secrets["APP_PASSWORD"] = "test-only-long-password"
        at.run()
        at.text_input[0].input(at.secrets["APP_PASSWORD"])
        at.button[0].click().run()

        def widget(group, label):
            return next(w for w in group if w.label == label)

        widget(at.radio, "Workspace").set_value("AI desk").run()
        widget(at.text_input, "Listing URL").input(url)
        at.text_area[0].input("iPhone 15 128GB unlocked good $150 pickup")
        with patch.object(ai, "extract", return_value=fixture()):
            widget(at.button, "Analyze listing").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(ai.read_files()[url]["pending"])
        next(c for c in at.checkbox if c.label.startswith("I checked")).check().run()
        widget(at.button, "Approve and add to Deal board").click().run()
        self.assertFalse(at.exception)
        self.assertFalse(ai.read_files()[url]["pending"])
        widget(at.radio, "Workspace").set_value("Deal board").run()
        self.assertTrue(len(at.dataframe[0].value))
        widget(at.radio, "Workspace").set_value("AI desk").run()
        for m in ["Find deals", "Web research", "Review library"]:
            widget(at.radio, "AI workspace").set_value(m).run()
            self.assertFalse(at.exception)

    def test_daily(self):
        d = dict(
            e.listing("Facebook", "iPhone 15 128GB unlocked", url, 120, 0),
            status="Inbox",
        )
        with patch.object(
            ai, "read_files", return_value={url: dict(approved=d)}
        ), patch.object(
            ai, "advise", return_value={"answer": "test"}
        ) as call, patch.dict(
            os.environ, {"DATABASE_URL": os.getenv("TEST_DATABASE_URL") or "test"}
        ), patch.object(
            db, "connect", side_effect=self._local()
        ):
            daily.run()
            daily.run()
            self.assertEqual(call.call_count, 1)
            self.assertEqual(daily.latest()["answer"], "test")

    def _local(self):
        original = db.connect
        from contextlib import contextmanager

        @contextmanager
        def connected():
            with patch.dict(
                os.environ, {"DATABASE_URL": os.getenv("TEST_DATABASE_URL", "")}
            ), original() as sql:
                yield sql

        return connected

    def test_flag(self):
        d = dict(
            e.listing("Facebook", "iPhone 15 128GB unlocked", url, 120, 0),
            status="Inbox",
            review_flag="Risk",
        )
        self.assertLess(e.evaluate(d)["score"], 40)
        self.assertEqual(len(ai.merged([d], {url: {"approved": d}})), 1)
