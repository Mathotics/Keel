# RBAC catalog

Roles, permissions, and the dependencies between permissions. This is the map for [Role-based access](../adr/role-based-access.md).

A direct grant uses the same permissions as a role. Saving a grant adds anything it depends on. Removing a permission also removes the grants that depend on it. A person's access is the union of their roles and direct grants. Owner bypasses the list.

## Global roles

* **Owner.** Unrestricted on the whole server and inside every project. More than one Owner is allowed. Only an Owner can grant or revoke Owner. Only an Owner can reset an Owner's password or rename an Owner. The last Owner cannot be removed. An Owner is not also stored as Editor, Member, Custom, or No Access.
* **Admin.** Every global permission except Run SQL queries. No project permission. An Admin can see project names and keys, and can create or delete projects and users. An Admin may reset or rename another Admin, and may not reset or rename an Owner. Opening a project still requires a project role or a direct project grant. An Admin is not also stored as Editor, Member, Custom, or No Access. Run SQL queries is granted on its own.
* **Editor.** View projects, and the global create, edit, and delete permissions for issues, schedules, and sprints, plus Create comments and Delete comments. Comments are created and deleted; there is no separate edit-comment permission. Creating and deleting projects and users stay with Admin, as do renaming users, resetting passwords, and the Admin menu. Work in a project still needs that project's role. Selecting Editor replaces Member, Custom, and No Access.
* **Member.** View projects, the global create and edit permissions for issues and schedules, and the global Create comments permission. Not delete, not sprints, and not Delete comments. Work in a project still needs that project's role. This is the default global role.
* **Custom.** No permissions of its own. The person's global access is only the permissions granted to that person, each one chosen for them. Selecting Custom replaces Member and No Access.
* **No Access.** No permissions. The permission boxes stay clear and cannot be granted while this role is selected. Saving it removes that person's direct grants, project roles, and project grants. Profile, own password, own API tokens, home and nav arrangement, sign out, and Help stay available to every signed-in person. Selecting No Access replaces Editor, Member, and Custom. Selecting Owner or Admin replaces No Access. Clearing No Access assigns Member again.

Every person has a global role. A person may hold Owner and Admin together. Member is the role when Owner, Admin, Editor, Custom, and No Access are all clear. The global page shows Member in that case, and Editor, Custom, or No Access when that role is selected. Selecting Owner or Admin clears Editor, Member, Custom, and No Access. Clearing Owner and Admin assigns Member again, unless Editor, Custom, or No Access is selected.

## Project roles

One project role per person per project, plus any direct grants.

* **Viewer.** View issues, backlog, board, calendar, gantt, WBS, sprints, schedules, and notes.
* **Contributor.** Viewer, plus create issues, edit issues, update issues, comment, delete own comments, manage dependencies, and edit notes. Delete own comments applies only to comments that person wrote. Commenting also needs the global Create comments permission. Deleting a comment also needs the global Delete comments permission. Member holds the first and not the second, so a Member who is a Contributor can comment and cannot delete comments.
* **Project Owner.** Every project permission.

Several Project Owners are allowed. A Project Owner cannot remove the last Project Owner of that project. A global Owner can.

The project access page is `/projects/{key}/access`. The project page links to it with an Access button in the row with Board, Backlog, Sprints, Schedules, Notes, and New issue. That button is not in the Admin menu. Opening the page needs View project RBAC. Saving it needs Manage project RBAC. Project Owner holds both.

**Everyone.** The project owner can grant one project role to every signed-in person, and can grant project permissions to every signed-in person, without adding each person. A person's own role and direct grants are added to those. No Access does not receive the everyone grant. A global permission that is necessary for a project action is still required. A project with an everyone role or everyone permission is listed for people who otherwise only see projects they belong to.

## Global permissions

* **View projects.** See every project name and key. Without it, the project list includes only projects where the person holds a project role or a direct project grant. Member holds this permission.
* **Create projects.** Requires View projects. The creator becomes Project Owner of the new project.
* **Delete projects.** Requires View projects. Deletes any project.
* **Display Admin menu.** Shows the Admin control in the top bar.
* **View Log Tracker.** Requires Display Admin menu.
* **View global RBAC page.** Requires Display Admin menu.
* **Manage global RBAC.** Requires View global RBAC page. An Admin cannot change Owner membership. Only an Owner or Admin can grant or revoke Admin. Nobody can change their own global access.
* **View users.** The Users link under the Admin menu. It does not require Display Admin menu. When it is the only Admin item that person can open, the Admin menu still appears. `GET /api/v1/users` and `GET /api/v1/users/{user_id}` stay available to every signed-in person, including No Access, so assignee lists and the phone app can read display names. Creating, renaming, deleting, and resetting passwords still require this permission.
* **Create users.** Requires View users. A new person is Member.
* **Delete users.** Requires View users. A person still cannot delete their own user. Deleting an Owner follows the Owner rules above.
* **Rename users.** Requires View users. Renaming an Owner requires the actor to be an Owner. An Admin may rename another Admin.
* **Reset another user's password.** Requires View users. It does not change the signed-in person's own password. Resetting an Owner requires the actor to be an Owner. An Admin may reset another Admin.
* **Run SQL queries.** Open `/query`, list the visible schema, and submit one read-only SQL command on `POST /api/v1/query`. Every Owner holds it. No other role includes it until someone grants it. Results are limited to rows the caller can already see. A password hash, API token, or session cookie is refused even for an Owner.
* **Create issues.** Requires View projects. Necessary before creating an issue in a project. It does not create issues in every project.
* **Edit issues.** Requires View projects. Necessary before editing issue fields in a project. It does not edit issues in every project. Updating status, assignee, or sprint placement is a separate project permission and has no global gate.
* **Delete issues.** Requires View projects. Necessary before deleting an issue in a project. It does not delete issues in every project.
* **Create comments.** Requires View projects. Necessary before commenting in a project. It does not allow comments in every project.
* **Delete comments.** Requires View projects. Necessary before deleting one's own comments or anyone's comments in a project. It does not delete comments in every project.
* **Create schedules.** Requires View projects. Necessary before creating a schedule in a project. It does not create schedules in every project.
* **Edit schedules.** Requires View projects. Necessary before editing a schedule in a project, including pause and resume. It does not edit schedules in every project.
* **Delete schedules.** Requires View projects. Necessary before deleting a schedule in a project. It does not delete schedules in every project.
* **Create sprints.** Requires View projects. Necessary before creating a sprint in a project. It does not create sprints in every project.
* **Edit sprints.** Requires View projects. Necessary before editing a sprint in a project. It does not edit sprints in every project.
* **Delete sprints.** Requires View projects. Necessary before deleting a sprint in a project. It does not delete sprints in every project. Starting or completing a sprint has no global gate.

