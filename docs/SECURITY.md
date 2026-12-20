# Security and privacy review

Reviewed on 2026-12-20 by reading the code, running the tests and looking at the running containers.

## What is protected, and how

| Risk | Protection | Checked by |
|---|---|---|
| Guessing passwords | Argon2id. Signing in pauses after 10 wrong passwords per email and address in 15 minutes, or 100 per address | `test_protection.py`, `test_auth.py` |
| Finding out who has an account | Signing in takes as long, and is refused in the same words, when the email is unknown | `test_auth.py` |
| Making yourself an admin | Registration always creates a consumer and refuses a `role` field. Roles are read from the database on every request | `test_auth.py`, `test_admin_api.py` |
| Seeing other people's checks or photos | Every route asks `services/access.py`. A check that is not yours looks the same as a missing one | `test_verifications_api.py`, `test_pipeline_api.py` |
| Harmful uploads | Only real JPEG and PNG content, with limits on bytes and pixels. Each photo is drawn again into a new file, which drops location data and anything hidden | `test_uploads.py` |
| Overloading the service | 30 checks per account in 10 minutes, one photo analysed at a time, few password hashes at once | `test_protection.py`, `test_pipeline_api.py` |
| SQL injection | All queries go through SQLAlchemy with bound values. The API's database account cannot change tables | Code review, `test_mysql_schema.py` |
| Scripts injected into pages | React escapes all text, nothing inserts raw HTML, and the Content-Security-Policy only runs the site's own files | Code review, browser test |
| Formulas hidden in exported CSV files | Cells that start like a formula are made plain text | `test_admin_api.py` |
| Other websites calling the API | Only `FRONTEND_ORIGIN` is accepted. Sign-in uses a header, not a cookie | `test_protection.py` |
| Photos leaving the computer | The API and the database have no way out to the internet. The models' usage reports are switched off | Tried from inside the container |
| Private data in logs | Logs hold the route, the answer and the time. No names, emails, visitor addresses, search words or error texts | `test_protection.py`, real logs |
| Keeping data for too long | Photos and everything read from them are deleted after 90 days (`RETENTION_DAYS`) | `test_retention.py` |
| Secrets in git | `.env` is ignored and created with random values. The history was searched | `git log` search |
| Known weaknesses in packages | `npm audit` found none. `pip-audit` found one package, `setuptools`, which was updated | 2026-12-20 |

The containers for the API and the website do not run as root.

## Known limits

- **No HTTPS.** Passwords and photos are sent unencrypted, which is fine only on your own computer. Before anyone
  else uses it, put it behind a server with a certificate and set `FRONTEND_ORIGIN` to the `https://` address.
- **The demo passwords are public.** Set `APP_ENV=production` before real use, on a new database. This skips the demo
  accounts, but does not delete ones that already exist.
- **A token cannot be taken back.** Signing out removes it from the browser, but a copied one works until it expires,
  60 minutes at most. A changed role takes effect at once.
- **The token is readable by scripts on the page**, because it is kept in the tab's session storage. The
  Content-Security-Policy is what stops foreign scripts.
- **There is no email confirmation, password reset or second factor.**
- **Limits are counted in memory.** A restart clears them, and they work for one API process only.
- **In Docker Desktop, all visitors can share one address**, so the limit per address then counts for everybody.
- **Staff see photos of suspicious checks** without the owner's name. A photo can still show something personal,
  such as a pharmacy label.
- **Report texts are kept** when the photo is deleted. They can contain whatever the person wrote.
- **Files are not encrypted on the disk.** Use the disk encryption of the computer.

## Delete old photos now

The API does this by itself once a day. To run it at once:

```powershell
docker compose exec backend python -m app.services.retention
```
