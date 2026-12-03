# Local write authorization and recovery

The communication checkbox in Zotero Settings → Advanced enables localhost access. It does not authorize library changes. Official local writes require Zotero 10+ and a runtime user grant. This helper does not automate the permission dialog or modify Zotero preferences.

| Permission | What it allows | What it does not grant |
| --- | --- | --- |
| Local API communication setting | Local programs can connect to Zotero | Permission to change library records |
| Zotero native write grant | Reviewed, user-authorized library operations | Approval for arbitrary edits, or permission to control the desktop |
| Host Computer Use permission | Explicitly permitted UI assistance, if the host supports it | Zotero write authorization or authority to choose a grant option |

Routine work uses Local API, Word COM and Python. With explicit user permission and host support, Computer Use may locate a dialog, inspect layout or assist a complex Word repair. This release does not click Allow, Always Allow or Deny on the user's behalf. Follow host handover rules when the user must operate a dialog; never bypass the grant mechanism.

## Normal operation

`library_metadata.py --apply` defaults to `--auth-mode auto`:

1. Read and validate the reviewed plan before requesting a grant.
2. Look for a saved authorization in the current Windows user's Credential Manager, keyed by the local API endpoint and Zotero `server_id`. Another database uses a different credential.
3. If no usable saved grant exists, record `awaiting_authorization`, request Zotero's native dialog and notify the user. **Allow** is used only for this batch. **Always Allow** is persisted only when Zotero returns `remember: true`.
4. Re-read current versions and revalidate the plan after authorization. Send one batch of up to 50 operations and verify the result by reading back.

The key is not a website API key and cannot be requested in advance from zotero.org. A stored local grant covers libraries the user can edit; it is not restricted to one collection. The reviewed plan still limits each actual operation. Never treat a remembered access grant as approval for unrelated actions.

All bundled metadata writes use the shared `Client.authorize()` path. If a task needs an explicitly authorized operation outside the narrow metadata CLI, reuse that authorization method rather than issuing a separate `local/authorize` request in a task script. The shared method returns only nonsecret status; never serialize `client.key`. The automatic version recheck, bounded 401 renewal and resume logic belong to `library_metadata.run`, not to arbitrary calls of `Client.request`.

If secure storage is unavailable, an interactive run can use the grant in memory and reports that persistence failed. It never falls back to a token file. Persistent storage is currently implemented for Windows only; other platforms retain the interactive memory-only path.

## Setup and diagnostics without library changes

```powershell
python scripts/local_auth.py status
python scripts/local_auth.py authorize
python scripts/local_auth.py authorize --timeout 300 --report "<private-run-directory>/preauthorization.json"
python scripts/local_auth.py authorize --renew --report "<private-run-directory>/preauthorization-renewal.json"
python scripts/local_auth.py forget
```

- `status` checks whether a credential is stored for the currently running Zotero database. It does not show the key, prompt, or prove that Zotero still accepts it.
- `authorize` reuses a stored grant or opens the native dialog. Ask the user to select **Always Allow** if they want future runs to reuse it. No dummy item or write is performed. If they choose **Allow**, the command reports `not_saved` and exits with code 2; that one-shot grant is discarded on exit, so the next actual write will need authorization again.
- `authorize --renew` explicitly requests a fresh native grant even if one is cached. It still makes zero item writes. Denial does not erase an unrelated or previously stored credential. Do not use it on every task or as an automatic reaction to a status-only check.
- Optional `--report` saves a nonsecret setup receipt before the dialog, and updates it on success, denial, timeout or a handled interruption. Choose a fresh path; an existing file is never intentionally overwritten. For manuscript tasks use the already allocated run directory. Before any manuscript is selected, use an explicitly chosen private setup directory, outside the installed skill. A failed setup is retried with a new receipt; setup receipts are not metadata `--resume` reports.
- `forget` removes only this client's credential for the current database. It does not revoke Zotero's server-side grant. To revoke all remembered grants, the user can use Zotero Settings → Advanced → **Clear Write Authorizations**. On the next attempted write the client detects rejection and handles it as described below.

All three commands identify the currently running Zotero database through read-only Local API access. `status` returning exit code 0 means the diagnostic succeeded; `not_cached` does not mean writes are authorized. Setup returns 2 on failure or `not_saved`, and 130 on a handled keyboard interruption. `next_action` explains what to do; no saved grant is validated with a dummy write. Preauthorization establishes access only, not approval of future bibliographic changes.

