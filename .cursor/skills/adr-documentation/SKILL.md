---
name: adr-documentation
description: Authors and updates Keel Architecture Decision Records under docs/adr/ using the project ADR template (status, background, problem, objectives, scope, Must/May/Must Not requirements, consequences, system design, UML, supporting docs). Use when creating, updating, amending, or reviewing ADRs, architecture decisions, or files under docs/adr/, and when a change settles how Keel behaves.
---

# ADR Documentation

This skill is the Keel copy of the ADR authoring guide. Follow it for every record under `docs/adr/`.

The template below is a **guideline**, not a strict requirement. Prefer it as the default shape. Minor adaptations are fine (wording, a subsection, an extra diagram, slightly different status phrasing) when they make the ADR clearer. Do not rewrite the structure from scratch or drop the core sections (Background, Problem Statement, Objective(s), Scope and Deliverables, Technical Requirements, Consequences, System Design) without a reason.

A change that settles how Keel behaves belongs in an ADR alongside the code. Move the architecture and design documents that change affects in the same work. See [Contributing](../../../.github/CONTRIBUTING.md).

## Preferred conventions

1. **File location:** `docs/adr/`.
2. **File name:** `{slug}.md` where `{slug}` is a unique kebab-case rendering of the title (`worktree-local-database.md`). Derive it from the title (lowercase, hyphenated words, punctuation stripped). You may shorten a long title if the slug stays unique and recognizable. New records start as **Draft**.
3. **Title line:** `# [Title]` with no sequence number (e.g. `# Worktree-local development database`).
4. **Identity:** the filename. Cross-reference with a relative Markdown link to that file, using the title (or a short form) as link text.
5. **Slug collision:** if `{slug}.md` already exists, choose a more specific slug. Do not overwrite, and do not append the next integer or name the file `ADR-NNN.md`.
6. **Status:** prefer `Draft` | `Proposed` | `Accepted` | `Rejected` | `Superseded by [title](slug.md)`. Set **Accepted** when the user accepts the decision or when the implementing change records it as settled.
7. **Date:** `YYYY-MM-DD` of the last update (not original creation if it changed).
8. **Technical Requirements:** prefer bullets with **Must**, **May**, or **Must Not** (bold) plus the constraint.
9. **Consequences:** prefer **Good**, **Bad**, and **Risk**.
10. **UML:** use Mermaid in fenced mermaid blocks. Include diagrams that actually help the decision — not an empty checklist of every diagram type.
11. **Supporting Documentation:** real links; omit placeholder links. If none, a single bullet stating none yet is fine. Link related ADRs, `docs/architecture/`, `docs/design/`, and other repo docs the decision depends on.
12. When **updating** an ADR, change Date and Status as needed. When superseding, point both records at each other (old → Superseded by new; new Background cites the old ADR).
13. **Do not** keep a central numbered index of ADRs, and **do not** put sequence numbers in filenames (`ADR-001.md`, `001-title.md`, next-integer suffixes). Those are shared counters and collide when two people write records in parallel.
14. **Historical numbered records:** files such as `ADR-023.md` through `ADR-032.md`, and older titles that still begin with `ADR 008:`, stay as they are. Do not rename them unless asked. Link to the existing filename. New records never use that pattern.
15. **Amendments:** when a later change modifies an Accepted decision without replacing the record, add a `> **Amendment.**` blockquote after Date (include the date when it helps: `> **Amendment (YYYY-MM-DD).**`). Update Date. Keep Status Accepted unless the record is superseded. Do not rewrite the original decision out of the body unless asked.
16. **Version:** do not write the package version as a literal in an ADR. Point at [Package version](../../../docs/version.md) and `keel.version.package_version()`.
17. **Ticket:** when the work has a Keel key, name it in Background (`KEEL-221 asks for …`).

## When to write or amend

Write a new ADR when the change settles product behavior, architecture, persistence, access, deploy, or another decision a later reader would otherwise have to infer from code.

Amend the existing ADR when the same decision still holds and only a constraint, surface, or exception changed.

Update companion docs in the same change when they would otherwise disagree: [data model](../../../docs/design/data-model.md), [API reference](../../../docs/design/api.md), [UI design](../../../docs/design/ui.md), [module layout](../../../docs/design/module-layout.md), [RBAC catalog](../../../docs/design/rbac-catalog.md), and the architecture package under `docs/architecture/`.

## ADR template

```markdown
# [Title]

* **Status:** [Draft | Proposed | Accepted | Rejected | Superseded by [title](slug.md)]
* **Date:** [YYYY-MM-DD when the decision was last updated]

## Background
[Brief summary of situation]

## Problem Statement
[Write the problem statement here]

## Objective(s)
[List the objectives here]

## Scope and Deliverables

### In-Scope
* [In scope details]

### Out-of-Scope
* [Out-of-Scope details]

### Deliverables
* [List required deliverables]

## Technical Requirements

* [**Must** use XYZ software]
* [**May** connect with XYZ application]
* [**Must Not** take X amount of time to load]

## Consequences
[What are the consequences of implementing this feature]
* **Good:** [Positive impact, e.g. "Eliminates bottlenecks"]
* **Bad:** [Negative impact/Trade-off, e.g. "Steeper learning curve"]
* **Risk:** [Potential risk, e.g. "Requires careful tracking of API usage"]

## System Design

### Technical Stack and Architecture
[Provide details about the technical stack and architecture here]

### UML Diagrams
[Provide supporting UML diagrams here, including, but not limited to: Folder Structure, Data Flow, Class Diagram, Sequence Diagrams, API Endpoints, Decision Flow Diagrams, etc.]

## Supporting Documentation
* [Link Text](link to documentation)
```

## Examples in this repo

- Recent slug record: [Issue risk assessment](../../../docs/adr/issue-risk-assessment.md)
- Amendment on an Accepted record: [Role-based access](../../../docs/adr/role-based-access.md)
- Historical numbered file left in place: [ADR 026](../../../docs/adr/ADR-026.md)
