# Security and privacy review

Reviewed on 2026-12-20, on 2026-12-21 after checks without an account, staff accounts, the activity log and the optional
Gemini part were added, and on 2026-12-29 after the change to three roles, expert reviews, the QR scanner, search and imports. Done by reading the code, running the tests and looking at the running containers.

## What is protected, and how

| Risk | Protection | Checked by |
|---|---|---|
| Guessing passwords | Argon2id. Signing in pauses after 10 wrong passwords per email and address in 15 minutes, or 100 per address | `test_protection.py`, `test_auth.py` |
| Finding out who has an account | Signing in takes as long, and is refused in the same words, when the email is unknown | `test_auth.py` |
| Making yourself an admin | Registration creates a consumer, or a clinician who sees no package before an admin approves the account. Only an admin adds admins. Roles are read from the database on every request | `test_auth.py`, `test_admin_api.py` |
| Using an account that was switched off | Asked on every request, so it stops at once, also for somebody who is signed in | `test_addendum_api.py` |
| Seeing other people's checks or photos | Every route asks `services/access.py`. A check that is not yours looks the same as a missing one | `test_verifications_api.py`, `test_pipeline_api.py` |
| Opening checks that were made without an account | Each has a signed pass, which opens only that check, for 24 hours. It is no sign-in, and a sign-in is no pass. It is sent as a header, so it never stands in an address or a log | `test_addendum_api.py` |
| Consumers reading internal notes | They are left out of every answer to anybody but admins | `test_addendum_api.py` |
| Clinicians looking around | They open a package only as part of a request that came to them. After it was given to another one, it is closed to the first one | `test_workflows.py`, browser test |
| Changing the AI result afterwards | The request holds its own copy of the report, and no route writes to it. The clinician's answer is a separate record | `test_workflows.py` |
| Links in a scanned code | The text of a code is shown as plain text and never opened. Codes that are not about a medicine are not stored | `test_workflows.py` |
| Harmful import files | Only admins import. The size and the number of rows are limited, and each row is checked on its own | `test_workflows.py` |
| Learning what people search for | Searches are counted without the words | `test_workflows.py` |
| Harmful uploads | Only real JPEG and PNG content, with limits on bytes and pixels. Each photo is drawn again into a new file, which drops location data and anything hidden | `test_uploads.py` |
| Overloading the service | 30 checks per account in 10 minutes, 15 per address without an account, 120 searches a minute, 60 scans in 10 minutes, and 10 reports per hour. One photo is analysed at a time, and few password hashes at once | `test_protection.py`, `test_pipeline_api.py`, `test_addendum_api.py` |
| SQL injection | All queries go through SQLAlchemy with bound values. The API's database account cannot change tables | Code review, `test_mysql_schema.py` |
| Scripts injected into pages | React escapes all text, nothing inserts raw HTML, and the Content-Security-Policy only runs the site's own files | Code review, browser test |
| Formulas hidden in exported CSV files | Cells that start like a formula are made plain text | `test_admin_api.py` |
| Other websites calling the API | Only `FRONTEND_ORIGIN` is accepted. Sign-in uses a header, not a cookie | `test_protection.py` |
| Photos leaving the computer | The API and the database have no way out to the internet, unless `KEEP_OFFLINE=false`. The models' usage reports are switched off | Tried from inside the container |
| Gemini learning who somebody is | It gets the photo and a fixed text. The web lookup gets the medicine's name and strength. The website says so before a photo is chosen | `test_gemini.py` |
| Print on a package that gives Gemini orders | Its answer is checked and shortened, shown as text, and can only make a result stricter | `test_gemini.py` |
| Links from a web search | Only `https://` links are shown, and they do not learn which page they were opened from | `test_gemini.py`, code review |
| Changes that nobody can explain later | Sign-ins, account and record changes, reviews, notes, exports and deletions are logged together with the change. The log holds numbers, not emails or texts | `test_addendum_api.py` |
| Private data in logs | Logs hold the route, the answer and the time. No names, emails, visitor addresses, search words or error texts | `test_protection.py`, real logs |
| Keeping data for too long | Photos and everything read from them are deleted after 90 days (`RETENTION_DAYS`) | `test_retention.py` |
| Secrets in git or in the Docker images | `.env` and `config.txt` are ignored by both. `.env` is created with random values. The history was searched | `git log` search |
| Known weaknesses in packages | `npm audit` found none. `pip-audit` found one package, `setuptools`, which was updated. The addendum added no packages | 2026-12-20 |

The containers for the API and the website do not run as root.

The second review found two things, both corrected: photos that had been read a moment before were opened without
waiting for their turn, so many large ones at once could have used up the memory, and `config.txt` was missing in the
list of files that Docker leaves out. It never got into an image.

## Known limits

- **No HTTPS.** Passwords and photos are sent unencrypted, which is fine only on your own computer. Before anyone
  else uses it, put it behind a server with a certificate and set `FRONTEND_ORIGIN` to the `https://` address.
- **The demo passwords are public**, and the sign-in page fills them in, also for the admin. Set `APP_ENV=production` before real use, on a new database. This skips the demo
  accounts, but does not delete ones that already exist.
- **A token or pass cannot be taken back.** Signing out removes the token from the browser, but a copied one works until
  it expires, 60 minutes at most, and a copied pass for 24 hours. A new password does not end sign-ins on other
  devices before that. Switching an account off or changing its role takes effect at once.
- **An admin knows the first password of a staff account.** Ask the person to change it on the **Account** page. The app
  does not force them to.
- **Token and pass are readable by scripts on the page**, because they are kept in the tab's session storage. The
  Content-Security-Policy is what stops foreign scripts.
- **There is no email confirmation, password reset or second factor.**
- **Limits are counted in memory.** A restart clears them, and they work for one API process only.
- **In Docker Desktop, all visitors can share one address**, so the limits per address then count for everybody: 15
  checks in 10 minutes for all people without an account together. Raise `MAX_ANONYMOUS_CHECKS_PER_10_MINUTES` if many
  people use one installation.
- **With Gemini switched on, photos leave the computer**, and Google's terms apply to them. The API then also has general
  internet access.
- **The clinician sees who asked**: name, email and contact number, because the specification wants it. Only the one who has the request and
  admins do. A photo can also show something personal, such as a pharmacy label.
- **Nobody checks the registration number of a clinician automatically.** The admin has to do this before approving, because requests go
  to every approved clinician without another look.
- **Review texts, notes of the clinician and the activity log are kept** when the photo is deleted. Texts can contain whatever
  the person wrote.
- **Without an account, nobody can ask for their own photo to be deleted earlier.** It goes after 90 days like all others.
- **Files are not encrypted on the disk.** Use the disk encryption of the computer.

## Delete old photos now

The API does this by itself once a day. To run it at once:

```powershell
docker compose exec backend python -m app.services.retention
```
