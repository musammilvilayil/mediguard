# API guide

The complete, always current description is at http://localhost:8010/docs, where every route can be tried out.
This page explains what that page cannot.

## Sign in

`POST /api/auth/login` returns an `access_token`. Send it with every other request:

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
| `GET /api/auth/me` | Signed in | Your own account |
| `POST /api/verifications` | Signed in | Checks a photo (form field `image`) |
| `GET /api/verifications/progress/{key}` | Signed in | Which step your running check is at |
| `GET /api/verifications/history` | Signed in | Your checks. `scope=suspicious` (staff) or `scope=all` (admin) shows others' |
| `GET /api/verifications/export` | Signed in | The same list as CSV or PDF, with the same limits on who sees what |
| `GET /api/verifications/{id}` | Owner, admin, and other staff if suspicious | One result |
| `GET /api/verifications/{id}/image` | The same | Its photo |
| `GET /api/stats` | Staff | Numbers for the statistics page |
| `POST /api/reports` | Signed in | Reports a result. The result itself is not changed |
| `GET /api/reports` | Signed in | Your reports and the answers to them |
| `/api/admin/users`, `/api/admin/reports`, `/api/admin/stats` | Admin | Roles, report reviews, activity |
| `/api/admin/medicines`, `/api/admin/batches` | Admin | Reference records |
| `GET /api/health` | Anyone | Whether the API reaches its database |

*Staff* means pharmacists, healthcare professionals and admins. A check that you may not see is answered with 404,
exactly like one that does not exist, so nobody can find out which ids are in use.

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
| `too_many_checks` | Checks per account in 10 minutes | `MAX_CHECKS_PER_10_MINUTES` |

## Deleted details

Photos and the text read from them are deleted after `RETENTION_DAYS` days. Each check has a `clear_date`, the day
this will happen. Afterwards `cleared` is `true`, the read details are empty, and the photo answers with 404. The
result, its date and its reports stay.
