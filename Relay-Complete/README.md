# Relay 2.1 | Complete repository

This package contains the entire application. It keeps your current Streamlit main file at Relay-Free/app.py. It reads the Excel workbook directly with Python's standard library. No openpyxl installation is required.

## Fastest repair if the rest of the app is already present

Open the private iphone-relay repository on GitHub and open Relay-Free. Upload the replacement engine.py from this package in that folder. Check it replaces the existing file on the branch used by Streamlit. Confirm iPhone-Resale.xlsx, storage.py and alerts.py are in the same folder. If any other file is missing, follow the complete install below.

## Complete install without deleting your GitHub repository

1. Back up your existing files, especially any changes to iPhone-Resale.xlsx. The copy here is the original workbook from this conversation. If yours is newer, use your recalculated Excel copy with the same name, sheet names and layout. Keep secrets in GitHub Actions and Streamlit settings. Never upload passwords, .env, secrets.toml or radar.db.
2. Extract Relay-Complete.zip. Open the extracted folder until you see README.md, Relay-Free, .github and .streamlit side by side. On Windows enable View → Show → Hidden items if needed.
3. In GitHub Desktop open your existing private iphone-relay repository. Fetch origin, pull the current branch, then choose Repository → Show in Explorer. Copy the CONTENTS of the extracted folder into that repository's top level. Merge same-named folders and replace the existing app files. Preserve the .git directory. Do not put Relay-Free inside another Relay-Free. Your website and database credentials stay where they are.
4. Check Changes. Make sure the updated file is Relay-Free/engine.py, and that Relay-Free/app.py, Relay-Free/requirements.txt and Relay-Free/iPhone-Resale.xlsx are all present. Check the workflow files in .github/workflows point to Relay-Free. Commit to your deployed branch and push origin. GitHub Desktop is recommended because browser uploads may miss hidden directories.
5. If using only the GitHub website, open the existing Relay-Free folder and choose Add file → Upload files. Select all individual files inside the extracted Relay-Free folder. Do not upload the ZIP or its enclosing folder. Commit the changes. For automated scans or daily reviews, separately replace the three files in .github/workflows at repository root using the copies in this ZIP. The root .streamlit/config.toml controls appearance and error display.
6. In Streamlit keep your existing app, private access, secrets and main file Relay-Free/app.py. Reboot once after GitHub shows the new commit. The login screen should display “Build 2.1”. No eBay or AI key is needed to log in. If the old openpyxl error remains, check the deployed branch and open Relay-Free/engine.py in GitHub. The file should contain “from zipfile import ZipFile”. A traceback importing openpyxl is from the previous code.
7. Sign in, turn on Sample data and check the Deal board and Price book. Turn samples off for real listings. Review the Actions → Check dashboard run. A simulated failure in an eBay test is expected when the suite ends in OK.

## Existing settings

Keep APP_PASSWORD (20 or more characters) and DATABASE_URL in Streamlit Secrets. The local SQLite fallback is temporary on Cloud. Use the same PostgreSQL connection URI in GitHub Actions for background jobs. The Excel reader uses saved values in Resale rows 8–99 and Settings C6–C9. Recalculate and save in Excel before replacing the workbook.

See Relay-Free-Setup.md for Gemini, Tavily and optional daily reviews. See Scanner.md for nationwide eBay and local Facebook alert imports. Existing schedules may resume after pushing if enabled. The optional GitHub variables MONITOR_ENABLED and AI_DAILY_ENABLED independently enable those jobs when set to true.

For local testing use Python 3.12. From inside Relay-Free run python -m pip install -r requirements.txt and python -m unittest -v. From repository root run python -m streamlit run Relay-Free/app.py after configuring your secrets.
