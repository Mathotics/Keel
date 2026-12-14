# Group board cards by parent

* **Status:** Accepted
* **Date:** 2026-12-11

A person reading a Kanban column can see a parent with the children that share that column, instead of hunting for them by issue number. This is a display order only. It does not change status, sprint, or the stored parent.

## Background

The board is status columns inside sprint rows, on the web and on the phone. Cards in a column were listed by issue number. A card that has a parent already shows a “Parent KEY” line. Dragging a card changes its status; it does not save a custom order inside a column.

KEEL-139 asks for children to sit with their parent, with a visible sign of the relationship. The example, for one swimlane, is Story-1, then its subtask, then Story-2, Story-3, Epic-4, then its story, then Story-5, then its subtask.

## Problem Statement

Related cards were scattered through a column in issue-number order. The parent line names the parent, but the child was not next to it, so the family was hard to read.

## Objective(s)

* Within one cell, show each parent followed by the descendants that are also in that cell.
* Make the nesting visible by indent, without removing the Parent KEY line.
* Leave every other board behavior as it is.

## Scope and Deliverables

### In-Scope

* The web board and the phone board.
* One cell means one sprint row and one status column. The master board uses the same rule.
* A full chain when every card in the chain is in that cell: epic, then its story, then that story’s subtask.
* Siblings and roots ordered by issue number.
* Indent by depth. The Parent KEY line stays on every child, including when the parent is in the same cell.

### Out-of-Scope

* Moving a card into its parent’s column or sprint.
* A saved or hand-dragged order inside a column.
* Collapsing a family.
* Backlog, work breakdown, Gantt, or the issue page.
* A new parent, status, or sprint control.

### Deliverables

* Columns on the web board and the phone board that follow this order and indent.

## Technical Requirements

* **Must** treat a cell as one sprint row crossed with one status column.
* **Must** place a card under its parent when that parent card is in the same cell, then that child’s own in-cell children, and so on.
* **Must** order roots by issue number, and order siblings by issue number. A root is a card whose parent card is not in that cell.
* **Must** indent each nested level further than the one above it.
* **Must** keep the Parent KEY line on a child.
* **Must** use the same rules on the web board and the phone board, including the master board.
* **May** leave a parent with no in-cell children looking like any other root.
* **Must Not** move a card to another column or sprint so it can sit with its parent.
* **Must Not** change a card’s status, sprint, or parent as part of this grouping.
* **Must Not** remember a custom order.
* **Must Not** hide the family behind a collapse control.

## Consequences

* **Good:** A family that shares a column reads top to bottom. The parent line still names the parent when the reader wants the key.
* **Bad:** Issue-number order is broken up, so KEEL-8 can appear above KEEL-3 when KEEL-8’s parent is KEEL-2.
* **Risk:** A child whose parent is in another column looks ungrouped. That is intentional: the child stays in its own column, in issue-number order among the other roots there.

## System Design

### Technical Stack and Architecture

This uses the boards that already exist: the web board (project and master) and the phone board. Both already split work into sprint rows and status columns, and a card that has a parent shows that parent’s key. Grouping is how those cards are ordered and indented. Nothing new is stored.

Groups stay expanded. A filter, another column, another sprint, or a parent that is not on the board all mean the parent is not in the cell, so the child is a root. After a drag, the card lands in the destination cell and is placed by these rules. Drag still only changes status. A parent from another project groups the same way when both cards are in the cell. Setting a parent already refuses a loop. If a stored loop were ever present, the walk stops instead of repeating a card.

### UML Diagrams

```mermaid
flowchart TD
  openBoard[Open the board]
  cell[One sprint row and one status column]
  parentHere{Is the parent card in this cell?}
  nest[Place it under that parent and indent it one step]
  rootCard[Leave it as a root in issue-number order]
  openBoard --> cell
  cell --> parentHere
  parentHere -->|yes| nest
  parentHere -->|no| rootCard
```

## Supporting Documentation

* [Boards, sprints, and backlog](boards-sprints-and-backlog.md)
