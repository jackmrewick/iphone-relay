import os, tempfile, unittest, time
from unittest.mock import patch, MagicMock
from pathlib import Path
import engine as e, storage as db, scan


def phone(title="iPhone 15 Pro 256GB Good unlocked"):
    return e.listing(
        "eBay", title, "https://www.ebay.com/itm/test/123?tracking=a", 200, 8
    )


class Radar(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for p in [
            patch.object(db, "LOCAL", Path(temp.name) / "test.db"),
            patch.dict(
                os.environ, {"DATABASE_URL": os.getenv("TEST_DATABASE_URL", "")}
            ),
        ]:
            p.start()
            self.addCleanup(p.stop)

    def test_book(self):
        self.assertEqual(len(e.prices), 92)
        for (m, s), values in e.prices.items():
            self.assertEqual(e.identify(m + " " + s), (m, s))
            self.assertEqual(len(values), 9)
            for g, price in values.items():
                x = e.evaluate(phone(), key=(m, s), g=g)
                self.assertGreater(price, 0)
                self.assertTrue(1 <= x["score"] <= 100)
                self.assertAlmostEqual(x["facebook"], price * 0.9 - 218)
                if g in e.grades[:4]:
                    self.assertAlmostEqual(x["swappa"], price * 0.93 - 233)
                else:
                    self.assertIsNone(x["swappa"])

    def test_cap(self):
        c = dict(e.defaults, tax=0.065)
        d = phone()
        cap = e.evaluate(d, c, repair=30)["cap"]
        for delta in (0, 1):
            x = e.evaluate(dict(d, price=cap + delta), c, repair=30)
            self.assertEqual(x["profit"] >= 75, delta == 0)

    def test_danger(self):
        for t in [
            "iCloud locked",
            "unlocked bad IMEI",
            "unlocked cracked screen",
            "carrier unknown",
            "unlocked for parts",
            "unlocked READ",
        ]:
            self.assertLess(e.evaluate(phone("iPhone 16 Pro 512GB " + t))["score"], 40)
        self.assertEqual(e.grade("Good BH 77%"), "Weak battery")
        self.assertEqual(e.grade("back cracked"), "Back crack")
        self.assertIsNone(e.identify("iPhone 15 Pro Max 256GB 512GB"))
        self.assertIsNone(e.identify("iPhone 15 Pro"))
        self.assertIsNone(e.identify("iPhone 13 Mini 128GB box only"))

    def test_csv(self):
        row = (
            e.header
            + "\nFacebook,iPhone 15 128GB,https://www.facebook.com/marketplace/item/123,200,0,Good"
        )
        self.assertEqual(e.parse(row.encode())[0]["g"], "Good")
        for bad in ["nan", "-1", "inf", "0"]:
            with self.assertRaises(ValueError):
                e.parse(row.replace("200", bad).encode())
        with self.assertRaises(ValueError):
            e.parse(row.replace("facebook.com", "facebook.com.other").encode())

    def test_storage(self):
        d = phone()
        db.save([d, d], "test")
        db.mark(d["url"], "Saved")
        db.save([dict(d, price=199)], "test")
        records, notes = db.fetch()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["status"], "Saved")
        self.assertEqual(records[0]["price"], 199)
        db.save([dict(d, end=1)], "test")
        self.assertEqual(db.fetch()[0], [])

    def test_ebay(self):
        x = dict(
            title="iPhone 15 Pro 256GB",
            price=dict(value="350", currency="USD"),
            itemWebUrl=phone()["url"],
            shippingOptions=[dict(shippingCost=dict(value="6", currency="USD"))],
        )
        with patch.dict(
            os.environ,
            dict(EBAY_CLIENT_ID="mock", EBAY_CLIENT_SECRET="mock", PAGES="2"),
        ), patch.object(scan, "session") as api:
            api.post.return_value.json.return_value = {"access_token": "mock"}
            api.get.return_value.json.side_effect = [
                dict(next="next", itemSummaries=[x, dict(x, itemGroupHref="multi")]),
                dict(itemSummaries=[x]),
            ]
            items = scan.ebay()
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["ship"], 6)
            self.assertEqual(api.get.call_args.kwargs["params"]["offset"], 200)

    def test_failure(self):
        with patch.dict(
            os.environ,
            dict(EBAY_CLIENT_ID="mock", LOCAL_SCAN="1", FACEBOOK_FEED_URL=""),
        ), patch.object(scan, "ebay", side_effect=ValueError("never log secrets")):
            with self.assertRaises(SystemExit):
                scan.main()
            self.assertEqual(db.fetch()[1]["eBay"][1], "Failed (ValueError)")

    def test_ui(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file("app.py", default_timeout=20)
        at.secrets["APP_PASSWORD"] = "test-only-long-password"
        at.run()
        self.assertFalse(at.dataframe)
        at.text_input[0].input(at.secrets["APP_PASSWORD"])
        at.button[0].click().run()
        at.toggle[0].set_value(True).run()
        self.assertTrue(len(at.dataframe[0].value) > 0)
        at.toggle[0].set_value(False).run()
        for page in ["Price check", "Price book", "Scanner", "Add listings"]:
            at.radio[0].set_value(page).run()
            self.assertFalse(at.exception)


if __name__ == "__main__":
    unittest.main()
