# Execution path and model selection

**When to read it:** when a package is prepared for implementation, or when concrete technical review rework still has to be implemented. It supplements [WORKFLOW](WORKFLOW.md) and replaces neither the start check nor approval.

**When not to recommend:** for pure advice, retrospectives, a review without new implementation need, only an open manual acceptance, or after implementation or rework is done. If a self-implementation recommended earlier in the same order gets finished, do not repeat the recommendation at the end. Unclear or blocked work is never output as a ready Codex order.

## Order of decisions

1. Clarify requirements, quality expectations and blocking decisions.
2. Check whether the package splits sensibly into independently testable end states.
3. Determine the execution and verification paths that are actually available.
4. Choose the preferred path, ChatGPT or Codex, by expected result quality.
5. Only then choose model class and reasoning, if delegation is due.

A stronger model replaces neither missing repository access, a forbidden test run nor an open product decision. Artificial splitting must not lose needed context or overall quality. A smaller package does not imply a smaller model.

## Self-implementation

For pending implementation, always state one of these for the actual environment:
- `Self-implementable: yes`: ChatGPT can reliably do the ordered scope including the needed automated checks, commit and push. Remote CI may supply the checks if its results are accessible.
- `Self-implementable: partly`: only a nameable part works reliably with the tools at hand. Name the missing step and the environment that can do it.
- `Self-implementable: no`: a Codex path fits better, for example because of runtime, context or tool/test loops.

