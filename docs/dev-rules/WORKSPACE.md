# Local workspace and cleanup

Scope: where agents put local data, and what they may delete. It applies to development and production work alike.

**Work root and ownership.**
- If the order names a local work root, put own checkouts, worktrees, downloads and temp data in a clearly owned subfolder there, with a short owner/purpose note. Configure temp process environments accordingly. Respect an existing commissioned checkout.
- If that root is unavailable, report the conflict; never switch drives silently. Without a root, use the commissioned environment and a clearly own subfolder. A path set only for Codex applies to that execution only.
- A work root is no deletion order for its content. Tell own creations from pre-existing files. Never take in or delete foreign or unsaved data, and never let symlinks or junctions steer cleanup into foreign paths.

**During runs.**
- Tests manage their temp folders with context managers or `try/finally` and check the actual teardown.
- After a hard abort, remove only own, marked orphans after checking path, ownership, age and locks.
- No blanket TEMP or artifact deletion, no bypassing of refused actions and no changes to permission controls. Full access does not guarantee that every single deletion is allowed.

**Final cleanup.**
- An implementation order with cleanup enabled allows and requires removing own dispensable data at the end. Before that, push commits, hand over required current review evidence and exclude all unsaved or foreign changes. Remove own clean worktrees with git. This never implies deleting the user's checkout, the work root itself or remote branches.
- Without an explicit final cleanup order, no later teardown is ordered; keep own follow-up data together with its purpose. In-run cleanup of temp test data applies regardless. A sheet prompt orders no deletion, not even through old stored cleanup values.
- Expired local leftovers of other runs need traceable ownership and a fitting order; a historical file name alone is not enough.

**Result:** `cleaned`, `still needed for review <what>` or `blocked <path, reason>`. Never claim a complete deletion despite file locks or a policy block. Temporary studies end at their end point; a wanted permanent remainder is chosen and justified.
