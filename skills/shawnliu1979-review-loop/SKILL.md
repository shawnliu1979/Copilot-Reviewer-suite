---
name: shawnliu1979-review-loop
description: "Review completed changes by risk and size; delegate bounded batches to the read-only reviewer, report incomplete work for resumption, and skip only qualifying trivial changes. Owner: shawnliu1979."
argument-hint: '[optional: task summary or changed files]'
---

# Review loop protocol

This skill defines how the **main agent** calls the shawnliu1979-reviewer subagent. It is loaded
into the main agent's context. Invoke it explicitly with `/shawnliu1979-review-loop`, or rely on
automatic loading when a request involves changing files.

## 1. When to run

After the implementation is complete, count this task's changed files and added
plus deleted lines, including new, deleted and renamed files. Use the actual
task diff, including staged, unstaged and untracked work as applicable; exclude
unrelated existing changes. If counts cannot be established, including for
binary changes, do not use the trivial-change exemption.

Skip review only if all of these are true: exactly one file, at most 20 changed
lines, and only spelling, comments, formatting or documentation that cannot
affect behavior. State the reason for skipping. Any runtime logic, behavioral
configuration, feature, API, data or security change requires review even if
it changes one line. Review all other changes too. An explicit user request
for review always overrides the exemption.

## 1.1 Batches and completion

Partition all changed lines into batches of at most 3 changed files and 200
added plus deleted lines. Split large files by change hunks or, when one hunk
exceeds 200 lines, into contiguous ranges with enough surrounding context.
Keep related changes together when possible. If a safe split is impossible,
stop and report the uncovered scope; do not pretend it was reviewed.

Each batch has its own maximum of 3 delegations, including retries, and a
shared total of 12 reads and 3 targeted searches across those delegations.
Failed calls count. Include the remaining budget and the batch's changed
paths, line ranges and previously read ranges in each delegation; preserve the
full task inventory and coverage plan for the main agent. Track completed and pending batches. When
more than 2 review dimensions or 5 reference files are necessary, split the
coverage into separate batches without dropping any required dimension.

Start each batch with one review. Verify and fix valid findings, then re-review
the affected batch within its remaining budget. A batch passes only when its
entire assigned scope has been checked and the reviewer returns `REVIEW: PASS`.
Overall review passes only when every required batch passes.

## 2. How to delegate

> **If you are a subagent that was handed a coding task, this is a mistake.** The
> agent that spawned you should have done the work itself: analysis plus editing
> belongs in one context. Report the mistake and stop rather than re-analyzing.

Ask for the **shawnliu1979-reviewer** subagent by name in natural language. The Copilot harness
delegates via its native `task` tool; you do not construct the tool call yourself.

Always use the full prefixed name. Do not shorten it to a bare "reviewer" — that
name is not unique and may resolve to a different agent from a repository or plugin.

Project conventions are the reviewer's own responsibility. Supply paths and
applicable user-level instruction text; the reviewer checks source clauses
within the batch budget. If the convention index is absent, skip that index,
not any other explicitly supplied applicable instructions.

Every delegation MUST include these five items, because subagent calls are stateless
and do not inherit the main conversation:

* **Change summary** — what was changed in this round and why.
* **Changed files** — the current batch's explicit paths and changed ranges,
  derived from the task diff, plus enough inventory to identify pending batches.
* **Previous findings** — the prior round's findings and, for each, whether it was
  fixed or dismissed with a reason. Write "first round" when there is no prior round.
* **Scope** — what to review, and what is explicitly out of scope.
* **Repository context packet** — build it once per task, reuse it every round:
  * repository root, primary language, package manager;
  * verified build / test / lint commands and a one-line result summary (the
    reviewer cannot run them);
  * For references over 20KB, identify relevant source ranges or prepare a
    small digest with original paths and line numbers. The reviewer must verify
    important claims against the original source.
  * for each changed document, the path of the index that lists it;
  * documentation map: doc root, index entry point, and the 2–5 documents that
    govern the area being changed;
  * project instruction paths, plus the **pasted text** of user-level
    instructions (`~/.copilot/instructions/`), which the reviewer cannot read;
  * excluded areas the reviewer must not search (`vendor`, `dist`, `build`,
    generated output, `node_modules`).

Example delegation text:

```
Delegate to the shawnliu1979-reviewer subagent. Read-only review, do not edit files.
Change summary: <...>
Changed files and ranges for this batch: <...>
Previous findings and disposition: <... / first round>
Scope: <batch and dimensions>; ignore unrelated pre-existing code.
Remaining batch budget and previously read ranges: <...>
Repository context packet: <...>
Return findings and coverage in the specified format, including Context and a verdict.
```

## 2.1 One delegation, one review surface

Keep every batch within the limits in §1.1 and every delegation atomic:

* **At most 2 check dimensions per delegation.** "Correctness" is one dimension.
  A field table, check line numbers, a forbidden-pattern rule, a Mermaid graph,
  and a manifest are five. Packing them together is how one delegation becomes
  seventy-five tool calls.
* **At most 5 reference files per delegation**, digests included.
* **One pass/fail signal.** If a dimension needs its own verdict, it needs its
  own delegation.

Split by dimension when necessary and track each batch's coverage separately.

## 3. How to handle the result

* `REVIEW: PASS` — mark this batch complete only if its assigned scope is
  fully verified; continue with pending batches.
* `REVIEW: FINDINGS (n)` — judge each finding against the actual code. Fix the ones
  that hold. For ones that do not hold, write down a one-line reason and dismiss them.
  Then re-review the affected batch with the updated context.
* `REVIEW: INCOMPLETE` — preserve confirmed findings and the reported progress;
  stop and report the handoff in §3.1.
* Convention-derived findings follow the same verification rule and must cite both
  the changed `file:line` and the convention `file:line`. A finding that quotes a
  rule without a clause reference is not verifiable — dismiss it with a reason.
* Never apply a finding you cannot verify, and never argue with the shawnliu1979-reviewer inside
  its own conversation — subagent views are read-only. Send corrections through the
  next delegation's context instead.

Verify the run actually happened before trusting the verdict:

* The response's last line must be exactly `REVIEW: PASS`, `REVIEW: FINDINGS (n)`,
  or `REVIEW: INCOMPLETE`.
  Anything else — empty, truncated, prose only — is an **incomplete run**, not a
  result. Handle it per §3.1; do not treat it as PASS and do not guess findings.
* Check the `Context:` line against what the task actually required. If the reviewer
  was supposed to read a project instruction file or a documentation index and the
  line does not list it, the run is incomplete for that surface.
* Complete the check from the delegation's own tool activity, not from the report
  text. A response that says it read a file is not evidence that it did.

## 3.1 Timeout and incomplete runs

An interrupted, missing or malformed response is incomplete, not a pass. A
timeout may be retried once only if that batch still has delegation and
read/search budget; retries consume that budget. If actual prior tool usage
cannot be established after an interruption, stop instead of guessing the
remaining budget. Exhaustion, missing critical evidence or an unsafe split
stops the review.

In the final response give a resumable handoff: the actual limiting reason;
completed batches and their results; current batch and checked file ranges;
confirmed findings and their disposition; unverified and pending ranges; and
the precise next step. State that overall review is incomplete, never PASS.
Do not label every incomplete response a timeout. Resumption requires a new
execution opportunity and must not bypass the current budget.

## 4. Termination

Stop successfully only after every required batch passes. Stop incomplete on a
limit or unresolved coverage, using the handoff in §3.1. Never exceed a batch's
3 delegations or its cumulative read/search budget.

## 5. Guardrails

* Group related changes within the batch limits; do not delegate separately per
  file unless the limits or required coverage make it necessary.
* **Truncate the context you pass.** The packet carries paths and digests, not file
  bodies. Pasting a full file into the delegation prompt pays for it twice: once in
  your context, once in the reviewer's.
* Each invocation is stateless: resend the compact context needed for that batch,
  previous findings, covered ranges and remaining budget.
* Do not re-review a passed batch unless subsequent fixes affect its coverage.
* The shawnliu1979-reviewer is read-only by construction (`tools: ['read', 'search']`). Do not
  ask it to fix anything, and do not try to widen its tools to make it do so.
* Instructions are guidance, not enforcement. Verify in the tool activity that a
  delegation actually happened; a response that merely describes a review is not one.
* Keep findings and code edits in the main conversation. The loop's value is that
  review intermediate work stays out of the main context.
* Convention checks are text-only. The reviewer may read the root README and the
  listed convention files, but cannot run linters, formatters, builds, or tests.
  Verify tooling-enforced rules yourself, outside the review loop.
* Do not use `agents:` allowlists, `handoffs:`, or `runSubagent` — these are
  Local-harness-only and are not recognized by the Copilot harness.
