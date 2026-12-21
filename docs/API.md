# API guide

The complete, always current description is at http://localhost:8010/docs, where every route can be tried out.
This page explains what that page cannot.

## Sign in

Checking a package needs no account, see [below](#without-an-account). For everything else, `POST /api/auth/login`
returns an `access_token`. Send it with every other request:

```
Authorization: Bearer <access_token>
```

A token is valid for 60 minutes (`ACCESS_TOKEN_MINUTES`). The role is looked up in the database on each request, so
a changed role takes effect at once.

## Routes

| Route | Who may use it | What it does |
|---|---|---|
| `POST /api/auth/register` | Anyone | Creates a consumer account. No other role can be chosen |
| `POST /api/auth/login` | Anyone | Signs in |
| `GET /api/auth/me`, `PATCH /api/auth/me` | Signed in | Your own account, and changing your name |
| `POST /api/auth/password` | Signed in | Changes your password. Needs the current one |
| `GET /api/features` | Anyone | Whether Gemini is set up, the demo accounts, and how long a pass lasts |
| `POST /api/verifications/preview` | Anyone | Reads a photo (form field `image`). Nothing is saved |
| `POST /api/verifications` | Anyone | Checks a photo and saves the result |
| `GET /api/verifications/progress/{key}` | Anyone | Which step your running check is at |
| `GET /api/verifications/history` | Signed in | Your checks. `scope=suspicious` (staff) or `scope=all` (admin) shows others' |
| `GET /api/verifications/export` | Signed in | The same list as CSV or PDF, with the same limits on who sees what |
| `GET /api/verifications/{id}` | Owner, admin, and other staff if suspicious | One result |
| `GET /api/verifications/{id}/image` | The same | Its photo |
| `GET /api/verifications/{id}/external` | The same | What is publicly known about the medicine's name. Needs a Gemini key |
| `PATCH /api/verifications/{id}/notes` | Staff who may see the check | Professional notes. Consumers never get them |
| `GET /api/stats` | Staff | Numbers for the statistics page |
| `POST /api/reports` | Whoever may see the check | Requests a review. The result itself is not changed |
| `GET /api/reports` | Signed in | Your reports and the answers to them |
| `/api/admin/users`, `/api/admin/reports`, `/api/admin/stats` | Admin | Accounts, reviews, numbers |
| `/api/admin/manufacturers`, `/api/admin/medicines`, `/api/admin/batches` | Admin | Reference records |
| `GET /api/activity` | Admin | Who signed in and who changed what. Filters: `event_type`, `actor`, `date_from`, `date_to` |
| `GET /api/health` | Anyone | Whether the API reaches its database |

*Staff* means pharmacists, healthcare professionals and admins. A check that you may not see is answered with 404,
exactly like one that does not exist, so nobody can find out which ids are in use.

### Sending the form with the photo

Next to `image`, `POST /api/verifications` takes `medicine_name`, `composition`, `batch_number`, `manufacturer`,
`manufacturing_date` and `expiry_date`. Send dates as they are printed, such as `02/2028`.

- **Left out**: the app uses what it reads itself.
- **The same as it reads**: nothing changes.
- **Different**: your value is used, and the result lists the field in `fields_edited_by_user` with what the photo said.
- **Empty**: the package does not say it.

### Without an account

The answer to `POST /api/verifications` then holds an `access_pass`. Send it as `X-Check-Pass` to open this check, its
photo and its review, for `CHECK_PASS_HOURS` hours. It opens nothing else.

### What a result holds

`verification_status`, `explanation`, `recommendation`, `issues`, `evidence` and `confidence` (0 to 100: how much could be
read and compared, not the chance of being genuine). `fields` and `other_fields` compare the print with the record,
`record` is the matched batch, and `quality`, `qr`, `opinion`, `visual` and `models` say how it was checked.

### Following a check

Send any random `X-Check-Key` header (16 to 64 letters, digits or `-`) with the photo. While it is being
checked, `GET /api/verifications/progress/{key}` tells which step is running. Only your own keys work.

## Errors

Every error has the same shape:

```json
{
  "detail": "The photo could not be analysed because part of the service failed. Nothing was verified. Try again in a moment.",
  "code": "analysis_unavailable",
  "retryable": true
}
```

`retryable` says whether sending the same request again can help. Form errors also have `fields`, a list of
`{"field", "message"}`.

**An error is never a result.** When one comes back, nothing was verified and nothing was saved.

### Too many requests

Limits against misuse answer with status 429, `"retryable": true` and a `Retry-After` header in seconds:

| Code | Limit | Setting |
|---|---|---|
| `too_many_attempts` | Wrong passwords in 15 minutes | `MAX_WRONG_PASSWORDS` |
| `too_many_accounts` | New accounts per hour from one address | `MAX_NEW_ACCOUNTS_PER_HOUR` |
| `too_many_checks` | Checks per account in 10 minutes, and as many previews | `MAX_CHECKS_PER_10_MINUTES` |
| `too_many_checks` | The same per address, without an account | `MAX_ANONYMOUS_CHECKS_PER_10_MINUTES` |
| `too_many_reports` | Review requests per hour from one address, without an account | `MAX_ANONYMOUS_REPORTS_PER_HOUR` |

## Deleted details

Photos and the text read from them are deleted after `RETENTION_DAYS` days. Each check has a `clear_date`, the day
this will happen. Afterwards `cleared` is `true`, the read details are empty, and the photo answers with 404. The
result, its date and its reports stay.
