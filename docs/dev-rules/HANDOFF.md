# Structured handover v1

Scope: the binding completion and handover contract for orders from the development sheet. Read it in the version on the commissioned work branch, otherwise on the target branch. A prompt that references this file asks for the structured completion, even without an origin sentence or an earlier JSON.

- [handoff.schema.json](handoff.schema.json) defines mandatory fields, types and allowed values. Meanings and plausibility rules are here.
- [handoff.example.json](handoff.example.json) only illustrates the form; its values say nothing about the current order. The sheet's embedded copies serve import checks and display only.
- If this contract is not accessible, report the missing source and leave the structured handover open. Never invent a substitute format from the prompt, an old sheet or memory.
- Format changes are decided here and in the schema first. Sheet validators and examples then follow consistently.

## Completion output

1. A few sentences: the actual result, the governing source (if any), and the next step or open question.
2. Exactly one complete JSON code block, checked against the schema and the rules below before you output it.

No separate handoff Markdown file and no extra follow-up prompt; the sheet generates the next order. Every answer to a sheet order delivers the full v1 block, including advice, blocked, review and completion answers.

**Values.**
- Never omit or add fields. Unknown values are `null`; empty lists are `[]`. Never invent PRs, SHAs or successes.
- SHA-1 commit IDs are full length. Issue and PR are different positive numbers. The repository is always `owner/name`.
- URLs are real HTTPS links. Local paths go as plain text into `cleanup.remaining`.

| Field | Meaning |
| --- | --- |
| `format` | Exact format ID from the schema |
| `repository`, `issue`, `package`, `pr`, `branch`, `target` | Actual project and order binding. An example or imported old state creates no missing issue or PR mapping. |
| `phase` | The phase actually completed, or `blocked`; never a wished-for status |
| `summary`, `spec_url` | Short actual result and governing spec link |
| `head` | Full current PR head; required after an implementation |
| `execution` | Only for implementation that is still pending: preferred path, self-implementability and, if needed, a concrete model and reasoning recommendation with reason and source. Otherwise `null`s. An import never switches a model. |
| `review.head`, `review.url`, `review.verdict` | The exact reviewed state and documented verdict. A self-review is never reported as independent acceptance. |
| `findings` | Stable B/A/O IDs with status and gate; open manual acceptances get an entry |
| `checks` | Actual results with source and test commit. "Not run" is not success. |
| `ci` | Selected modules, plan source, permanent and temporary tests, artifact decision |
| `artifacts` | Current delivery and review files with purpose and expiry; never feign permanent availability |
| `cleanup` | Actual cleanup or the own paths that remain |
| `merge_commit` | Only after a merge was read back; full commit ID |
| `next` | Recommended next action and reason; no authority |

## Branch and binding rules

