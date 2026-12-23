"""One reviewed locale per draft PR. Never stage the PE worktree or its queue."""
import tempfile
from pathlib import Path

from tools import ci_plan, i18n_model as model, i18n_preview as preview, i18n_sources as sources
from tools.puzzle_production import catalog_io as io
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import exact_keys
from . import language_release, publication, translation_receipts as receipts
from .translations import CONFLICT, blocked, read_source

ISSUE = "https://github.com/venomenon328/picross/issues/1326"


def summary(stock, installed):
    rows, retired = stock.inventory()
    states = [r["status"] for r in rows.values()]
    counts = {flag: sum(s[flag] for s in states)
              for flag in ("missing_source", "missing", "stale", "unchecked", "text_ready")}
    translated = sum(not (s["missing_source"] or s["missing"] or s["stale"]) for s in states)
    changes = {name: sum(r.status == name for r in stock.results.values())
               for name in ("local", "conflict", "unresolved")}
    reasons = [blocked(stock, r) for r in stock.results.values() if r.status != "public"]
    return dict(locale=stock.locale, private=stock.private, installed=installed, total=len(rows),
                translated=translated, retired=len(retired),
                own=sum(reason is None for reason in reasons), published=reasons.count("published"),
                legacy=stock.legacy, **changes, **counts)


REASONS = dict(unresolved="Herkunft ungeklärt", conflict="Konflikt mit main offen", retired="Text entfallen",
               missing_source="Deutsch fehlt", stale="Übersetzung veraltet", unchecked="nicht geprüft")


def selection(stock, keys):
    """The rows of exactly the chosen keys. Only proven own, resolved, current reviewed changes.

    Public or untouched, unresolved, conflicting, stale, unchecked, missing and retired keys
    never overlay main. Artwork and registration guards stay with the caller.
    """
    require(type(keys) is list and keys and all(type(key) is str for key in keys)
            and len(set(keys)) == len(keys), "Mindestens eine Änderung einzeln auswählen.")
    rows = {}
    for key in sorted(keys):
        result = stock.results.get(key)
        require(result is not None and result.status != "public", "Keine eigene Änderung · " + key)
        reason = blocked(stock, result)
        require(reason in (None, "published") and result.eligible,
                "Nicht auswählbar · " + REASONS.get(reason, "nicht geprüft") + " · " + key)
        rows[key] = result.effective
    return rows


def refuse_published(stock, rows, branch=None):
    """A value waiting in a proven PR is not offered twice. Only `branch` may repeat itself."""
    others = tuple(r for r in stock.receipts if r.branch != branch)
    for key, row in rows.items():
        number = receipts.pending(others, row)
        require(number is None, f"Bereits im PR #{number} · {key}")


def candidate(root, stock, rows):
    code = stock.locale
    model._policy(code, stock.forms)
    require(set(stock.forms) == {"one", "other"} and code != "en-GB",
            "Das Spiel unterstützt one und other. Für britisches Englisch bitte en öffnen.")
    current = sources.extract(root, read=read_source)
    require(model.encode(current, locale="de") == stock.german, CONFLICT)
    path = f"content/i18n/{code}.json"
    public = io.read(root, path, model.LIMIT, missing=True)
    require(public == stock.published, CONFLICT)
    old = model.decode(public, **stock.policy) if public else []
    merged = {row["key"]: row for row in old}
    changes = {}
    for key, row in sorted(rows.items()):
        before = merged.get(key)
        require(row != before, "Bereits in main · " + key)
        changes[key] = dict(before=before["text"] if before else None, after=row["text"])
        merged[key] = row
    # An empty selection never produces a translation PR, whatever else differs.
    require(changes, "Mindestens eine Änderung einzeln auswählen.")
    target = list(merged.values())
    states, _ = model.evaluate(current, target, **stock.policy)
    ready = sum(s["text_ready"] for s in states.values())
    files = {path: language_release.preserve_layout(public, old, target, stock.policy)
             if public else model.encode(target, **stock.policy)}
    extras = preview.extra_languages(root)
    if code not in (*preview.INSTALLED, *extras):
        files[preview.EXTRA] = model._bytes(sorted([*extras, code])) + b"\n"
        require(len(files[preview.EXTRA]) <= 16384, "Sprachliste zu groß.")
    for scope in preview.SCOPES:
        name = f"game/data/i18n-{scope}-{code}.json"
        data, _ = preview._project(current, target, scope=scope, root=root, **stock.policy)
        require(len(data) <= model.LIMIT, "Sprachressource zu groß.")
        if data != io.read(root, name, model.LIMIT, missing=True):
            files[name] = data
    return dict(changes=changes, ready=ready, total=len(states),
                files={k: io.checksum(v) for k, v in files.items()}), files


