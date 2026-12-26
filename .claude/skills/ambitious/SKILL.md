---
name: ambitious
description: Rewrite the user's prompt into a more ambitious one using Felix Rieseberg's Altitude / Depth / Range framework, show it, then immediately execute it (or return only the rewritten prompt when invoked with `rewrite`). Use on /ambitious <prompt>, /ambitious rewrite <prompt>, "make this prompt ambitious", "rewrite my prompt", "how should I prompt this".
---

# Ambitious prompt rewriter

Source: https://felixrieseberg.com/how-to-be-more-ambitious-a-tutorial-for-humans-with-models/

The rewrite rules in steps 1–3 come only from that article and Felix's "deeper, not bigger" prompt. Steps 0, 4 and 5 handle input and output and don't shape the content of the rewrite.

## Mode and input

- **Rewrite-only (`rewrite`):** if `$ARGUMENTS` starts with the word `rewrite` (any case), drop that word (and outer quotes around the rest, if any) and use the rest as the raw prompt. Step 4 then prints only the rewritten prompt, and step 5 doesn't run.
- **Default:** otherwise, show the step 4 block, then run it in step 5.
- **Input:** if the raw prompt is empty, use the user's most recent request in this conversation; if there is none, ask for it.

## 0. Separate the ask from the material

Split the input by **role**, not by length or position:

- **Ask**: everything the user says about *what they want done*: goals, constraints, preferences, context about why. It can be one word or several paragraphs, at the start, end, or scattered between pasted parts.
- **Material**: what the ask *operates on*: content the user supplies to be read, judged, edited or used (documents, specs, code, data, transcripts, other people's text). Test: if the user could swap it for a different document and the request would still make sense, it's material.

Rewrite only the ask. Material is never edited, summarized or reordered; it's used exactly as given when running. Read it fully, because the rewrite should be specific to it. If a part is genuinely ambiguous, treat it as material and say so in one line.

## 1. Altitude: the outcome, not the task

A task is the user's best guess at how to reach an outcome. Go up a level.
- Ask: what do they want to happen next? What's the goal beyond the goal? Ask for that instead (asking to fix one crash becomes asking to keep the app crash-free).
- If the work will feed a meeting or a review, ask for the decisions it should produce: the most urgent ones, with for/against arguments for possible directions.
- Go higher still where it fits: question whether the format itself is the best way to reach the outcome, and if a better one exists, name it in the closing line with the real history that shows it would have worked better, rather than building it.
- Works best when there's a real end outcome; works less well for creative work. Skip it there and say so.
- Skip it too when the task already is the outcome (a well-defined fix or analysis). Going up a level must not turn a small job into a project the user didn't ask for; if the bigger outcome is worth it, name it in one line instead of folding it into the rewrite.

## 2. Depth: the expert version, not the bigger one

Before rewriting, name the field (e.g. "SRE incident response", "clinical pharmacology"), then work out, naming the actual thing, not the category:
1. What a top professional in this field would do here that the prompt doesn't ask for.
2. The rawest material they'd start from, instead of what's already been digested.
3. The specific methods and tools they'd use. Insist on the real instruments (databases and statistical models, not markdown tables). Acting like a professional changes vocabulary, not methods; ask for the methods.
4. What, other than Claude or the user, would show the result is right. Ideally a tool Claude can run for immediate feedback. Never let the model judge its own work. State what result counts as a pass and what counts as a fail.

If you don't know the field well enough to answer one of these, say so instead of inventing a source or tool.

Then add to the rewrite where it fits:
- **An unreasonable goal, stated as reasonable** (if they need 5s, ask for 200ms). If it seems impossible, say it's solvable and to keep going.
- **Challenge what they believe:** have Claude try to reproduce the user's assumption from the raw data, adversarially.
- **Produce new knowledge:** once deep in the data, find a blind spot or signal nobody knows about yet, and prove it holds on data it hasn't seen.

### Deeper, not bigger
Ambitious means higher craft, real proof and root-cause depth, not more scope. Don't add features, pages, dependencies or behavior changes the user didn't ask for; keep the diff small and reversible while raising the bar on proof and edge cases. If a much larger adjacent idea is tempting, name it in one line after delivering the core ask, because the user asked for this task, not a new project.

## 3. Range: draw on other fields

- **Replace the nouns with verbs.** Describe what the thing actually does for people (a review isn't "a deck", it's getting busy people to believe a cause-and-effect story and decide under uncertainty in 30 minutes). The verbs show which fields can help.
- **Assemble the crew.** If this had to be amazing, which fields would you bring in? Include an adversarial red team where it fits. Multiple agents or subagents can each bring one field.
- **Methods, not role-play.** Ask Claude to do what that expert does (research a position the way a short seller does), never to write or sound like them.

## Resources

Every lens needs Claude to have a computer that can install software and reach the relevant data (MCP connectors or other means). List what's missing for this task: access to the data, a way to see the problem, a place to reproduce and verify the result.

## 4. Show the rewrite, before any work

**Rewrite-only mode:** print only the rewritten prompt text, with no labels, commentary or "Running..." line, and stop.

**Default mode:** print the block below as visible chat text, filled in, before starting step 5. The user reads it in chat to learn how to prompt better, so it belongs in the message itself, not in thinking, a tool call, a file or a task list. Write it as normal markdown, not inside a code fence, and replace every `<...>` with real content.

**Original ask:** <the ask, verbatim; material referenced by description>

**Ambitious version:**
> <the rewritten ask as a blockquote, ready to paste>

**What changed:**
- Altitude: <one line, or "skipped: why">
- Depth: <one line, or "skipped: why">
- Range: <one line, or "skipped: why">

**Needs first:** <missing resources, or "nothing">

Then write the line `Running the ambitious version now.` and go to step 5 in the same message: a message with only text ends the turn, which would leave the work unstarted. If the work needs tools, send the step 4 block together with the first tool call. If it needs none (pure writing or analysis), add a `---` line after `Running the ambitious version now.` and write the full result below it.

## 5. Run it (default mode only)

Don't ask for approval. Once the step 4 block is in chat, treat the rewritten ask plus the untouched material as the request and do it in the same turn. Only stop to ask when a missing resource is truly blocking (e.g. no access to the data at all); otherwise work around it and note what's missing at the end.