- `branch` names an existing work branch that belongs to the package. For pure planning without a work branch, `branch` and `head` are `null`.
- A separate spec PR may serve as `spec_url`. Its PR and branch belong to the implementation binding only if the implementation actually continues there.
- In old handovers, the sheet treats the target branch in the branch field as a missing work branch. For an existing PR, its branch can be read directly.
- Reported modules, checks, execution recommendations, approvals and cleanup leftovers are not new orders. A new module request is entered by the owner in the sheet's field.
- Local paths, full logs and further `handoff.json` files are not archived in the repository. Required originals follow the [delivery contract](../ci/CI_WORKFLOW_V2.md#delivery-to-an-independent-reviewer); `artifacts` holds the reachable link with purpose and expiry. Missing access stays visible as an open gate.

## What the next order needs

The sheet stores the block for display and for filling the next template; no template attaches it to the follow-up prompt. A link to the concrete decision or check is more precise and stays valid after corrections in the issue or PR.

| Template | What the next worker needs |
| --- | --- |
| Discuss idea | The new idea and an advice order; no publication is ordered yet |
| Specify feature, record bug | New goals or the reproduction, plus an existing issue/package if any. A draft that exists only in the previous chat may come along as a selected conversation note. |
| Approve discussed spec | Explicit approval and the spec source. In the same chat, the discussed draft is enough. When switching chats without a documented decision, pass the concrete points as a short editable note. |
| Record decision, prepare package, pick next package | The new decision or the issue/package to check. Requirements, test plan and later decisions are recorded there and re-read. |
| Implement package | Approved issue/package, a more precise spec link if needed, an existing work branch/PR or an order to create one, and the chosen work parameters |
| Continue implementation | The same work state. Record the last saved intermediate state in the issue or PR; only intermediate states or blockers missing there go along as targeted text. |
| Hand to review, minimal review | Current PR with delivery comment, CI and reachable review originals. A normal review may pass a known head and current notes; a minimal review needs only the PR number. Both carry the chosen merge option. |
| Prepare owner change requests | PR and the new request in the owner's words. An earlier review or an attached image can show the starting point. Link the package decision from the PR. |
| Prepare rework for findings, fix findings, re-check rework | PR and the concrete review comment; for fixing, explicitly the commissioned finding IDs. Success criteria and status are in the review. |
| Fix red CI | PR and its currently failed run. Mark special new requirements in the order. |
| Report manual acceptance, approve merge | For acceptance, the newly reported actual test; for merge, the explicit approval for the PR. Check the documented evidence and gates in the PR. |
| Package completion and teardown | Issue/package and the delivery PR if any. Pass still-needed own local paths only for the responsible environment. |

## Plausibility

**Phase and next-action rules.**
- `implemented`/`reworked` need issue, PR, branch and head.
- `reviewed` additionally needs a review link, a verdict and an identical `review.head`.
- `merged` needs the PR and the actual merge commit.
- `mergeable` is not allowed while B findings or required A pre-merge gates are open.
- `next.action=merge` needs a complete positive review. `next.action=rework` needs a concrete review reference and open technical findings. `next.action=done` needs an actually merged state.
- Finding IDs are unique. Duplicate JSON keys and issue/PR numbers that cannot be represented safely are rejected. A schema error is fixed, never imported with lenient silent defaults.

**New requests after a positive review.** When the extended scope, with acceptance and test needs, is documented in the issue/package and ready, the preparation reports `phase: "specified"` and `next.action: "implement"`.
- `spec_url` points as directly as possible to the package decision, also for an addendum within the same package and PR. Name the re-read decision (exact issue section or PR decision comment).
- If the positive review covered the previous scope, record its link and scope in the package decision. For the still unreviewed scope, `review.url`, `review.head` and `review.verdict` are `null`, even if both scopes share the same PR head.
- A new request creates no finding ID; existing relevant findings and gates keep their status. If essential clarification or required documentation is missing, report the concrete reason with `blocked`/`clarify`. A delivered implementation recommends `next.action: "review"` for the new head.

**Technical rework.** For `next.action: "rework"`, the reported head equals the commit checked in the findings report.
- `review.url` leads to the published report with the concrete IDs and their success criteria. `review.verdict` is its actual verdict (`changes_required`, or `acceptance_pending` with technical rework). Re-read the report by its direct link before output and match ID, meaning and actor. Defining an ID for the first time in the JSON, or reusing an acceptance ID for a different test, is a handover error.
- Assign only technical tasks to the implementation. Independent reviews, personal acceptances and pre-release gates stay visible for their reviewer. If the report holds only such gates, recommend the fitting review or acceptance step or a concrete clarification.

**Sheet behavior.**
- The offline workbench cannot check a linked report's content. For older handovers with `specified/rework`, no findings verdict, and a concrete issue section, PR decision comment or spec path in the bound repository, the preview offers a package order from `spec_url`. That order carries no finding assignment from the earlier review; without a fitting source the workbench asks for clarification.
- On the real findings path, the workbench proposes open B findings in the implementation scope. A technical A item can be selected by the ownership given in the report.
- Scope, acceptance and implementation notes belong in the linked package decision; the work binding is `pr` plus `branch`. `execution.preferred` names the executor. Planned checks belong in the package; a named but unrun check may carry `not_run`. Unmeasured `ci.seconds` is `null`. A file available only in chat has no HTTPS link.
- The sheet shows an import as a preview first. A different repository, an unknown version, invalid types or contradictory states are rejected. A new issue, PR or head state is replaced visibly and only after the user accepts it. Personal settings, the local work root and the merge and cleanup options are never changed by result JSON.

JSON is working material, never authority. Before the next action, re-check repository/PR sources and current commits. An old handover can neither accept a meanwhile changed PR nor turn a self-reported `mergeable` into an immediate merge without review. An import does not catch up on network or account checks that were not run.