def prepare_tree(repo, main, files, branch, code):
    plan = model._bytes(dict(format="development-ci-plan/v1", issue=ISSUE,
                             package="PE-I18N-" + code, modules=["tools.production", "native.core"],
                             purpose="Sprachprojektion und Spielauswahl für " + code,
                             omitted="Nur Sprachdaten. Kein geänderter Editor, keine Bild- oder Speicherlogik.",
                             test_changes=[], core_change=None,
                             evidence=dict(mode="none", purpose=None, expires=None))) + b"\n"
    path = publication.plan_path(branch)
    ci_plan.inventory(repo.git, main, addition=(path, plan))
    changes = []
    with tempfile.TemporaryDirectory(dir=repo.base) as tmp:
        env = {"GIT_INDEX_FILE": str(Path(tmp)/"index")}
        repo.git("read-tree", main, env=env)
        for name, data in {**files, path: plan}.items():
            entry = repo.text("ls-tree", main, "--", name)
            require(not entry or entry.startswith("100644 blob "), "Unerwarteter Dateityp.")
            sha = repo.text("hash-object", "-w", "--stdin", data=data)
            repo.git("update-index", "--add", "--cacheinfo", "100644," + sha + "," + name, env=env)
            changes.append(dict(path=name, mode="100644", sha=sha, status="M" if entry else "A"))
        tree = repo.text("write-tree", env=env)
        paths = repo.git("diff-tree", "-r", "--no-renames", "--name-only", "-z", main, tree)
        require(set(paths.decode().split("\0")[:-1]) == set(files) | {path}, CONFLICT)
    return tree, changes


def digest_of(main, stock, rows, result):
    """Durable binding of one confirmed selection.

    Deliberately without the session epoch: the same saved state on the same main
    names the same branch after a restart, so a lost response resumes its own PR.
    """
    return model._hash(dict(format="picross-pe-language-pr-v1", main=main, locale=stock.locale,
                            rows=[rows[key] for key in sorted(rows)], german=io.checksum(stock.german),
                            public=io.checksum(stock.published) if stock.published is not None else None,
                            private=stock.private_digest, files=result["files"]))


