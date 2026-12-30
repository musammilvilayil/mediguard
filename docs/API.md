# API guide

The complete, always current description is at http://localhost:8010/docs, where every route can be tried out.
This page explains what that page cannot.

## Sign in

Verifying a package, comparing prices, scanning codes and searching medicines need no account, see
[below](#without-an-account). For everything else, `POST /api/auth/login`
returns an `access_token`. Send it with every other request:

```
Authorization: Bearer <access_token>
```

A token is valid for 60 minutes (`ACCESS_TOKEN_MINUTES`). The role is looked up in the database on each request, so
a changed role takes effect at once.

## Routes

| Route | Who may use it | What it does |
|---|---|---|
| `POST /api/auth/register` | Anyone | Creates a consumer account. A `role` is refused |
| `POST /api/auth/register/professional` | Anyone | Creates the account of a clinician, which an admin has to approve |
| `POST /api/auth/login` | Anyone | Signs in |
| `GET /api/auth/me`, `PATCH /api/auth/me` | Signed in | Your own account, and changing your name or contact number |
| `POST /api/auth/password` | Signed in | Changes your password. Needs the current one |
| `GET /api/features` | Anyone | Whether Gemini is set up, the demo accounts, and how long a pass lasts |
| `POST /api/verifications/preview` | Anyone | Reads a photo (form field `image`). Nothing is saved |
| `POST /api/verifications` | Anyone | Checks a photo and saves the result |
| `GET /api/verifications/progress/{key}` | Anyone | Which step your running check is at |
| `GET /api/verifications/history` | Signed in | Your checks. `scope=suspicious` or `scope=all` (admin) shows others' |
| `GET /api/verifications/export` | Signed in | The same list as CSV or PDF, with the same limits on who sees what |
| `GET /api/verifications/{id}` | Owner and admin | One result |
| `GET /api/verifications/{id}/image` | The same | Its photo |
| `GET /api/verifications/{id}/external` | The same | What is publicly known about the medicine's name. Needs a Gemini key |
| `GET /api/verifications/{id}/prices` | The same | Products of exactly the same formulation, with their prices |
| `PATCH /api/verifications/{id}/notes` | Admin | Internal notes. Nobody else gets them |
| `GET /api/medicines`, `/suggestions`, `/{id}` | Anyone | Medicine information search. `q` finds part of a name or ingredient |
| `GET /api/medicines/{id}/prices` | Anyone | Products of exactly the same formulation, with their prices, and the two suggested ones |
| `GET /api/rare-medicines`, `/filters`, `/{id}` | Anyone | Medicines for rare diseases. Names of diseases are not searched |
| `POST /api/qr/scans`, `/api/qr/scans/image` | Anyone | Compares the text of a code, or a photo of one, with the records |
| `GET /api/qr/scans/mine`, `POST /api/qr/scans/{id}/report` | Signed in, approved clinician | Your scans, and reporting a difference |
| `POST /api/expert-reviews`, `GET /api/expert-reviews/mine` | Signed in | Asks for an expert review of a suspicious result, and your requests |
| `GET /api/expert-reviews/assigned`, `POST …/{number}/start`, `PUT …/draft`, `POST …/send` | The clinician who has it | The work on a request |
| `GET /api/expert-reviews/{number}`, `POST …/close` | Its sender, its clinician, admin | One request, such as `MR-1001` |
| `GET /api/notifications`, `POST /api/notifications/read` | Signed in | Your messages |
| `POST /api/reports` | Whoever may see the check | Reports a problem with a result. The result itself is not changed |
| `GET /api/reports` | Signed in | Your reports and the answers to them |
| `/api/admin/users`, `/api/admin/reports`, `/api/admin/stats`, `/api/admin/analytics` | Admin | Accounts, flagged reports, numbers |
| `/api/admin/expert-reviews`, `/professionals`, `/{number}/assign` | Admin | All requests, the work of each clinician, giving a request to another one |
| `/api/admin/qr-scans` | Admin | Scans that need a look, and the decision on them |
| `/api/admin/imports` | Admin | CSV and Excel files, empty templates, and earlier imports |
| `/api/admin/manufacturers`, `/api/admin/medicines`, `/api/admin/batches` | Admin | Reference records |
| `/api/admin/ingredients`, `medicine-information`, `prices`, `qr-codes`, `rare-medicines`, `country-status`, `availability`, `clinical-trials`, `sources` | Admin | The other records. `PATCH` replaces the whole record |
| `GET /api/activity` | Admin | Who signed in and who changed what. Filters: `event_type`, `actor`, `date_from`, `date_to` |
| `GET /api/health` | Anyone | Whether the API reaches its database |

A check or request that you may not see is answered with 404, exactly like one that does not exist, so nobody can find out which
numbers are in use. A clinician (role `HEALTHCARE_PROFESSIONAL`) sees a package only as
part of a request that came to them.

### Sending the form with the photo

Next to `image`, `POST /api/verifications` takes `medicine_name`, `composition`, `batch_number`, `manufacturer`,
`manufacturing_date` and `expiry_date`. Send dates as they are printed, such as `02/2028`.

- **Left out**: the app uses what it reads itself.
- **The same as it reads**: nothing changes.
- **Different**: your value is used, and the result lists the field in `fields_edited_by_user` with what the photo said.
- **Empty**: the package does not say it.

### Without an account

The answer to `POST /api/verifications` then holds an `access_pass`. Send it as `X-Check-Pass` to open this check, its
photo, its prices and its review, for `CHECK_PASS_HOURS` hours. It opens nothing else.

To ask for an expert review of such a check, register, sign in, and send both headers with `POST /api/expert-reviews`. The check
then belongs to the new account.

### An expert review

`PENDING` → `ASSIGNED` → `IN_REVIEW` → `RESPONSE_SENT` → `CLOSED`. A new request goes straight to the clinician with the fewest open
ones, so it is `ASSIGNED` at once. It is `PENDING` only while there is no clinician. The request keeps a copy of the AI report from the day it was
sent. No route changes that copy. A draft is seen by its clinician only, and the answer needs `package_observations` and
`professional_assessment`.

### A scanned code

`scan_status` is `VERIFIED_INFORMATION`, `UNREGISTERED_CODE`, `INFORMATION_MISMATCH` or `UNABLE_TO_VERIFY`. The first one says that
the code agrees with the records. It is no proof that the medicine is genuine, because a code can be copied.

### What a result holds

`verification_status`, `explanation`, `recommendation`, `issues`, `evidence` and `confidence` (0 to 100: how much could be
read and compared, not the chance of being genuine). `fields` and `other_fields` compare the print with the record,
`record` is the matched batch, and `quality`, `qr`, `opinion`, `visual` and `models` say how it was checked.

`finding` says in one sentence what was found, such as "No batch number was found on this side", and `next_step` what to do
about it. Lists of checks have `finding` too. `ingredients` names the active ingredients with what they are used for (`uses`)
and the `source` of that text. Both are `null` when nothing is on file.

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
| `too_many_reports` | Reported problems per hour from one address, without an account | `MAX_ANONYMOUS_REPORTS_PER_HOUR` |
| `too_many_searches` | Searches and suggestions per minute from one address | `MAX_SEARCHES_PER_MINUTE` |
| `too_many_scans` | Scanned codes from one address in 10 minutes | `MAX_SCANS_PER_10_MINUTES` |

## Deleted details

Photos and the text read from them are deleted after `RETENTION_DAYS` days. Each check has a `clear_date`, the day
this will happen. Afterwards `cleared` is `true`, the read details are empty, and the photo answers with 404. The
result, its date and its reports stay.
