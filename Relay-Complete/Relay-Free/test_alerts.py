import unittest, os
from unittest.mock import patch
from email.message import EmailMessage
from email.utils import formatdate
import alerts, storage, scan


def msg():
    m = EmailMessage()
    m["From"] = "notify@facebookmail.com"
    m["Date"] = formatdate()
    m.set_content(
        "".join(
            f'<a href="https://www.facebook.com/marketplace/item/{i}/?ref=test">iPhone 15 Pro 128GB unlocked {text}</a>'
            for i, text in enumerate(
                [
                    "$240 8 miles",
                    "$260 51 mi",
                    "$300",
                    "$260 $380 5 mi",
                    "$340 shipping only",
                    "no price",
                ]
            )
        ),
        subtype="html",
    )
    return m.as_bytes()


class AlertTests(unittest.TestCase):
    def test_radius(self):
        data = alerts.extract(msg())
        self.assertEqual([d["price"] for d in data], [240, 300])
        self.assertEqual([d["ship"] for d in data], [0, None])
        self.assertEqual(len(alerts.extract(msg(), 7)), 1)

    def test_mail(self):
        with patch.dict(
            os.environ,
            dict(ALERT_GMAIL="test", ALERT_APP_PASSWORD="test", FB_RADIUS="50"),
        ), patch.object(alerts.imaplib, "IMAP4_SSL") as imap:
            client = imap.return_value.__enter__.return_value
            client.select.return_value = ("OK", [])
            client.uid.side_effect = [
                ("OK", [b"1 2"]),
                ("OK", [(b"", msg())]),
                ("OK", [(b"", msg())]),
            ]
            self.assertEqual(len(alerts.mailbox()), 2)
            client.select.assert_called_once_with("INBOX", readonly=True)

    def test_safe_error(self):
        self.assertNotIn(
            "secret",
            storage.diagnosis(Exception("password authentication failed secret")),
        )

    def test_shipping(self):
        with patch.dict(
            os.environ,
            dict(EBAY_CLIENT_ID="mock", EBAY_CLIENT_SECRET="mock", ZIP_CODE="07470"),
        ), patch.object(scan, "session") as api:
            api.post.return_value.json.return_value = {"access_token": "mock"}
            api.get.return_value.json.return_value = dict(
                itemSummaries=[
                    dict(
                        price=dict(currency="USD", value=123),
                        itemWebUrl="https://www.ebay.com/itm/123",
                        title="iPhone 13",
                    )
                ]
            )
            self.assertEqual(scan.ebay(), [])
            self.assertIn(
                "deliveryPostalCode:07470", api.get.call_args.kwargs["params"]["filter"]
            )
