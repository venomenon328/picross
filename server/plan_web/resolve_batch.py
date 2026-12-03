"""Actions entry point for main-integrated idea resolutions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from tools.plan_web.idea_resolution import GitSource, RequestError, push_batches, recovery_batch, verify_history
from . import admin
from .contracts import INBOX, SHA, Fault, decode, fields, token
from .provider import GitHub
from .service import Service

REPOSITORIES = frozenset({"venomenon328/picross", "venomenon328/picross-plan-web-a01"})
MAIN_REF = "refs/heads/main"


def event_batches(source, repository, event, ref, head, payload):
    if repository not in REPOSITORIES or ref != MAIN_REF or event not in {"push", "workflow_dispatch"}:
        raise RequestError("Only main push and operator recovery in an approved repository are supported")
    if payload["repository"]["full_name"] != repository:
        raise RequestError("Workflow event repository mismatch")
    token(head, SHA)
    if event == "push":
        if (payload["ref"] != MAIN_REF or payload["after"] != head
                or any(payload[key] is not False for key in ("created", "forced", "deleted"))):
            raise RequestError("Expected an ordinary main push with a complete event range")
        before = payload["before"]
        token(before, SHA)
        return push_batches(source, before, head)
    inputs = payload["inputs"]
    fields(inputs, "batch_id integration_main")
    if head not in source.history(source.main) or not source.contains(inputs["integration_main"], head):
        raise RequestError("Recovery commit is outside the main history observed at dispatch")
    return (recovery_batch(source, inputs["batch_id"], inputs["integration_main"]),)


def binding(batches):
    payload = [(batch.identifier, batch.integration, batch.observed_data_head, batch.requests) for batch in batches]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def result_row(request, state, *, head=None, revision=None, code=None):
    return dict(entry_id=request["entry_id"], operation_id=request["operation_id"],
                expected_revision=request["expected_revision"], decision=request["status"],
                status=state, data_head=head, revision=revision, code=code)


def run_batch(provider, batch):
    """Validate the original observation, then let the shared writer resolve each entry."""
    if provider is None:
        return [result_row(row, "open_unconfirmed", code="credential_missing") for row in batch.requests]
    try:
        origin = provider.read(batch.observed_data_head)
        initial = provider.read()
        if not provider.contains(origin.head, initial.head):
            return [result_row(row, "conflict", head=initial.head, code="observation_unreachable")
                    for row in batch.requests]
    except Fault as exc:
        return [result_row(row, "open_unconfirmed", code=exc.code) for row in batch.requests]
    except (ValueError, LookupError, TypeError, OSError):
        return [result_row(row, "open_unconfirmed", code="observation_unconfirmed") for row in batch.requests]

    service = Service(provider, runtime=None)
    results = []
    for row in batch.requests:
        identifier = row["entry_id"]
        original = origin.docs[INBOX]["entries"].get(identifier)
        if not original or original["status"] != "open" or original["revision"] != row["expected_revision"]:
            results.append(result_row(row, "conflict", head=initial.head,
                                      revision=original["revision"] if original else None, code="observation_mismatch"))
            continue

        def verify(snapshot, key, status, result):
            if snapshot.docs[INBOX]["entries"][key] != original:
                raise Fault("revision_conflict", current_revision=snapshot.docs[INBOX]["entries"][key]["revision"])
            if origin.head not in (snapshot.head, *snapshot.parents) and not provider.contains(origin.head, snapshot.head):
                raise Fault("write_conflict")
            try:
                admin.verify_closure(provider, snapshot, key, status, result)
            except (ValueError, LookupError, TypeError) as exc:
                raise Fault("invalid_request") from exc

        try:
            confirmed = service.resolve(row, verify, with_confirmation=True)
            if confirmed["replayed"] and not provider.contains(origin.head, confirmed["data_head"]):
                raise Fault("write_unconfirmed", retryable=True)
            results.append(result_row(row, "replayed" if confirmed["replayed"] else "confirmed",
                                      head=confirmed["data_head"], revision=confirmed["revision"]))
        except Fault as exc:
            state = "conflict" if exc.status in (400, 404, 409) else "open_unconfirmed"
            results.append(result_row(row, state, revision=exc.error["current_revision"], code=exc.code))
        except (ValueError, LookupError, TypeError, OSError):
            results.append(result_row(row, "open_unconfirmed", code="validation_or_readback_failed"))
        if results[-1]["data_head"] is None:
            try:
                latest = provider.read()
                current = latest.docs[INBOX]["entries"].get(identifier)
                results[-1].update(data_head=latest.head, revision=current["revision"] if current else None)
            except (Fault, ValueError, LookupError, TypeError, OSError):
                pass
    return results


def report(batch, results):
    document = dict(batch_id=batch.identifier, integration_main=batch.integration,
                    observed_data_head=batch.observed_data_head, results=results,
                    recovery="Rerun the same event, or dispatch on main with this batch_id and integration_main.")
    line = json.dumps(document, sort_keys=True)
    print(line, flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as handle:
            handle.write(f"### Batch `{batch.identifier}` at `{batch.integration}`\n\n")
            handle.write("| Entry | Operation | Decision | Status | Expected → observed revision | Data head | Detail |\n")
            handle.write("| --- | --- | --- | --- | --- | --- | --- |\n")
            for row in results:
                handle.write("| {entry_id} | {operation_id} | {decision} | {status} | {expected_revision} → "
                             "{revision} | {data_head} | {code} |\n".format(**row))
            handle.write("\n" + document["recovery"] + "\n\n")
    return all(row["status"] in {"confirmed", "replayed"} for row in results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("detect", "write"))
    args = parser.parse_args()
    root = Path.cwd()
    latest = subprocess.check_output(["git", "rev-parse", "refs/remotes/origin/main"], cwd=root).decode().strip()
    source = GitSource(root, latest)
    head = os.environ["GITHUB_SHA"]
    if source.git("rev-parse", "HEAD").decode().strip() != head:
        raise RequestError("Checkout does not match the workflow SHA")
    repository = os.environ["GITHUB_REPOSITORY"]
    batches = event_batches(source, repository, os.environ["GITHUB_EVENT_NAME"],
                            os.environ["GITHUB_REF"], head, decode(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(
                                encoding="utf-8")))
    if args.stage == "detect":
        print(f"Verified {len(batches)} new or explicitly selected batches at {head}.")
        if batches and os.environ.get("PLAN_WEB_RESOLUTION_ENABLED") != "true":
            for batch in batches:
                print(f"Pending batch {batch.identifier} at {batch.integration}.")
            raise RequestError("Resolution writer awaits operator activation. Rerun after activation or use bound recovery.")
        for batch in batches:
            verify_history(source, batch)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
            output.write(f"has_batches={'true' if batches else 'false'}\nbinding={binding(batches)}\n")
        return 0

    if not batches or binding(batches) != os.environ["PLAN_WEB_BATCH_BINDING"]:
        raise RequestError("Writer batch binding differs from the read-only gate")
    credential = os.environ.get("PLAN_WEB_ACTIONS_TOKEN")
    provider = GitHub(repository, credential) if credential else None
    successful = True
    for batch in batches:
        successful = report(batch, run_batch(provider, batch)) and successful
    return 0 if successful else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RequestError as exc:
        print(str(exc), flush=True)
        raise SystemExit(1) from None
    except (ValueError, LookupError, TypeError, OSError, subprocess.CalledProcessError):
        print("Resolution source could not be verified.", flush=True)
        raise SystemExit(1) from None
