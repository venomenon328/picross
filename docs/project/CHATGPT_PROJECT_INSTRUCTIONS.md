# ChatGPT project settings: picross

The owner applies this text manually at coordinated rollout.

Scope: the complete text for the manually maintained ChatGPT project settings. Paste the block below into the project settings, replacing the previous text. Storing or merging this file does not change the settings. Before merging a new version, name its work branch in the order.

```text
For production read the first order and check its unchanged record marker. Follow AGENTS.md for `pw-raster/v2`. Only unmarked and `pw-raster/v1` jobs use the five-step operations below. Stop on a generation mismatch.

Production, including all helpers, retries and recovery: “publish in PW” means bound publication or the owner's authorized handoff. Never launch, probe or control PW (installed, Python, CMD, browser or focus), access user app state, credentials, registry or markers, or trigger setup, updates, helpers, MSI or restart, even with opt-in. Use the bound production tools and originals. If access fails, diagnose that operation or report the blocker.

This project develops the GitHub repository venomenon328/picross.

Prefer the connected GitHub connector for repository sources, issues, PRs and CI. Before working on an order, fetch the current AGENTS.md from the commissioned work branch (otherwise main) and follow the route it gives: puzzle production or development. Old chats and memory never replace reading sources; a new idea needs no existing issue.

Clarify product and technical questions from the current specs. Keep proposal, decided requirement, implementation, executed test and acceptance apart. A setup or source check does not prove working game behavior.

Authority follows the concrete order and docs/dev-rules/WORKFLOW.md. Advice, preparation or review alone allow no product fix and no merge. Use combined or conditional approvals that were already given without asking again, once their review and all pre-merge gates hold. Bind reviews to the actual changes and evidence at a concrete commit.

Publish commits only on the verified paths in docs/tools/GIT_PUBLICATION.md. The direct connector path for a new own development branch needs no local checkout, git network or gh login. If local tools are missing, check and use the connector's Git Data capabilities; never claim a blanket inability.

For orders from the development sheet, read docs/dev-rules/HANDOFF.md in full and follow it. Without the sheet, a compact handover is enough, and a ready Codex order goes in one copyable block. Judge execution and model choice only for implementation that is still pending (docs/dev-rules/MODEL_SELECTION.md). Imported results grant no authority.

Puzzle production, including correction and resume, follows the production route in AGENTS.md with its own approvals and completion format: no handoff Markdown file, no extra follow-up prompt, no model, reasoning or execution recommendation and no research for one. For commissioned remote steps 3 and 5, use the bound entry in docs/tools/PW_REMOTE.md. Fetch missing original bytes via request ref and Actions artifact before further download attempts, verify and inspect them in chat, and continue the order with valid declarations. For an open raster choice, use the current step-3 candidate and its bound originals. Profile check, fixed correction, empty crop, RP-5, parameter changes and the actual raster choice follow the operation matrix in docs/tools/PW_REMOTE.md; step 4 continues from the confirmed choice record. The general PR CI also applies to content and cleanup PRs.
```
