---
name: harmonize
description: Use when the user says "harmonize DOCUMENT" or asks to make uncommitted edits fit a document's style and structure. Fix clarity, placement, and policy issues.
---

# Harmonize

Make uncommitted edits clear and consistent with the rest of the document.

## Identify the changes

Read the named document and the user's request, including clarifications.
Compare the working copy with `HEAD`, following renames. Review new and
untracked documents in full. If nothing changed, say so and stop.

Make a short internal list pairing each uncommitted edit with the user
prompt or clarification it addresses, if any.

## Review the uncommitted changes

Apply the checklist to each changed sentence or bullet separately.

1. **Clarity.** Find what makes the edits hard for the user to follow and fix it.
2. **Brevity.** Given the user's prompts, is this edit load bearing?
   If not, cut it. Keep the context readers need.
3. **Redundancy.** Remove ideas already covered elsewhere in the document
   unless repeating them adds clarity.
4. **Positive phrasing.** Replace negative instructions with the desired
   action. For example, change “Don’t use passive voice” to “Use active voice.”
5. **Placement.** Look for edits that interrupt the flow or feel tacked
   onto either end. Move them where readers need them.
6. **Style and structure.** Read other documents in the repository with a
   similar purpose and audience. If none exist, use comparable sections in
   the same document. Match their tone, length, grouping, and order.
7. **Product or process.** Focus the document on either the end product
   or the steps to create it. Use the user's request and similar documents
   to guide the choice.
8. **Policies.** Check the edits against applicable policies. Fix violations.
9. **Overengineering.** If an edit adds behavior or handles edge cases beyond what
   the user or project requires, explain the tradeoff and ask whether to
   keep or simplify it.

Apply fixes directly to the document and briefly summarize the changes.
