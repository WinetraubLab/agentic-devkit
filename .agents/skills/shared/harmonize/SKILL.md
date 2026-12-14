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

1. **Clarity.** Find what makes the edits hard for the user to follow and fix it.
2. **Brevity.** If an edit says more than the prompt calls for, try a shorter
   version. Make sure your proposal keeps context.
3. **Redundancy.** Remove repetition that adds no clarity.
4. **Positive phrasing.** Replace negative instructions with the desired
   action. For example, change “Don’t use passive voice” to “Use active voice.”
7. **Policies.** Check the edits against applicable policies. Fix
   violations.
