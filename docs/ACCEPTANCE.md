# Acceptance checklist

**28 of 28 passed** on 2026-12-29 at 15:06, at commit `7df18c4` with later changes, in 6 minutes.

`npm run accept` wrote this page. It starts a second, empty copy of MediGuard in Docker, uses it the way the website does, and removes it again. Points 1 to 12 come from the first instructions, 13 to 23 from the addendum, 24 to 28 from the specification of the platform (PLATFORM_SPEC.md).

| | What must work | Result | What was seen |
|---|---|---|---|
| 1 | One command starts everything, with sample data | Pass | Website, /docs and database answer after 49 s, 78 sample batches |
| 2 | Three roles sign in, registering works, admin routes are closed | Pass | Signed in as ADMIN, CONSUMER, HEALTHCARE_PROFESSIONAL. 20 admin requests refused with 403 |
| 3 | A readable photo gives a complete result in the history | Pass | APPEARS_GENUINE, evidence 99 of 100. Read: Samplomol 500, SMP2401A, 03/2025, 02/2028. Saved as check 1 |
| 4 | An unusable photo gives no verdict, and a tip | Pass | Blurry: Hold the phone still, tap the package to focus, and take the photo again. Empty table: Hold the phone still, tap the package to focus, and take the photo again. Use more even light, and put the package on a plain surface. |
| 5 | Conflict, unknown batch and match give the right answers | Pass | Wrong date: SUSPICIOUS. Unknown batch: UNABLE_TO_VERIFY. Matching record: APPEARS_GENUINE |
| 6 | Without a visual model the result says so | Pass | The visual model is not available, so the package's look was not checked. |
| 7 | A report is pending until an admin answers it | Pass | PENDING, then RESOLVED by Demo Admin at 2026-12-29T09:37 |
| 8 | A failure is never shown as a result | Pass | Database stopped: “The service could not reach its database. Nothing was verified. Try again in a moment.” Nothing saved. Afterwards: APPEARS_GENUINE |
| 9 | Exactly 26 tables, with foreign keys | Pass | 26 tables, 47 foreign keys, 14 rules on values. npm run test:mysql tries to break them |
| 10 | All tests pass and the website builds | Pass | 724 passed in 121.91s (0:02:01). Lint found nothing. Website built in 2.03s |
| 11 | The evaluation page holds measured numbers only | Pass | The page is exactly what the script makes from the saved results: blur, decisions, names, size, text. “Not trained” stands in 6 places |
| 12 | The README is enough to run it | Pass | 12 commands and 14 linked files exist, and its accounts work |
| 13 | Anybody can check a package without an account | Pass | Checked and opened again with the pass. Closed without it, and it opens nothing else |
| 14 | A visitor without an account can request a review | Pass | PENDING, sent by a CONSUMER without a name. A second one was refused |
| 15 | Reading a photo for the form saves nothing | Pass | 6 of 6 details read, quality 100 of 100. Still 7 checks and 7 photos |
| 16 | Corrected details are marked and cannot make a box genuine | Pass | “02/2030” on the box was typed over with the recorded 02/2028: marked as changed, and the answer is UNABLE_TO_VERIFY, not genuine |
| 17 | Every sample photo gets the promised answer | Pass | All 8 answers as in datasets/medicine_images/README.md. Photo score: blurry 70, clear 100 |
| 18 | A QR code that names another batch makes a package suspicious | Pass | The QR code names batch “TF40099”, but the package says “TF40018”. |
| 19 | Without a Gemini key everything works and says so | Pass | Not configured, and checks work. The web lookup is labelled “External reference, not proof of authenticity” |
| 20 | An admin adds staff and switches accounts off | Pass | Added, signed in, switched off (stopped at once, no new sign-in), switched on again |
| 21 | Internal notes are for admins only | Pass | Written and read by an admin only. A professional without the case sees nothing |
| 22 | Admins edit records, and the activity log shows it | Pass | Manufacturer, medicine and batch added. In use: not deletable. Afterwards: deleted. Log: signed_in 7, user_created 1, user_disabled 1, manufacturer_added 1, batch_added 1, report_reviewed 1, notes_changed 1, history_exported 1 |
| 23 | Visitors without an account are limited | Pass | 15 checks, then: “That was a lot of photos in a short time. Try again in 8 minutes.” Signed-in people are not affected |
| 24 | An expert review, from a guest to the answer | Pass | MR-1001: guest, new account, assigned, draft, answer, closed. 4 notifications. Others got 404, and the AI report stayed the same |
| 25 | The QR scanner tells the four answers apart | Pass | no-medicine: UNABLE_TO_VERIFY, other-expiry-date: INFORMATION_MISMATCH, registered-batch: VERIFIED_INFORMATION, registered-package: VERIFIED_INFORMATION, unknown-batch: UNREGISTERED_CODE |
| 26 | Anybody can search medicines, with their sources | Pass | “metfor” finds 9 medicines. Source: Jan Aushadhi product and MRP list |
| 27 | Rare disease medicines are found by name, not by disease | Pass | 56 medicines, 13 approved in India. Diseases find nothing |
| 28 | Prices of the same formulation, after a verification | Pass | 10 products of the same formulation, 0.62 to 2.14 rupees for one tablet |

## Not covered here

- **Real medicine packages.** All photos here are drawings of made-up products.
- **Trained models.** None existed on the day of this run, so only the path without them was checked. The package
  detector has been in use since 2026-12-30.
- **Live answers from Gemini.** There is no key. The code was tested with recorded answers.
- **A person who has never seen the project.** Point 12 checks that the commands, files and links in the README exist, not that the text is easy to follow.
