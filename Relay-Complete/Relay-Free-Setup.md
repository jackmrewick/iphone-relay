# Relay 2.1 | Free AI configuration

Install the complete package using README.md first. Keep your accounts on free plans without paid billing.

## 2. Create your Gemini key

1. Sign in to [Google AI Studio](https://aistudio.google.com/apikey). Use an eligible adult account for your US business. Create or choose a separate Gemini project marked Free. Do not link a billing account or choose a paid tier. If paid setup is required, stop and check your project's eligibility.
2. Click Create API key, select that project and copy the key into your password manager. Keep keys out of chat and source files.
3. Open your app's Settings → Secrets in Streamlit. Leave APP_PASSWORD and DATABASE_URL unchanged. Add these lines above any bracketed sections, replacing the example key. Replace any existing AI_PROVIDER setting rather than duplicating it.

```toml
AI_PROVIDER = "gemini"
GEMINI_API_KEY = "paste-your-google-key-here"
```

4. Save and reboot. Open **AI desk → Test your AI connection → Test extraction**. The expected result is iPhone 15, 128 GB, $225. This uses one Gemini request with a fictional offer, no web lookup and no saved record. “Key set” alone only verifies that a value exists.
5. Google may review or use free-tier inputs and outputs for improvement. Do not submit personal, confidential or sensitive information. Crop out names, faces, messages, contact information, addresses, account details, IMEIs and serial numbers. Use only information you have permission to process. [Google terms](https://ai.google.dev/gemini-api/terms) · [Google pricing](https://ai.google.dev/gemini-api/docs/pricing)

## 3. Add free web research and link lookup

1. Create a free Researcher account at [Tavily](https://app.tavily.com/). Copy the API key. Keep pay-as-you-go off. The published free allowance is 1,000 credits per month, with one credit for a basic search. This is independent of Gemini limits. [Credit details](https://docs.tavily.com/documentation/api-credits)
2. In the same Streamlit Secrets window add one more top-level line, save and reboot.

```toml
TAVILY_API_KEY = "paste-your-tavily-key-here"
```

3. Open AI desk → Web research. Ask “How does Apple recommend checking battery health on an iPhone 15?” Expect an answer with numbered links. Check the sources yourself. Each search sends the query to Tavily, then sends up to five excerpts and the question to Gemini. Search results never update your workbook automatically.

## 4. Import and review phones

- Paste a full listing address under AI desk → Import. Use the numeric facebook.com/marketplace/item/ or ebay.com/itm/ address, opening short share links first. Save link only makes no AI calls.
- Analyze listing looks for existing Relay data first if no evidence was supplied. Otherwise, with search enabled, it sends the normalized URL to Tavily and accepts only a matching item ID. This uses search snippets, does not sign into Facebook, and cannot guarantee price, current availability or coverage. Your link stays saved if there is no match.
- For best results add a cropped screenshot or paste the whole redacted description with the link. Up to three PNG or JPEG images, 5 MB each. This skips Tavily and uses a Gemini extraction request. The provider processes the supplied material. Relay saves the URL and structured draft, not the raw uploads, in your database.
- Check storage, price, condition, battery, ownership claims and delivery against the original. Unknown is not confirmation. Verify local pickup and shipping separately. Direct URL imports do not enforce distance. Enter zero inbound cost only if appropriate. Update taxes and other expenses in the sidebar.
- Approve to add the record to Deal board. Imported records remain under Review library past 24 hours. Older offers and changed scanner prices can be flagged. Uncheck Exclude flagged to inspect them.
- Find deals compares up to 20 ranked, non-hidden listings. Try “Which three meet my target and what should I check first?” Only the financial summaries and your question go to the model. Confirm any proposed status change. Profit calculations use Python and your workbook. The AI cannot purchase, message sellers or deploy code.

## 5. Optional daily review

Skip this section while testing. A daily report is independent of the eBay and Facebook scanner. It uses recent records already in your database, including reviewed imports.

1. In your private GitHub repository open Settings → Secrets and variables → Actions. Under Secrets add GEMINI_API_KEY as the raw value without quotes. Confirm DATABASE_URL matches Streamlit. No search key is needed for the daily report.
2. Under Variables set AI_PROVIDER to gemini and AI_DAILY_ENABLED to true. Use Actions → Relay daily AI review → Run workflow to test with a recently approved phone. View AI desk → Find deals for the dated report.
3. The workflow is scheduled for 12:17 UTC and attempts at most one AI review per New York calendar day, including manual runs. It skips an empty shortlist. It uses the last 24 hours and workbook defaults including zero additional purchase tax. It may use GitHub Actions minutes. Disable by setting AI_DAILY_ENABLED to false.

## 6. Limits and future upgrades

- A 429 or credit limit error stops that request. Wait for quota reset or use the original Add listings and Price check tools. There is no automatic switch to OpenAI. Check limits in your own dashboards. Quotas change and no minimum number of Gemini requests is guaranteed.
- For 400, 401 or 403, check the key, project eligibility, region and model access. For a missing AI desk check your main branch and root folder. A missing search key still allows direct text and screenshot analysis.
- You can later upgrade Gemini in Google AI Studio or explicitly switch AI_PROVIDER to openai and supply OPENAI_API_KEY in Streamlit. If using the optional daily job, separately change the GitHub variable and key. OpenAI mode uses its own paid search. Do not make those changes during free testing.
- Tests use synthetic data, mocked provider responses and a temporary local database. Check live keys using Test extraction before relying on real listings.
