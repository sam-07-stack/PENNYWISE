# PENNYWISE

A navy-and-beige personal finance tracker built for a college hackathon. Start with a fictional student profile. The demo is ready once Flask is running and works with the bundled charts and fonts offline.

## 1. What you can demonstrate

- **Overview.** PennyPulse shows balance, monthly income, expenses and savings. SpendSmart highlights the leading category and budget use. Money Wrapped shows monthly changes and links to reports.
- **Transactions.** Add, edit, delete, filter and sort income, expenses and transfers. Choose Auto to categorise merchants such as Swiggy, or enter a custom category. Classify spending as essential, discretionary or unclassified.
- **Accounts.** Connect either fictional bank, view its sample balance, sync fictional data, disconnect, and import a CSV. Use the payment-method filters for UPI, cash, card and bank transfers.
- **Planning.** Set overall and category budgets, contribute to virtual goals, and track upcoming bills and subscriptions. See alerts in the workspace notification menu.
- **Analytics and reports.** Explore six database-backed charts. Print a monthly report or save it as PDF in the browser. Export the month's transactions as CSV.
- **PennyImpact.** Review self-classified spending, budgeting and savings progress. Explore the project's intended links to SDGs 4, 8, 10 and 12. Settings includes Pocket Planner, What-If Simulator and expense splitting.

## 2. Software, libraries and APIs

