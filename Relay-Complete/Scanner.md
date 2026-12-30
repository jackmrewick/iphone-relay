# Optional scanner settings

1. Under GitHub → repository → Settings → Secrets and variables → Actions → Variables set ZIP_CODE to 07470 and FB_RADIUS to 50. Change either as needed. The radius applies to email imports, not an optional third-party feed. Configure any external feed separately for local pickup.
2. Use Actions → Watch iPhones → Run workflow to test at least one configured source. Confirm the dashboard's Scanner timestamp. Set MONITOR_ENABLED to true under Variables for twice-hourly runs. Existing enabled schedules resume on push. Set it to false to pause. Check provider quotas and billing.

## Nationwide eBay

Keep your existing approved production EBAY_CLIENT_ID and EBAY_CLIENT_SECRET in GitHub Actions secrets. The scanner requests US fixed-price listings that ship to the destination ZIP and skips items with no shipping options. Unknown shipping costs need review. Confirm checkout price and delivery before buying. Default 3 pages, up to 600 results per run. Newest first, no guarantee of complete coverage.

## Try Facebook for free before connecting anything

1. In Facebook Marketplace set Wayne, NJ and 50 miles, choose local pickup if available, search for iPhone and save the search. Enable saved-search notifications. Look for email delivery in your Facebook notification settings. Some accounts get only push or in-app notifications. Those cannot be read by this feature.
2. Wait for a real alert. In Gmail on a computer open the message and select the three-dot More menu beside Reply, then Download message. Keep the .eml file private. Only use listing alerts, never login or security emails.
3. Sign into your own private Relay app. Switch off Sample data. Go to **Add listings → Test or import Facebook alert emails**. Upload the .eml and check the preview. This sends the message to your Streamlit server for processing in memory. The app saves only selected listing fields on import. Multiple messages can be tested together.
4. If no usable results appear, stop here. Do not buy a service or connect Gmail to fix an incompatible email. Messages need an item link and a single explicit price associated with iPhone text. Images alone, app-only alerts, generic search links and many redirected links will not work. The parser never visits a Facebook page.
5. If the test works, confirm the From address ends in @facebookmail.com. The automated reader only processes this sender domain. A matching From address alone does not authenticate an offer. Confirm all details on Facebook.

## Optional automatic email import

1. Use a separate Gmail inbox exclusively for these alerts. Never provide your personal inbox password or Facebook credentials. Have your email provider forward just Marketplace listing alerts to this dedicated inbox, preserving the original From address. Test the forwarded copy too. Avoid forwarding login alerts, codes or personal messages. Keep alerts in Inbox.
2. On that dedicated account enable two-step verification and create an [app password](https://myaccount.google.com/apppasswords) if available. App passwords grant broad mailbox access even though Relay opens the inbox read-only. If unavailable, keep using batch uploads. Revoke the password when you stop using the feature.
3. In GitHub Actions **Secrets**, add ALERT_GMAIL with the dedicated Gmail address and ALERT_APP_PASSWORD with its app password. Do not put either in source code, Streamlit, chat or repository Variables. No paid provider or FACEBOOK_FEED_URL is needed for this route.
4. Run Watch iPhones manually. Check **Scanner → Local email**. The count includes repeated matches, deduplicated by item URL. Each run considers at most 50 recent matching emails under 2 MB, using messages dated within 24 hours. No new messages can legitimately yield zero results. The board excludes flagged phones by default. Uncheck Exclude flagged to review unknown carriers.
5. Confirm the Facebook search origin and radius in Facebook. The importer trusts miles printed in the alert. It cannot independently geolocate a seller. Distances above FB_RADIUS are skipped. Missing distance goes to Needs details, where you can confirm pickup after checking the link. Missing storage must also be verified. Ranked alerts assume free pickup. Account for gas, tolls and travel under Other costs.

The scanner never makes offers or purchases. Email coverage depends on Facebook delivery and format. The included tests use synthetic email and simulated APIs. The new diagnostics do not establish whether your cloud database is healthy.
