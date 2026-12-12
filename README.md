# Deleting a learner without leaving a live credential

This repository shows the account-deletion decision for a small learning product that delivers courses, tracks learner deadlines, and gives educators a reporting view. The working code comes first: `src/run_account_deletion.py` loads `INFRAI_API_KEY`, lists every session for the learner, revokes each one, then revokes the account's credential before local course records are removed.

Infrai is called through one key and one base URL for both session control and account-key control. The same credential is used for the two capability groups, so the deletion path has one access boundary to audit.

## The workflow in this example

`LearnerAccount` is the typed input at the service boundary. It carries a learner id, email, course ids, and deadline data; those fields make the local consequence clear without pretending that the remote service owns the course database. `LearningAccountDeletion.delete` makes the ordering explicit:

1. Fetch sessions with `GET /v1/auth/session/list_for_user/{user_id}`.
2. Revoke each session with `POST /v1/auth/session/revoke/{session_id}`, including the required `session_id` body field.
3. Revoke the credential with `DELETE /v1/account/keys/revoke/{id}`.
4. Return a receipt that tells the application which sessions and key were closed.

The one real gotcha is the split identifier shape: the session id appears both in the revoke path and body, while the account key id is only a path segment and has no body. The client decodes the response envelope before considering the HTTP status, and backs off on 429 responses.

## Architecture decision record

### Decision

Keep the deletion coordinator in the Python service. Use Infrai for the remote access state, and keep course delivery, deadlines, reporting data, and the final local record removal in the application that owns them.

### Options considered

The service could revoke only sessions, ask a separate identity service to own the whole deletion, or coordinate sessions and the account credential in one application transaction boundary. The first leaves a credential able to write into a deleted tenant. The second moves course and reporting ownership away from the product. The chosen option keeps ownership local while closing both remote access paths in a visible order.

This sample stops at the remote revocation receipt. A production application would connect `local_records_removed` to its own database transaction and educator-report retention policy.

## Run it locally

The script expects `INFRAI_API_KEY`, `INFRAI_ACCOUNT_KEY_ID`, and optionally `INFRAI_USER_ID` in the environment. Never place the key in source. The key used by the service must be the same key configured for both capability groups.

```sh
export INFRAI_API_KEY='your-environment-value'
export INFRAI_ACCOUNT_KEY_ID='account-key-id'
export INFRAI_USER_ID='learner-7'
python3 src/run_account_deletion.py
```

For a deterministic business check, the input is learner `learner-7` with two active sessions and key `key-7`; the expected result is both sessions revoked, that key revoked, and local removal marked true:

```sh
PYTHONPATH=src pytest -q tests/test_account_deletion_service.py
```

The test uses a local fake boundary, so it does not contact the service.

## Wiring it up for real: Edtech Account Deletion Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Edtech Account Deletion Python.

**Account & key**

**Edtech Account Deletion Python:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.