No key is printed, exported, copied into a report, or placed in the installable skill. Windows stores the generic credential for this user on this machine; it is not configured to roam to other computers.

## Modes for actual metadata writes

```powershell
python scripts/library_metadata.py --plan work/plan.json --report work/write.json --apply
python scripts/library_metadata.py --plan work/plan.json --report work/write.json --apply --auth-mode cached
python scripts/library_metadata.py --plan work/plan.json --report work/write.json --apply --auth-mode once
```

Use distinct fresh reports for distinct runs, or the explicit resume command below.

| Mode | Behavior |
| --- | --- |
| `auto` (default) | Reuse stored authorization; otherwise request the native dialog and persist only an explicit Always Allow grant. |
| `cached` | Never open an authorization dialog. Missing or rejected authorization stops with a recorded status, suitable for an unattended caller that will notify the user. |
| `once` | Ignore the saved credential and do not save the new one. Uses this process only; does not delete another existing saved grant. |

The default authorization wait is 300 seconds, configurable with `--auth-timeout` (1–3600). This is an HTTP wait, not a background task scheduler: run the process through a yielding execution tool, report that it is waiting, and let the user act. A late click after the client has exited does not resume that process.

## Failure and resume

The report is written atomically and retained on interruption. It contains only status/evidence, not the grant.

| Status | Meaning and next step |
| --- | --- |
| `awaiting_authorization` | Native grant request is waiting. Do not start another grant request in parallel. |
| `authorization_required` | Cached-only mode has no usable stored key. Authorize interactively before resuming. |
| `authorization_denied` | User/Zotero refused permission. No hidden retry. |
| `authorization_forbidden` | HTTP 403 without the documented `denied: true` response. Do not claim the user denied it; inspect communication settings and the dialog. |
| `authorization_timeout` | Authorization did not complete within the wait; no item-write request was submitted. |
| `authorization_rate_limited` | Zotero limited native prompts. Stop rather than repeatedly opening dialogs. |
| `authorization_expired` | A key was explicitly rejected. The matching cache is removed without deleting a newer key saved by another task. |
| `communication_disabled` | Initial Local API access returned HTTP 403; enable the communication checkbox, independently of write permission. |
| `local_api_unavailable` / `local_api_timeout` / `local_api_incompatible` | Check whether Zotero is running, reachable and compatible. No grant or item-write request was made by this failed setup. |
| `secure_storage_unavailable` / `not_saved` | Persistent storage failed, is unsupported, or only one-time Allow was granted. Never save a plaintext key. |
| `authorization_interrupted` | Ctrl+C while awaiting permission; no item write submitted. Inspect/dismiss a remaining dialog before retrying. |
| `unknown_requires_readback` | A write may have occurred or readback failed. Resume by inspecting actual state, never by blindly repeating a creation. |
| `already_verified` | All expected values/memberships are already present; zero writes and no authorization needed. |
| `partial` / `blocked` | Inspect per-item readback or the specific conflict; do not claim the downstream Word update is complete. |

For a cached key explicitly rejected with HTTP 401, `auto` permits **one** new native authorization request and rechecks current data before resubmitting. A rejection of a fresh grant stops. Cached-only mode stops immediately. Denial, timeout, rate limiting and uncertain write outcomes never trigger automatic resubmission.

Receipts retain operation states, the current phase, authorization events and `next_action`. Explain these statuses to the user; a saved file alone is not adequate notification. A handled interruption during write/readback becomes `unknown_requires_readback`. Abrupt process termination may leave the last atomic `writing` or `awaiting_authorization` state; do not interpret it as success. Preserve the document copy, research and reviewed plan, and read back before any resume. An authorization failure is a task-level problem, not a bibliographic mismatch: it does not itself require red/yellow citation marks.

```powershell
python scripts/library_metadata.py --plan work/plan.json --report work/write.json --apply --resume
```

Resume requires the exact same reviewed plan hash and database identity. The previous attempt stays in the report's `attempts` history. Current data is read first, completed operations are skipped and changed/conflicting records stop for review. This supports metadata-batch recovery, not automatic recovery of the whole manuscript workflow. If the user denied permission, wait for their explicit instruction to retry. A changed plan uses a fresh report.

Official references: [Zotero Local API](https://www.zotero.org/support/dev/web_api/v3/local_api#authorizing_writes), [Windows generic credential storage](https://learn.microsoft.com/en-us/windows/win32/api/wincred/ns-wincred-credentialw).
