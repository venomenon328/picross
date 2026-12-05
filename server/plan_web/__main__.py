"""Run the loopback service or one explicitly requested operator action."""
import argparse
from pathlib import Path
import sys
import uuid

from . import admin
from .contracts import Fault, INBOX, RES, check, decode, encode, serialized, utc
from .http import server
from .local import Runtime
from .provider import GitHub, StaleHead
from .security import Security
from .service import Service


def provider_probe(provider, confirmation):
    """Two competing writes from one head in a dedicated A01 repository."""
    from concurrent.futures import ThreadPoolExecutor
    check(confirmation == provider.repository and confirmation.lower() != "venomenon328/picross")
    before = provider.read()
    main = provider.head("main")
    attempts = []
    for _ in range(2):
        identifier, now = str(uuid.uuid4()), utc()
        entry = dict(name="A01-Probe", status="open", created_at=now, updated_at=now, revision=1,
                     resolution=None, last_operation=None)
        doc = before.docs[INBOX]
        attempts.append(serialized(INBOX, doc | {"entries": doc["entries"] | {identifier: entry}}))
    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(provider.commit, before.head, INBOX, raw) for raw in attempts]
        failures = [future.exception() for future in futures if future.exception() is not None]
        check(len(failures) == 1 and isinstance(failures[0], StaleHead))
        winners = [(f.result(), raw) for f, raw in zip(futures, attempts) if f.exception() is None]
    check(len(winners) == 1)
    oid, raw = winners[0]
    after = provider.read()
    check(after.head == oid and after.parents == [before.head] and after.blobs == before.blobs | {INBOX: raw}
          and provider.head("main") == main)
    return dict(repository=confirmation, parent=before.head, commit=oid, changed=INBOX, usage=provider.usage())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("serve", "init-security", "init-marker", "recover", "inbox"):
        commands.add_parser(name)
    migration = commands.add_parser("migrate")
    migration.add_argument("--main", required=True)
    migration.add_argument("--apply", action="store_true")
    upgrade = commands.add_parser("comments-upgrade")
    upgrade.add_argument("--expected-head")
    upgrade.add_argument("--apply", action="store_true")
    transfer = commands.add_parser("comments-transfer")
    transfer.add_argument("request", type=Path)
    transfer.add_argument("--apply", action="store_true")
    resolve = commands.add_parser("resolve")
    resolve.add_argument("request", type=Path)
    probe = commands.add_parser("provider-probe")
    probe.add_argument("--isolated-repository", required=True)
    args = parser.parse_args()
    cfg = decode(args.config.read_bytes().decode())
    runtime = Runtime(cfg["root"], cfg["state"])
    provider = GitHub(cfg["repository"], cfg["github_token"])
    service = Service(provider, runtime)
    security = Security(runtime.state, cfg)
    if args.action == "init-security":
        security.initialize()
        return
    if args.action == "init-marker":
        with runtime.writer():
            check(not runtime.marker.exists())
            runtime.write_marker(None)
        return
    if args.action == "serve":
        if runtime.marker.is_file():
            try:
                with runtime.report(), runtime.writer():
                    if runtime.pending():
                        service.recover(provider.read())
            except Fault:
                # The durable marker still fences activation and new reservations.
                pass
        with server(service, security, cfg.get("port", 8764)) as http:
            http.serve_forever()
    elif args.action == "recover":
        with runtime.report(), runtime.writer():
            pending = runtime.pending()
            if pending:
                service.recover(provider.read())
            result = {"pending": runtime.pending()}
    elif args.action == "migrate":
        result = admin.initialize(service, args.main, apply=args.apply)
    elif args.action == "comments-upgrade":
        result = admin.upgrade_comments(service, apply=args.apply, expected=args.expected_head)
    elif args.action == "comments-transfer":
        request = decode(args.request.read_bytes().decode())
        result = admin.transfer_comments(service, request, apply=args.apply,
                                          present=lambda plan: print(encode(plan).decode(), flush=True))
    elif args.action == "inbox":
        snapshot = provider.read()
        result = {"head": snapshot.head, "path": INBOX, "document": snapshot.docs[INBOX]}
    elif args.action == "provider-probe":
        result = provider_probe(provider, args.isolated_repository)
    else:
        request = decode(args.request.read_bytes().decode())
        result = service.resolve(request, lambda *params: admin.verify_closure(provider, *params))
    print(encode(result).decode().rstrip())


if __name__ == "__main__":
    try:
        main()
    except Fault as exc:
        sys.exit(exc.code)