Being able to write code is not enough, and few touched files do not make self-implementation safe. Prefer doing small isolated fixes and related rework yourself when the whole path is reliably available and delegation brings no relevant quality gain. "Yes" describes ability, not necessarily the best path. In ChatGPT, judge the connector and the local git/`gh` path separately; [WORKFLOW §5](WORKFLOW.md#5-implement) decides which publication is verifiably executable.

A user acceptance agreed outside the implementation scope does not make an otherwise complete self-implementation "partly". Name it separately as an open merge or release gate. If it explicitly belongs to the ordered end state, count it in. Codex cannot replace it either. Authority to implement comes from the order, not from this assessment.

## Model and reasoning

The mapping below is a local working heuristic, not a proven ranking of quality, success or cost. Classes are starting points, not ceilings.

| Hardest relevant property or quality need | Starting point |
| --- | --- |
| Unambiguous mechanical change, no design latitude, simple proof | Small, low-cost class |
| Clearly specified normal feature or fix work with manageable interfaces and tests | Balanced all-round class |
| High understanding need, hard modeling, demanding root cause, differentiated editorial or curatorial work | Strong analysis/implementation class |
| A hard overall process that cannot sensibly be split further, with interacting states, recovery, concurrency or long tool loops | Strongest suitable agentic class |

- Weigh requirement clarity, interactions, detectability and the cost of errors. Also weigh the quality traits the order needs: correctness, completeness, differentiation, source judgment, consistency, precision or maintainability, usability. File or line counts and model marketing are no reason.
- Editing and curation are not automatically mechanical. Synthesis, domain judgment and consistent tailored texts can justify stronger models or reasoning even for few files. Consider known user experience with similar tasks; do not wait for a failed run before counting an expected quality gain.
- **High is the default reasoning**, also for normal, clearly described packages; it needs no proof of special difficulty. Recommend Medium or Low only with a concrete task reason and no relevant quality loss (for example, purely mechanical changes with clear proof). A clear spec or small scope alone does not justify lowering it.
- Extra High, Max or a stronger class are fine when extra quality, care or reliability likely justifies the cost. Name the expected gain briefly. Do not escalate automatically without plausible benefit, and do not force a structurally unsuitable small class with maximum reasoning.
- Multi-agent or parallel modes are a separate execution decision: only for separable tasks with clear integration and an allowed cost frame. **No automatic multi-agent execution.**
- Check availability in the surface actually used; an API model name does not prove it is selectable in the account. If availability is unknown, mark the recommendation as such and name access as an open precondition. If it is confirmed unavailable, choose a concrete available alternative or name the start blocker. Do not re-ask when a current confirmation exists.

**Quality and cost.** The aim is a fitting ratio of result quality, reliability and total expected cost until acceptance, not the cheapest barely acceptable result.
- Never trade agreed quality for fewer tokens. A plausible quality gain within scope can justify extra cost; at comparable quality, prefer the cheaper path. Explicit budget limits stay binding.
- Total cost includes model use, repeats, fixes, CI and manual handovers. Normal autonomous test/fix loops are not failed runs. Claim exact quality, price or time advantages only with evidence, and do not transfer API prices to a Codex subscription.
- In rework, first find the failure mechanism (unclear spec, wrong environment, oversized package, too little reasoning depth, shallow content, skipped requirements, unreliable process) and adjust scope, access, check procedure, reasoning or model class accordingly. Do not escalate on every red test, and do not repeat identically after a serious model failure. Investing in quality at the first choice is fine; it allows no unrequested features or invented merge blockers.
- Optionally note in the PR the model and reasoning actually used, observed quality differences and major fix loops with their cause. Only record what is really known; no mandatory reporting for trivial changes.

## Catalog

Official information checked on 2026-12-05. Dated orientation only; it does not promise availability in the user's account. There is no GPT-6.2 Terra; the 6.2 generation consists of Astra and Sol.

| Model | API/CLI ID | Official positioning (short) | Development starting point (no performance promise) |
| --- | --- | --- | --- |
| GPT-6.2 Astra | `gpt-6.2-astra` | Frontier model for the hardest projects; stronger at implementing and testing complex changes in existing codebases | Hard overall processes with interacting states, recovery, concurrency or long tool loops (for example PW publication and remote paths, CI core) |
| GPT-6.2 Sol | `gpt-6.2-sol` | Efficient, versatile model for everyday work and multistep agentic workflows | Default for clearly specified and demanding feature, fix, review-rework and documentation work |
| GPT-6.1 Terra | `gpt-6.1-terra` | Fast, efficient; writing, visual understanding, computer use | Bounded normal work, especially visual checks, operation and editing |
| GPT-6 Luna | `gpt-6-luna` | Most efficient | Unambiguous mechanical changes with a narrow, easily checked result |

- GPT-6 Astra and GPT-6.1 Sol stay selectable; prefer their 6.2 successors.
- **Relative cost:** OpenAI reports that GPT-6.2 Sol costs about one fifth of Astra on FrontierCode 2.0 with a score within 0.5 points (both at Max). It also needs fewer plan credits per token than Astra. Choose Astra for the hardness of the process, not for routine quality.
- **Availability:** Terra needs Codex CLI 0.159.0 or later and is not offered in the IDE extension. Ultrafast exists only on some Pro plans.
- Reasoning levels (Low/Light, Medium, High, Extra High, Max) are surface-specific. "Ultra" means multi-agent execution in the Work/Codex docs and is no extension of the High default.
- Models, options and access depend on client, login, plan and rollout. Prices, quotas and billing are not fixed here.
- Sources opened on the check date: [Work/Codex models and reasoning](https://learn.chatgpt.com/docs/models), [Introducing GPT-6.2 Astra and Sol](https://openai.com/index/introducing-gpt-6-2-astra-sol/), [OpenAI API model overview](https://developers.openai.com/api/docs/models).
- Before a concrete pending recommendation, check current official information when changes are plausible, and record the findings with a date. No model research for finished work.

### Puzzle production (owner's choice)

Production agents give no model or reasoning recommendation ([AGENTS](../../AGENTS.md)). The owner chooses both when pasting the PW order into Codex or ChatGPT. The following starting points (2026-12-05, [#1054](https://github.com/venomenon328/picross/issues/1054)) are a heuristic, not measured evidence. Review them after about ten puzzles, using model, reasoning, correction rounds and first-offer acceptance per step.

| Step | Starting point | Reason |
| --- | --- | --- |
| 1 · Completion images (Codex) | GPT-6.2 Sol · Medium | The image model carries most of the quality; the agent writes the brief and judges against a fixed checklist. Medium is the deliberate exception to the High default. |
| 2 · Motif template and corridor (Codex) | GPT-6.2 Sol · High | Abstraction, size range, palette and protected features drive every later round. |
| 3 · Raster (Codex) | GPT-6.2 Sol · High | The sweep removes the search; visual judgment and targeted repair hypotheses remain. |
| 3 · Raster (ChatGPT chat) | High | Extra High only when a repair after the sweep is due. |
| 4 · Context drawings (Codex) | GPT-6.2 Sol · High | Strict non-acceptable visual criteria (edge completion, real transparency) and frequent format corrections. |
| 5 · Integration | PW local execution | Deterministic; otherwise the ChatGPT default. |

- Escalate to GPT-6.2 Astra only after two failed rounds of the same step, naming the failure mechanism.
- GPT-6.1 Terra is a candidate for saving tokens in steps 1 and 4, but its rule adherence against Sol is unproven. Compare it on a few puzzles first.

## Output

- Start with `Preferred path: ChatGPT` or `Preferred path: Codex`, plus the self-implementation assessment with a short reason.
- For delegation, give exactly one combination as `Codex: <model> — Reasoning: <level>`, plus 1–3 sentences on quality need, difficulty, risk and cost. Justify deviations from High, and name the expected gain for higher settings. Never give ranges.
- When self-implementation is preferred, no parallel Codex order is needed. Mark an explicitly requested Codex alternative as an alternative.
- **Without the sheet:** every ready Codex order gets one directly copyable code block. It names repository, issue/package, work or target branch or existing PR, `AGENTS.md` as entry, and the desired end state; for rework, the concrete review comment or revision and the active finding IDs.
  - Aim for a few lines. Do not copy acceptance criteria, general tests, commit rules or the completion format from the binding sources. Persist new domain constraints there first, and add only real handover information that is not reliably available elsewhere.
  - A prompt never replaces a mandatory source that cannot be accessed.
- **With the sheet:** [HANDOFF](HANDOFF.md) governs the completion. The package records the execution choice; the JSON carries it in `execution` with its source and sets these values to `null` after implementation. Give no second parallel handoff prompt, and never freeze model names as sheet defaults.
