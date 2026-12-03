# Local write authorization and recovery

The communication checkbox in Zotero Settings → Advanced enables localhost access. It does not authorize library changes. Official local writes require Zotero 10+ and a runtime user grant. This helper does not automate the permission dialog or modify Zotero preferences.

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
python scripts/local_auth.py forget
```

- `status` checks whether a credential is stored for the currently running Zotero database. It does not show the key, prompt, or prove that Zotero still accepts it.
- `authorize` reuses a stored grant or opens the native dialog. Ask the user to select **Always Allow** if they want future runs to reuse it. No dummy item or write is performed. If they choose **Allow**, the command reports `not_saved` and exits with code 2; that one-shot grant is discarded on exit, so the next actual write will need authorization again.
- `forget` removes only this client's credential for the current database. It does not revoke Zotero's server-side grant. To revoke all remembered grants, the user can use Zotero Settings → Advanced → **Clear Write Authorizations**. On the next attempted write the client detects rejection and handles it as described below.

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
| `authorization_timeout` | Authorization did not complete within the wait; no item-write request was submitted. |
| `authorization_rate_limited` | Zotero limited native prompts. Stop rather than repeatedly opening dialogs. |
| `authorization_expired` | A key was explicitly rejected. The matching cache is removed without deleting a newer key saved by another task. |
| `unknown_requires_readback` | A write may have occurred or readback failed. Resume by inspecting actual state, never by blindly repeating a creation. |
| `already_verified` | All expected values/memberships are already present; zero writes and no authorization needed. |
| `partial` / `blocked` | Inspect per-item readback or the specific conflict; do not claim the downstream Word update is complete. |

For a cached key explicitly rejected with HTTP 401, `auto` permits **one** new native authorization request and rechecks current data before resubmitting. A rejection of a fresh grant stops. Cached-only mode stops immediately. Denial, timeout, rate limiting and uncertain write outcomes never trigger automatic resubmission.

```powershell
python scripts/library_metadata.py --plan work/plan.json --report work/write.json --apply --resume
```

Resume requires the exact same reviewed plan hash and database identity. The previous attempt stays in the report's `attempts` history. Current data is read first, completed operations are skipped and changed/conflicting records stop for review. This supports metadata-batch recovery, not automatic recovery of the whole manuscript workflow. If the user denied permission, wait for their explicit instruction to retry. A changed plan uses a fresh report.

Official references: [Zotero Local API](https://www.zotero.org/support/dev/web_api/v3/local_api#authorizing_writes), [Windows generic credential storage](https://learn.microsoft.com/en-us/windows/win32/api/wincred/ns-wincred-credentialw).