| Component | Job | Setup |
|---|---|---|
| Python 3.11+ | Runs the backend | Install [Python for Windows](https://www.python.org/downloads/windows/). |
| VS Code | Edits and runs the project | Install [VS Code](https://code.visualstudio.com/) and the **Python** extension by Microsoft. The extension helps with editing. |
| Flask | Reads browser requests and sends pages or data back | Installed by pip. |
| python-dotenv | Reads settings from the local `.env` file | Installed by pip. |
| SQLite | Stores records in one local database file | Included with Python. |
| Chart.js 4.4.9 | Draws the six chart types and tooltips | Bundled locally under `static/js/` with its license. No account, key, Node.js or internet at runtime. |
| Firebase Authentication | Email and password registration, verification, login and password reset | Optional for the demo, required for individual Firebase accounts. Free Spark plan available for this email/password demo, subject to quotas. Google account required to configure a project. |
| Google Sign-In | Signs in through Firebase's Google provider | Uses the same Firebase project and config. A test Google account is needed to try it. |
| Local mock banking API | Supplies fictional bank and UPI records | Already enabled. No account, key, payment or actual bank credentials. |

## 3. Files and where they go

Extract the ZIP first. It contains the folder **PENNYWISE**. Open that folder in VS Code and keep the files in the paths shown below. With the ZIP, extraction creates every source folder and places all code files automatically.

```text
PENNYWISE/
  app.py               Flask pages and JSON endpoints
  auth.py              Firebase ID-token account lookup
  bank_api.py          Fictional bank feed and CSV reading
  calculations.py      Money, dates and summaries
  categorisation.py    Merchant keyword rules
  database.py          SQLite connection and tables
  requirements.txt
  .env.example
  .gitignore
  README.md
  templates/
    base.html, components.html, index.html, login.html, dashboard.html
    transactions.html, accounts.html, budget.html, savings.html
    analytics.html, bills.html, profile.html, impact.html, report.html, error.html
  static/
    css/style.css, css/dashboard.css, css/responsive.css
    js/script.js, js/transactions.js, js/auth.js, js/charts.js
    js/chart.umd.js, js/Chart.js-LICENSE.md
    images/           Local font files, licenses and goal artwork
  data/
    mock_bank_data.json
    sample_transactions.csv
  tests/
    test_app.py
```

If copying files individually, create `PENNYWISE`, then `templates`, `static/css`, `static/js`, `static/images`, `data` and `tests` inside it. Place each full file at its matching path. Database setup creates `instance/` the first time the app runs.

## 4. Database setup

The command in Section 6 creates `PENNYWISE/instance/pennywise.sqlite3` and prints **PENNYWISE database ready.** Every later start checks that the tables exist. Demo login adds an isolated fictional workspace for that browser. The session cookie lets that browser return to the same demo after sign-out. A private window creates a separate workspace.

The seven tables are `users`, `transactions`, `accounts`, `categories`, `budgets`, `savings_goals` and `bills`. SQLite amounts are integers in paise. ₹250.50 is stored as 25050. Transfers are excluded from income, expenses, savings and budget use. Available balance uses active demo accounts' opening balances plus recorded net cash flow across the ledger. Goal contributions are virtual and do not change this balance. Bills are reminders, so record the payment under Transactions to count it as spending. Paying a recurring bill advances one occurrence. Monthly savings equals income minus expenses. A selected month with no income shows a dash for savings rate.

To inspect the database, open the SQLite file in [DB Browser for SQLite](https://sqlitebrowser.org/) or run the following from the project root after initialising it. It should print the seven table names.

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; db=sqlite3.connect('instance/pennywise.sqlite3'); print(db.execute('SELECT name FROM sqlite_master WHERE type=?', ('table',)).fetchall())"
```

## 5. API configuration

### Firebase Authentication and Google Sign-In

The code is included. Use the demo immediately, or follow these steps to connect a Firebase test project. Verify registration, Google sign-in and password reset with your own test project before relying on them in a presentation.

1. Sign in at the [Firebase Console](https://console.firebase.google.com/). Select **Create a project** and follow the prompts. Google Analytics is optional for this project. The project dashboard should open when creation finishes.
2. Under **Project settings → General → Your apps**, add a **Web** app with the **</>** icon. Enter a nickname such as `pennywise-web` and register the app. Firebase shows a `firebaseConfig` object. Hosting is unnecessary for local testing.
3. In **Authentication**, select **Get started** and enable **Email/Password** under **Sign-in method**. To enable Google, open **Google** on the same tab, enable it and choose a project support email. Save both providers and check their status is enabled. [Email/password documentation](https://firebase.google.com/docs/auth/web/password-auth) · [Google sign-in documentation](https://firebase.google.com/docs/auth/web/google-signin)
4. Under **Authentication → Settings → Authorized domains**, add `localhost` if missing. Use `http://localhost:5000` in your browser for Firebase testing.
5. After copying `.env.example` as shown in Section 6, open **PENNYWISE/.env**. Replace the empty values after the equals signs using the matching fields from Firebase. Use the web app settings from a single project.

   | Replace this line's value in `.env` | Copy this field |
   |---|---|
   | `FIREBASE_API_KEY=` | `apiKey` |
   | `FIREBASE_AUTH_DOMAIN=` | `authDomain` |
   | `FIREBASE_PROJECT_ID=` | `projectId` |
   | `FIREBASE_APP_ID=` | `appId` |

   Firebase's public web app config identifies the project. No service account key is required. Flask sends the ID token to [Firebase's account lookup endpoint](https://docs.cloud.google.com/identity-platform/docs/reference/rest/v1/accounts/lookup) to check who signed in and creates a separate Flask session. Keep the Flask session secret and the database private.
6. Restart Flask. Open **Sign in** from the landing page. The email/password form and Google button should appear. Register with an email inbox you control for testing. Follow the verification email and sign in. Test **Forgot password?**, then test **Continue with Google**. Registration and password reset buttons need an internet connection. Set `DEMO_ENABLED=0` if you want to hide the fictional demo.

### Mock bank and CSV

No setup is required. The project already includes `PENNYWISE/data/mock_bank_data.json` and local endpoints in `PENNYWISE/app.py`. On **Accounts**, select a demo bank and click **Connect**, then **Sync transactions**. Expect four new entries, including two UPI transactions and one transfer. A second sync reports four duplicates. Each demo account has a separate feed identity and a link to its synced transactions.

For CSV, download **Sample CSV** from Accounts or choose `PENNYWISE/data/sample_transactions.csv`. The fixed example dates are in **November 2026**. Select that month to see them in month-based views. The starter headers are `date,amount,kind,name,method`. Optional headers are `notes,category,intent,ref`. Use positive rupee amounts, ISO dates such as `2026-11-05`, types `Income`, `Expense` or `Transfer`, and methods `Cash`, `UPI`, `Card` or `Bank Transfer`. Use a unique reference per CSV transaction or leave it blank to deduplicate on date, amount, merchant, type and method. Imports accept UTF-8 CSV up to 1 MB and 3,000 rows, and report invalid and repeated rows.

Setu, Gemini, Google Cloud Vision and EmailJS are outside this build. The local bank mock, Python insights and in-app reminders cover the demo flows. Receipt scanning and reminder emails are optional extensions. No optional API keys need to be obtained.

### Local endpoints

All endpoints below use the current signed-in user. Browser forms send a CSRF token, a random value that prevents another site from submitting actions as the signed-in user. JSON clients send the same token via the `X-CSRF-Token` header with the session cookie. JSON amounts returned by Flask are paise. Form and API inputs for rupee amounts accept strings such as `"250.50"`.

| Method | Paths |
|---|---|
| GET | `/api/dashboard`, `/api/transactions`, `/api/transactions/<id>`, `/api/budgets`, `/api/savings`, `/api/bills`, `/api/analytics`, `/api/bank/accounts`, `/api/bank/feed?account=<id>`, `/api/reports` |
| POST | `/api/transactions`, `/api/budgets`, `/api/savings`, `/api/bills`, `/api/categories`, `/api/profile`, `/api/bank/connect`, `/api/bank/disconnect`, `/api/bank/import`, `/api/bank/sync` |
| PUT / DELETE | `/api/transactions/<id>`, `/api/budgets/<id>`, `/api/savings/<id>`, `/api/bills/<id>` |

Flask renders the initial page and processes the form actions. JavaScript handles charts, the transaction editor, calculators, theme, mobile navigation and Firebase sign-in.

## 6. Windows VS Code setup

1. Install Python. If using the classic installer, select the option to add Python to PATH if available. Extract the ZIP. In VS Code select **File → Open Folder** and choose **PENNYWISE**, the folder with `app.py`.
2. Select **Terminal → New Terminal**, then use the **PowerShell** profile. Run:

   ```powershell
   Get-Location
   Get-ChildItem -Name
   py --version
   ```

   The folder listing should include `app.py`, `requirements.txt`, `templates` and `static`. The version should be Python 3.11 or newer. If `py` is unavailable but `python --version` works, use `python -m venv .venv` below.
3. Create the virtual environment, which gives PENNYWISE its own Python libraries:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   Activation usually shows `(.venv)` at the start of the prompt. The next commands use the environment's Python directly, so they work even if PowerShell blocks activation. You can also choose **Command Prompt** in VS Code and run `.venv\Scripts\activate.bat` there to activate it.
4. In PowerShell, install the dependencies and create settings if this is a fresh copy:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   Get-Item .env
   ```

   Pip should show successful installation or already satisfied requirements. The last command should list `.env`. Leave its Firebase values blank for the demo. On a local run Flask generates a session key in `instance/` if none is configured.
5. Initialise SQLite and start Flask:

   ```powershell
   .\.venv\Scripts\python.exe -m flask --app app init-db
   .\.venv\Scripts\python.exe -m flask --app app run
   ```

   The terminal should say **PENNYWISE database ready.** and display a local server URL. Keep the terminal open. Visit [http://localhost:5000](http://localhost:5000) and select **Try the demo**. To stop, press **Ctrl+C** in the terminal. To restart after editing code or settings, rerun the second command.

## 7. Test the project

Run the included automated checks from `PENNYWISE/`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The final line should be `OK`. Tests use a separate temporary SQLite database.

| Try it | Expected result |
|---|---|
| Try the demo and then sign out in Settings | Seeded dashboard appears. Signed-out dashboard sends you to sign-in. |
| Register and verify email, then sign in | Firebase creates the account. A verified sign-in opens an empty personal workspace. |
| Google sign-in and reset password | Google opens its sign-in popup. The email account can receive a Firebase reset link. |
| Add ₹500.25 at Swiggy as a UPI expense with Auto | Food is selected and monthly spending increases by ₹500.25. Savings falls by the same amount. |
| Add ₹1,000 income and ₹100 transfer | Income and savings increase by ₹1,000. The transfer is visible in history and leaves totals untouched. |
| Edit an amount and delete the transaction | History, dashboard and analytics update. Restart Flask and check the edited ledger persisted. |
| Add a Food limit near existing expenditure | 80% usage triggers Near limit. Spending above 100% triggers Exceeded. |
| Add ₹4,800 to the fictional Campus trip goal | The goal reaches 100% and appears in Notifications. |
| Connect and sync a demo bank twice | The first sync adds four entries. The second reports four duplicates. |
| Import the sample twice | The first upload adds four entries. The second skips four duplicates. |
| Change analytics period or category | The chart data and labels refresh for the selected view. |
| Export a report and print | CSV downloads. Print opens the browser dialog where you can choose Save as PDF. |
| Pay a one-time bill, then mark unpaid | Its status flips both ways. A recurring bill advances the due date when paid. |
| Toggle dark mode and reload | The theme stays selected in that browser. Narrow the browser and open the mobile menu. |
| Split ₹10 by 3 and take the PennyImpact quiz | One person pays ₹3.34 and two pay ₹3.33. The quiz gives immediate feedback. |

Firebase's live registration, Google OAuth and email delivery require your own configured project. Windows setup should be confirmed on your computer. See the delivery message for checks run during development.

## 8. Common errors

| Error | Fix |
|---|---|
| `py` or `python` is not recognised | Install Python, close VS Code, reopen it and check its version again. |
| PowerShell blocks `Activate.ps1` | Use the direct `.\.venv\Scripts\python.exe` commands in Section 6. |
| `No module named flask` | Run pip with the exact same virtual environment executable that starts Flask. |
| Flask cannot import `app` | Open the folder containing `app.py` and check the terminal's location. |
| Port 5000 is busy | Run `.\.venv\Scripts\python.exe -m flask --app app run --port 5001` and open `http://localhost:5001`. |
| Changes to `.env` do not appear | Press Ctrl+C, restart Flask, and check Windows saved the file as `.env`. |
| `auth/unauthorized-domain` | Add `localhost` in Firebase and visit the site using that exact hostname. |
| `auth/operation-not-allowed` | Enable the matching Firebase provider. |
| Firebase rejects a valid-looking login | Confirm the email was verified and all four settings are from the same Firebase project. |
| CSV imports but the overview does not change | Match the overview month to the statement dates and check the imported, duplicate and invalid counts. |
| Refresh-and-retry message after editing | Reload the page. A stale tab can carry a CSRF token from an earlier login. |

## 9. Optional deployment

Use the local server for the hackathon. If deploying later, a Python host needs HTTPS and a persistent folder for SQLite. On Render, create a Python Web Service from your repository, attach a persistent disk (a paid feature), mount it at `/var/data`, and set `DATABASE_PATH=/var/data/pennywise.sqlite3`. Use one service instance for this SQLite setup.

- Build command `pip install -r requirements.txt gunicorn`
- Start command `gunicorn app:app --bind 0.0.0.0:$PORT`
- Set `COOKIE_SECURE=1` and choose a stable random `SECRET_KEY`. To generate one locally, run `.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"`.
- Add the deployed hostname to Firebase Authorized domains if using Google sign-in. Enter Firebase settings in the host's environment variable settings.

[Render Flask deployment](https://render.com/docs/deploy-flask) · [Render persistent disks](https://render.com/docs/disks)

SDG materials reference [United Nations Sustainable Development Goals](https://www.un.org/sustainabledevelopment/) and the [UN communications materials](https://www.un.org/sustainabledevelopment/news/communications-material/).