Admin holds every global permission except Run SQL queries. Editor holds View projects and the global create, edit, and delete permissions for issues, schedules, and sprints, plus Create comments and Delete comments. Member holds View projects, Create issues, Edit issues, Create comments, Create schedules, and Edit schedules. Custom holds none of its own. No Access holds none and clears stored grants. Owner bypasses them.

## Project permissions

View:

* **View issues.** The project issue list and an issue page, including history.
* **View backlog.** Requires View issues.
* **View board.** Requires View issues.
* **View calendar.** Requires View issues.
* **View gantt.** Requires View issues.
* **View WBS.** Requires View issues.
* **View dependencies.** Requires View issues.
* **View sprints.** Does not require View issues.
* **View schedules.** Does not require View issues.
* **View notes.** Requires View issues. Opens the project notes page.

Issue work:

* **Create issues in a project.** Requires View issues, and the global Create issues permission. The global permission is necessary and is not sufficient on its own.
* **Edit issues in a project.** Requires View issues, and the global Edit issues permission. Title, description, definition of done, location, target release, type, priority, impact, risk assessment, approver, dates, estimates, story points, business value, cost, labels, and parent or child links.
* **Update issues.** Requires View issues. Status, assignee, and which existing sprint the issue is on. No global gate.
* **Delete issues in a project.** Requires View issues, and the global Delete issues permission.
* **Comment on issues.** Requires View issues, and the global Create comments permission. The global permission is necessary and is not sufficient on its own.
* **Delete own comments.** Requires Comment on issues, and the global Delete comments permission. Applies only to comments that person wrote.
* **Delete any comment.** Requires Delete own comments, and the global Delete comments permission. Includes comments written by other people.
* **Manage dependencies.** Requires View issues.

Sprints:

* **Create sprints in a project.** Requires View sprints, and the global Create sprints permission.
* **Edit sprints in a project.** Requires View sprints, and the global Edit sprints permission. Name and dates.
* **Delete sprints in a project.** Requires View sprints, and the global Delete sprints permission.
* **Start or complete sprints.** Requires View sprints. No global gate.

Schedules:

* **Create schedules in a project.** Requires View schedules, and the global Create schedules permission.
* **Edit schedules in a project.** Requires View schedules, and the global Edit schedules permission. Includes pause and resume.
* **Delete schedules in a project.** Requires View schedules, and the global Delete schedules permission.

Notes:

* **Edit notes in a project.** Requires View notes. Adds, renames, and deletes sections and pages, and saves a page body. No global gate.
* **Comment on notes.** Requires View notes, and the global Create comments permission. Adds a comment under a page without changing the page. The author may remove their own comment. Delete any comment removes one written by someone else.

Project administration:

* **Change project settings.** Requires View issues. Name, description, README, sprint cadence, cadence length, lookahead, and currency. The project settings routes and the homepage README save check this permission.
* **Delete this project.** Requires View issues. Deleting a project is allowed with this permission or with the global Delete projects permission. An Owner may delete either way.
* **View project RBAC page.** Requires View issues.
* **Manage project RBAC.** Requires View project RBAC page.

The project access page checks View project RBAC and Manage project RBAC. Every other route that reads or writes one project's issues, comments, dependencies, sprints, schedules, board, backlog, calendar, gantt, or settings checks that project's permission. Search, lookup, and label lists leave out projects the person cannot view. `GET /api/v1/users` and `GET /api/v1/users/{user_id}` stay open to every signed-in person.

## Always allowed

Every signed-in person, including No Access, can open their profile, change their own password, manage their own API tokens, arrange home and nav, sign out, and open Help, License, `/docs`, and `/redoc`. They can also `GET /api/v1/users` and `GET /api/v1/users/{user_id}`. `GET /health`, `/login`, and `/assets/` stay public. Server CLI backup, restore, `keel users set-password`, and `keel users create-token` stay operator actions on the machine.

## Signed-in but not allowed

A signed-in person who opens a global page they cannot use sees a forbidden page in the normal shell. The API returns 403. They are not sent to `/login`.

## Day-one assignments

Stored by the upgrade. Project routes enforce these roles.

* **jacob_hootman:** Owner, and Project Owner on BOAT, HOUSE, KEEL, and PERSONAL.
* **Cursor:** Member, and Contributor on KEEL.
* **danielle_hootman:** Member, and Contributor on HOUSE.
* **Anyone else with no global role:** Member.

If jacob_hootman is missing and the server has no Owner, the earliest user becomes Owner.