def publish(repo, main, code, files, digest, known=()):
    branch = receipts.branch_name(code, digest)
    tree, changes = prepare_tree(repo, main, files, branch, code)
    title = "Sprachstand " + code + " integrieren"
    head = publication.ref_sha(branch)
    if head is None:
        require(publication.ref_sha("main") == main, CONFLICT)
        # An own PR whose proof was lost must be settled first, never doubled.
        listed = publication.api("pulls?state=open&base=main&per_page=100")
        require(len(listed) < 100, "Zu viele offene PRs. Sprach-PRs zuerst auf GitHub prüfen.")
        for row in listed:
            ref = row["head"]["ref"]
            require(row["state"] != "open" or not receipts.is_branch(code, ref) or ref in known,
                    f"Offener Sprach-PR #{row['number']} für {code} ohne lokalen Nachweis. Zuerst mergen oder schließen.")
        head = publication.verified_commit(repo, main, tree, changes, title, lambda _: None)
        require(publication.ref_sha("main") == main and publication.ref_sha(branch) is None, CONFLICT)
        publication.api("git/refs", "POST", dict(ref="refs/heads/" + branch, sha=head))
    # A retry after a lost response may only resume the identical commit.
    read = publication.api("git/commits/" + head)
    require(read["tree"]["sha"] == tree and [p["sha"] for p in read["parents"]] == [main]
            and read["message"] == title and publication.ref_sha(branch) == head
            and publication.ref_sha("main") == main, CONFLICT)
    op = dict(branch=branch)
    pr = publication.find_pr(op)
    if pr is None:
        publication.api("pulls", "POST", dict(title=title, head=branch, base="main", draft=True,
                        body="Geprüfte Texte aus dem PE (#1326). Fehlende Texte verwenden Deutsch. Basis " + main))
        pr = publication.find_pr(op)
    require(pr and pr["head"]["sha"] == head and pr["head"]["repo"]["full_name"] == "venomenon328/picross",
            "Offenen Sprach-PR prüfen.")
    require(pr["state"] == "open", f"PR #{pr['number']} mit genau diesem Stand ist geschlossen. "
                                   "Auf GitHub wieder öffnen und erneut prüfen.")
    return dict(pr=pr["number"], head=head, branch=branch, base=main)


def manage(service, directory, action, body):
    repo = service.stock
    if action == "overview":
        locales = service.dispatch(directory, "list", body)["locales"]
        german = model.encode(sources.extract(service.root, read=read_source), locale="de")
        installed = (*preview.INSTALLED, *preview.extra_languages(service.root))
        rows = []
        for code in locales:
            try:
                stock = service.with_target(directory, code, german)
                rows.append(summary(stock, code in installed and stock.published is not None))
            except (ValueError, OSError):
                rows.append(dict(locale=code, error="Bestand prüfen"))
        return dict(languages=rows, managed=repo is not None)
    write = action == "implement"
    exact_keys(body, {"locale", "revision", "keys"} | ({"preview", "auth"} if write else set()))
    require(repo is not None, "Für einen Sprach-PR den eigenen PE-Bestand öffnen.")
    code = body["locale"]
    stock = service.open(directory, code)
    require(service.revision(stock) == body["revision"], CONFLICT)
    rows = selection(stock, body["keys"])
    if not write:
        refuse_published(stock, rows)
    main = repo.remote_main()
    require(repo.check_own()["base"] == main, "Bestand aktualisieren und erneut prüfen.")
    resources = [preview.EXTRA, "content/i18n"]
    resources += [f"game/data/i18n-{scope}-{code}.json" for scope in preview.SCOPES
                  if repo.text("ls-tree", main, "--", f"game/data/i18n-{scope}-{code}.json")]
    with tempfile.TemporaryDirectory(dir=service.settings.directory) as tmp:
        root = Path(tmp)
        language_release.baseline(repo, main, root, resources=resources)
        result, files = candidate(root, stock, rows)
    digest = digest_of(main, stock, rows, result)
    branch = receipts.branch_name(code, digest)
    require(service.revision(service.open(directory, code)) == body["revision"] and repo.remote_main() == main, CONFLICT)
    if not write:
        return dict(main=main, preview=digest, **result)
    require(body["preview"] == digest, CONFLICT)
    refuse_published(stock, rows, branch)
    # The proof must fit before anything is uploaded.
    receipts.encode(receipts.add(stock.receipts, receipts.Receipt(2**53, branch, main, main, rows)), code)
    with publication.publisher_auth(body["auth"]):
        result = publish(repo, main, code, files, digest, {r.branch for r in stock.receipts})
    # Only the read-back PR is recorded. A failure above leaves the private state untouched;
    # a failure here is repaired by repeating the same confirmed selection.
    proof = receipts.Receipt(result["pr"], result["branch"], result["head"], result["base"], rows)
    service.write_receipts(directory, stock, receipts.add(stock.receipts, proof))
    return result
