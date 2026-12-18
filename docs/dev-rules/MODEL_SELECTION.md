# Execution path and model selection

**When to read it:** at every development package preparation for pending implementation, including concrete technical review rework. It supplements [WORKFLOW](WORKFLOW.md) and replaces neither the start check nor approval.

**When not to recommend:** for pure advice, retrospectives, a review without new implementation need, only an open manual acceptance, or after implementation or rework is done. If a self-implementation recommended earlier in the same order gets finished, do not repeat the recommendation at the end. Unclear or blocked work is never output as a ready Codex order.

## Order of decisions

1. Clarify requirements, quality expectations and blocking decisions.
2. Cut the package as large as one coherent, reviewable end state allows (owner decision 2026-12-18, [#1178](https://github.com/venomenon328/picross/issues/1178)). Bundle steps of one feature that would be merged in sequence anyway, including its model, storage and wiring layers. Split only for a concrete reason: an open or independent product decision, a different acceptance actor or release gate, separable parallel work, or a diff one review can no longer judge as a whole. An intermediate state without its own use is no such reason; inside a large package, an ordered commit series and a staged test plan keep the review traceable.
3. Determine the execution and verification paths that are actually available.
4. Choose the preferred path, ChatGPT or Codex, by expected result quality.
5. Reassess the model and reasoning combination for this package, if delegation is due; do not copy the last recommendation.

A stronger model replaces neither missing repository access, a forbidden test run nor an open product decision. Artificial splitting must not lose needed context or overall quality. A smaller package does not imply a smaller model.

## Self-implementation

For pending implementation, always state one of these for the actual environment:
- `Self-implementable: yes`: ChatGPT can reliably do the ordered scope including the needed automated checks, commit and push. Remote CI may supply the checks if its results are accessible.
- `Self-implementable: partly`: only a nameable part works reliably with the tools at hand. Name the missing step and the environment that can do it.
- `Self-implementable: no`: a Codex path fits better, for example because of runtime, context or tool/test loops.

Being able to write code is not enough, and few touched files do not make self-implementation safe. Prefer doing small isolated fixes and related rework yourself when the whole path is reliably available and delegation brings no relevant quality gain. "Yes" describes ability, not necessarily the best path. In ChatGPT, judge the connector and the local git/`gh` path separately; [WORKFLOW §5](WORKFLOW.md#5-implement) decides which publication is verifiably executable.

A user acceptance agreed outside the implementation scope does not make an otherwise complete self-implementation "partly". Name it separately as an open merge or release gate. If it explicitly belongs to the ordered end state, count it in. Codex cannot replace it either. Authority to implement comes from the order, not from this assessment.

## Model and reasoning

The mapping below and the dated catalog are local working heuristics, not fixed defaults, minimum efforts, or proven rankings. Reassess the concrete combination at every development package preparation, including rework. Consider the current scope, quality need, testability, available models and effort settings, prior results on comparable tasks, and expected total cost. Use the catalog as orientation, not as an automatic selection. When newer models, changed availability or pricing, relevant capabilities, or material uncertainty could change the choice, consult current official sources and record the date, links and relevant findings with the package decision. A newer verified model or a different effort may be recommended without waiting for a catalog revision.

| Hardest relevant property or quality need | Starting point |
| --- | --- |
| Unambiguous mechanical change, no design latitude, simple proof | Small, low-cost class |
| Clearly specified normal feature or fix work with manageable interfaces and tests | The [catalog](#catalog) provisionally favors a stronger model at Medium and lists a balanced all-round model at High as the established alternative. |
| High understanding need, hard modeling, demanding root cause, differentiated editorial or curatorial work | Strong analysis/implementation class |
| A hard overall process that cannot sensibly be split further, with interacting states, recovery, concurrency or long tool loops | Strongest suitable agentic class |

- Weigh requirement clarity, interactions, detectability and the cost of errors. Also weigh the quality traits the order needs: correctness, completeness, differentiation, source judgment, consistency, precision or maintainability, usability. File or line counts and model marketing are no reason.
- Editing and curation are not automatically mechanical. Synthesis, domain judgment and consistent tailored texts can justify stronger models or reasoning even for few files. Consider known user experience with similar tasks; do not wait for a failed run before counting an expected quality gain.
- **Choose model and reasoning together.** Reasoning labels are not equivalent quality levels across models. A stronger model at Medium can be a better fit than another at High. Use lower effort when it is expected to meet the quality bar; small scope or a clear spec alone does not establish that. Use higher effort or a stronger model when the expected quality or reliability gain justifies the cost. Explain the chosen combination briefly; do not escalate mechanically or force a structurally unsuitable small model with maximum reasoning.
- Multi-agent or parallel modes are a separate execution decision: only for separable tasks with clear integration and an allowed cost frame. **No automatic multi-agent execution.** Persistent mode is an optional execution choice for long, bounded, multi-stage work with explicit completion criteria, permitted tools and a suitable cost frame; not a routine default or a higher fixed reasoning level. Permissions and review gates remain unchanged.
- Check availability in the surface actually used; an API model name does not prove it is selectable in the account. If availability is unknown, mark the recommendation as such and name access as an open precondition. If it is confirmed unavailable, choose a concrete available alternative or name the start blocker. Do not re-ask when a current confirmation exists.

**Quality and cost.** The aim is a fitting ratio of result quality, reliability and total expected cost until acceptance, not the cheapest barely acceptable result.
- Never trade agreed quality for fewer tokens. A plausible quality gain within scope can justify extra cost; at comparable quality, prefer the cheaper path. Explicit budget limits stay binding.
- Total cost includes model use, repeats, fixes, CI and manual handovers. Normal autonomous test/fix loops are not failed runs. Claim exact quality, price or time advantages only with evidence, and do not transfer API prices to a Codex subscription.
- In rework, first find the failure mechanism (unclear spec, wrong environment, oversized package, too little reasoning depth, shallow content, skipped requirements, unreliable process) and adjust scope, access, check procedure, reasoning or model class accordingly. Do not escalate on every red test, and do not repeat identically after a serious model failure. Investing in quality at the first choice is fine; it allows no unrequested features or invented merge blockers.
- Optionally note in the PR the model and reasoning actually used, observed quality differences and major fix loops with their cause. Only record what is really known; no mandatory reporting for trivial changes.

## Catalog

Official information checked on 2026-12-13. Dated orientation only; verify access in the actual client/account. The preferred normal-development combination below is a quality-oriented trial, not a demonstrated advantage of Astra Medium over Sol High on Picross.

| Model | API/CLI ID | Official positioning (short) | Development starting point (no performance promise) |
| --- | --- | --- | --- |
| GPT-6.3 Astra | `gpt-6.3-astra` | Flagship for demanding code, design and research | **Medium**: preferred provisional starting point for normal feature, fix, refactoring, UI and documentation work; **High** for demanding diagnosis, modeling, interacting states, recovery, concurrency or complex publication/CI; **Extra High** for particularly difficult, indivisible problems where deeper analysis is likely to pay off |
| GPT-6.2 Sol | `gpt-6.2-sol` | Efficient everyday work and multistep agentic workflows | **High**: established alternative for normal development, especially repeatable tasks with good past results or a tighter usage budget; adjust effort for the actual task |
| GPT-6.1 Terra | `gpt-6.1-terra` | Efficient visual understanding, writing and computer use | Bounded visual checks, operation, editing and focused fixes; choose effort by quality need |
| GPT-6 Luna | `gpt-6-luna` | Efficient focused, repeatable tasks | Unambiguous mechanical changes with a narrow, easily checked result; choose effort by quality need |

- GPT-6.3 Astra supersedes the earlier Astra as a starting point where available. OpenAI still recommends Sol for everyday work in general and gives Astra Medium as an example for revising an existing app while preserving behavior. The Picross preference for Astra Medium is our hypothesis; compare first-pass acceptance, review findings, manual interventions and usage on comparable packages before claiming superiority.
- **Relative cost (dated):** at Standard speed, paid Work/Codex credit rates per input, cached input and output token are four times as high for GPT-6.3 Astra as for GPT-6.2 Sol, and equal to GPT-6.2 Astra. Included subscription usage is separate: the published estimates for Astra 6.3 and Sol 6.2 are much closer than those for Astra 6.2 and Sol. Neither rate nor estimate establishes total cost or duration per accepted package. Check current plan and pricing where relevant.
- **Availability:** Astra 6.3 is offered in Work and Codex on eligible accounts during rollout; ordinary Chat's 6 Pro is not Astra 6.3. Terra and speed options also depend on client and plan. Reasoning levels (Low/Light, Medium, High, Extra High, Max) are surface-specific. Ultra uses subagents; Persistent is distinct from fixed reasoning effort.
- Official sources checked on the date above: [model selection](https://learn.chatgpt.com/docs/model-selection), [Work/Codex models and reasoning](https://learn.chatgpt.com/docs/models), [GPT-6.3 Astra announcement](https://openai.com/index/introducing-gpt-6-3-astra/), [usage and credit rates](https://learn.chatgpt.com/docs/pricing), [Chat versus Work/Codex picker](https://help.openai.com/en/articles/20001354-choosing-a-model-in-chatgpt), [Persistent mode](https://learn.chatgpt.com/docs/long-running-work). The catalog is not a limit on the models that a fresh package assessment may consider. No model research for finished work.

### Puzzle production (owner's choice)

Production agents give no model or reasoning recommendation ([AGENTS](../../AGENTS.md)). The owner chooses both when pasting the PW order into Codex or ChatGPT. The following starting points (2026-12-13, [#1155](https://github.com/venomenon328/picross/issues/1155), following [#1054](https://github.com/venomenon328/picross/issues/1054)) are flexible owner guidance, not measured evidence. Review them after about ten puzzles, using model, reasoning, correction rounds and first-offer acceptance per step.

| Step | Starting point | Reason |
| --- | --- | --- |
| 1 · Completion images (Codex) | GPT-6.2 Sol · Medium | The image model carries most of the quality; the agent writes the brief and judges against a fixed checklist. |
| 2 · Motif template and corridor (Codex) | GPT-6.2 Sol · High | Abstraction, size range, palette and protected features drive every later round. Consider Astra 6.3 High from the start for difficult abstractions or conflicting motif constraints. |
| 3 · Raster (Codex) | GPT-6.2 Sol · High | The sweep removes the search; visual judgment and targeted repair hypotheses remain. Consider Astra 6.3 Extra High for demanding visual diagnosis or targeted repair. |
| 3 · Raster (ordinary ChatGPT chat) | High on an available Chat model | Extra High for repair after the sweep; Astra 6.3 requires an available Work/Codex path, not merely the Chat picker. |
| 4 · Context drawings (Codex) | GPT-6.2 Sol · High | Strict non-acceptable visual criteria (edge completion, real transparency) and frequent format corrections. Consider Astra 6.3 if difficult visual judgment or repair planning is the bottleneck. |
| 5 · Integration | PW local execution | Deterministic; otherwise the ChatGPT default. |

- Astra 6.3 may be chosen at the outset of a demanding step when the expected gain warrants it; no required number of failed rounds. After failures, identify the mechanism before changing models or effort. Missing originals, tool failures and unclear requirements are not solved merely by a stronger model. Use Astra only on an available, suitable execution path; do not substitute a different path for the commissioned one without authority.
- GPT-6.1 Terra is a candidate for saving tokens in steps 1 and 4, but its rule adherence against Sol is unproven. Compare it on a few puzzles first.

## Output

- Start with `Preferred path: ChatGPT` or `Preferred path: Codex`, plus the self-implementation assessment with a short reason.
- For delegation, give exactly one combination as `Codex: <model> — Reasoning: <level>`, plus 1–3 sentences on quality need, difficulty, risk and cost. Justify the model and effort together against the current package; name the expected gain if a more costly combination is chosen. Never give ranges.
- When self-implementation is preferred, no parallel Codex order is needed. Mark an explicitly requested Codex alternative as an alternative.
- **Without the sheet:** every ready Codex order gets one directly copyable code block. It names repository, issue/package, work or target branch or existing PR, `AGENTS.md` as entry, and the desired end state; for rework, the concrete review comment or revision and the active finding IDs.
  - Aim for a few lines. Do not copy acceptance criteria, general tests, commit rules or the completion format from the binding sources. Persist new domain constraints there first, and add only real handover information that is not reliably available elsewhere.
  - A prompt never replaces a mandatory source that cannot be accessed.
- **With the sheet:** [HANDOFF](HANDOFF.md) governs the completion. The package records the execution choice; the JSON carries it in `execution` with its source and sets these values to `null` after implementation. Give no second parallel handoff prompt, and never freeze model names as sheet defaults.
