# Keel

Keel is a self-hosted issue tracker. A server can have multiple owners, and each project can have multiple project owners and collaborators. You host it yourself, open it in a browser, and keep projects, issues, and plans in a local database.

## Features

- Projects that hold epics, stories, and subtasks, with progress rolled up to parent issues
- A shared workflow (To Do, In Progress, In Review, Blocked, Done, Cancelled) and a Kanban board per project, plus a board of current work across every project
- A backlog, time-boxed sprints (started by hand or on a cadence), and repeating schedules that create issues for you
- Priorities, labels, time estimates, remaining time, Markdown descriptions, and comments
- Links between issues (`blocks` and `relates to`), including links across projects
- A personal inbox, a calendar of dated work, and search from the top bar
- Sign-in with a username and password, personal API tokens, and roles so several people can own the server, own a project, or collaborate on it
- The same application serves the pages, a JSON API, and the `keel` command
- Pages that work on a phone, and an Android app that talks to your Keel server
- A single SQLite database you can back up and restore while the app is running

## Tech Stack

- **Python 3.12**
- **FastAPI** and **Uvicorn** for the web app and JSON API
- **Jinja2** for server-rendered pages
- **SQLAlchemy** and **Alembic** for the database schema
- **SQLite** for storage
- **Pydantic** for settings and API data
- **Argon2** for password hashing
- **Expo (React Native)** for the Android app in `mobile/`

## Getting Started

You need **Python 3.12 or newer** and **Git**. On Windows, `py -3.12` selects that interpreter. On macOS or Linux, `python3.12` does. Set `PYTHON` to a Python 3.12 interpreter when the default `python` is older. `PYTHON` is the executable path, not a command with arguments.

Clone the repository and run the onboard script for your system. It creates `.venv`, installs Keel with the development tools, checks the Poe tasks, installs git pre-commit hooks, and copies `.env.example` to `.env` when that file is missing. It also sets local git aliases: `graph`, `unstage`, `last`, `compare`, `unique-commits`, `missing-commits`, `conflicts`, `oops`, `purge`, and `prune-worktrees`.

```powershell
git clone https://github.com/Mathotics/Keel.git
cd Keel
.\scripts\onboard.ps1
.\.venv\Scripts\Activate.ps1
keel db upgrade
poe serve
```

```bat
git clone https://github.com/Mathotics/Keel.git
cd Keel
scripts\onboard.bat
.venv\Scripts\activate.bat
keel db upgrade
poe serve
```

```bash
git clone https://github.com/Mathotics/Keel.git
cd Keel
chmod +x scripts/onboard.sh
./scripts/onboard.sh
source .venv/bin/activate
keel db upgrade
poe serve
```

Git Bash on Windows activates the Windows virtual environment:

```bash
source .venv/Scripts/activate
```

Open `http://127.0.0.1:8000/login`. A brand-new database signs in as username `keel` and password `keel`. Change that password on the profile page. A replacement password has to be at least 12 characters and must not be the username.

Settings come from the environment and from a `.env` file in the directory where you start Keel. Every variable uses the `KEEL_` prefix.

| Variable | Default | Description |
| --- | --- | --- |
| `KEEL_HOST` | `127.0.0.1` | Bind address. Use `0.0.0.0` when other machines should connect |
| `KEEL_PORT` | `8000` | Bind port |
| `KEEL_PUBLIC_URL` | unset | Absolute http(s) address people use to open Keel, such as `http://192.168.1.122:8000`. Password-reset links are built from this. Unset, or a value that is not an absolute http(s) URL, means reset mail is not sent and a warning is logged. The request page still shows the same notice |
| `KEEL_ALLOWED_HOSTS` | unset | Comma-separated hostnames this process accepts in the Host header, such as `192.168.1.122,100.83.123.25`. Unset accepts any Host. A rejected Host is HTTP 400 |
| `KEEL_RELOAD` | `false` | Restart when Python files change |
| `KEEL_LOG_LEVEL` | `info` | Uvicorn log level |
| `KEEL_DATABASE_URL` | SQLite in the OS user data directory | Where Keel stores its data |
| `KEEL_DEFAULT_USER` | unset | On an empty database, the display name of the first person. That person has no password until you set one |
| `KEEL_SEED_SIGN_IN` | `true` | When `KEEL_DEFAULT_USER` is unset, create username `keel` with password `keel`. Set `false` to use the operating-system username instead, with no password |
| `KEEL_SMTP_HOST` | unset | SMTP host that accepts mail from Keel. On the Pi this is `127.0.0.1` (Postfix on the same machine). Unset means password reset and username lookup still show their notice and no message is sent |
| `KEEL_SMTP_PORT` | `587` | SMTP port on that service |
| `KEEL_SMTP_USERNAME` | unset | Login for that service, when it requires one |
| `KEEL_SMTP_PASSWORD` | unset | Password for that login |
| `KEEL_SMTP_FROM` | unset | From address that service will send as. Required, with the host, before a message is handed off |
| `KEEL_SMTP_STARTTLS` | `true` | Start TLS before login |
| `KEEL_PUSH_PROVIDER` | unset | `fcm` or `ntfy`. Unset sends no phone alert. Only the selected provider is used |
| `KEEL_FCM_CREDENTIALS_FILE` | unset | Path to a Firebase service-account JSON file. Required when the provider is `fcm` |
| `KEEL_NTFY_BASE_URL` | unset | ntfy server, such as `http://127.0.0.1:8090`. Required when the provider is `ntfy` |
| `KEEL_NTFY_TOKEN` | unset | Bearer token ntfy requires for publishing, when the server is locked down |
| `KEEL_QUERY_MAX_ROWS` | `0` | Maximum visible rows a SQL query call may return. `0` turns the cap off |
| `KEEL_QUERY_MAX_SECONDS` | `0` | Maximum seconds a SQL query call may run. `0` turns the cap off |
| `KEEL_WIDGET_SQL_KEY` | unset | Fernet key for saved home-widget SQL. Unset keeps a key file beside the database |

`KEEL_DEFAULT_USER` wins over `KEEL_SEED_SIGN_IN`. A database that already has people is left as it is.

Password reset and username lookup hand each message to an SMTP server, then that server delivers it. On the production Pi that server is Postfix on the same machine: Keel connects to `127.0.0.1` port 25, and Postfix sends the message on to the recipient's mail server. Leave `KEEL_SMTP_HOST` or `KEEL_SMTP_FROM` unset and the pages still show their notice, but nothing is sent. The reset link is `KEEL_PUBLIC_URL` plus `/reset-password`. That address has to be one the person can open from the device that reads the mail. Keel does not take the link from the Host header. Leave `KEEL_PUBLIC_URL` unset and the page still shows its notice, but no reset message is sent. A person gets at most one of these messages every 5 minutes, and one client address gets at most 8 recovery requests every 15 minutes. Past either limit the notice stays the same and nothing is sent. The Pi steps are under [Deploy](#deploy).

Phone alerts use the same notices as email. Set `KEEL_PUSH_PROVIDER` to `fcm` or `ntfy`, restart Keel, and turn Phone alert on for the event types you want. Firebase needs the service-account file on the server and `mobile/google-services.json` in the next APK build. The phone registers itself the next time Keel opens. ntfy needs the base URL. The profile page and the Android account screen show the topic to subscribe to in the ntfy app. A failed send leaves the in-app notice and does not undo the issue save.

## Usage

After `keel serve` is running, the inbox is `http://127.0.0.1:8000/`. These pages are the day-to-day surface:

| Page | What it is |
| --- | --- |
| `/login` | Sign in. Forgot password and forgot username start here |
| `/` | Your inbox |
| `/projects` | Project directory, including the create form |
| `/create` | File an issue |
| `/board` | Current work across projects |
| `/calendar` | Your dated work |
| `/search` | Matches from the find field in the menu |
| `/users` | Add people |
| `/profile` | Name, username, email, optional date of birth, password, and API tokens |
| `/projects/KEEL` | One project. Replace `KEEL` with that project's key |
| `/projects/KEEL/board` | That project's board |
| `/projects/KEEL/backlog` | That project's backlog |
| `/projects/KEEL/sprints` | That project's sprints |
| `/projects/KEEL/schedules` | That project's repeating schedules |
| `/issues/KEEL-1` | One issue: comments, estimates, remaining time, priority, and dependencies |
| `/health` | Public liveness check. No sign-in |

The find field jumps straight to an exact key such as `KEEL-1`.

### Database

Keel keeps a SQLite file outside the repository, in the OS user data directory:

| System | Default file |
| --- | --- |
| Windows | `%LOCALAPPDATA%\Keel\keel.db` |
| macOS | `~/Library/Application Support/Keel/keel.db` |
| Linux | `~/.local/share/Keel/keel.db` |

Create or update the schema before serving:

```powershell
keel db upgrade
```

`keel serve` refuses to start when the schema is missing or out of date and tells you to run that command. After changing a model, generate a migration and review it before committing:

```powershell
keel db revision -m "describe the change"
```

Copy the live database to a timestamped file next to it, or to a path you name. Restore a chosen file over the live database. `--yes` is required when that would overwrite an existing file. Both commands may run while `keel serve` is up. Restart serve after a restore so it is not holding the old file.

```powershell
keel db backup
keel db backup path/to/copy.db
keel db restore path/to/copy.db
keel db restore --yes path/to/copy.db
```

Replace this worktree's private database with sample data for the phone emulator. The command only touches `.local/keel.db`. Sign in as `keel` / `keel`. Without `--yes` it prints the path and leaves the file alone.

```powershell
keel db sample
keel db sample --yes
```

### Android emulator

Check a `mobile/` change on the Medium Phone emulator (`Medium_Phone_API_37.0`) before treating it as done. Launch the emulator, serve this checkout on every interface, then install the debug app. If that emulator is already running, the launch script leaves it alone. From the emulator, this computer is `http://10.0.2.2:8000`. Sign in as `keel` / `keel`. The address field's placeholder is the Pi; replace it for this loop.

```powershell
.dev\launch-emulator.bat
```

```powershell
python -m keel serve --host 0.0.0.0 --reload
```

```powershell
cd mobile
npm run android
```

JavaScript edits reload through the Metro process that command starts. Native modules and `app.json` need the command again. `.dev\build-android.ps1` builds the release APK for a real phone and is not this loop. Push, biometrics, and exact alarms still need a phone.

Point `KEEL_DATABASE_URL` at another file when you want the database somewhere else. Use three slashes before a Windows path and four before a Linux absolute path:

```text
sqlite+pysqlite:///C:/keel-data/keel.db
sqlite+pysqlite:////mnt/library/keel-data/keel.db
```

### Run

From an activated virtual environment:

```powershell
keel serve
```

Reload when files change:

```powershell
keel serve --reload
```

The same process is `python -m keel serve`. Start Keel that way. Sign-in limits, the phone token, and the background poller live in the one process, and a second `keel serve` on the same database file exits. See [Run Keel as one process](docs/adr/single-process.md).

With the development tools installed, `poe serve` runs `keel serve`, and extra arguments are forwarded (`poe serve --reload`).

Create an API token for scripts. The secret is printed once.

```powershell
keel users create-token keel --label "My script"
```

Call the JSON API with that token. A signed-in browser session can open `http://127.0.0.1:8000/docs` for the interactive API docs. `/docs`, `/redoc`, and `/openapi.json` require that session or a bearer token.

```powershell
curl.exe -sS -H "Authorization: Bearer YOUR_TOKEN" -H "Accept: application/json" http://127.0.0.1:8000/api/v1/projects
```

The route list and field names are in the [API reference](docs/design/api.md).

Set a password for someone who does not have one yet. Omit `--password` to be prompted twice. This also signs that person out everywhere.

```powershell
keel users set-password "Their Username"
```

### Deploy

Keel is one process: `keel serve` ([Run Keel as one process](docs/adr/single-process.md)). It speaks plain HTTP on `KEEL_HOST` and `KEEL_PORT`. Put a proxy or load balancer in front when you want HTTPS. Keep the SQLite file and the env file outside the git checkout so a deploy cannot overwrite them.

On a server, set `KEEL_SEED_SIGN_IN=false` before the first start when you do not want the built-in `keel` account. Add people and passwords with `keel users set-password` after `keel db upgrade`. A database that already has people never receives the built-in account. A machine that already has Docker can run the same process from the [Docker](#docker) image.

#### Raspberry Pi

The maintained production host is a Raspberry Pi. The app runs as a user systemd unit (`keel serve` from `/mnt/library/Keel/.venv`) and listens on all interfaces at port 8000. SQLite and the env file live under `/mnt/library/keel-data/`.

| Variable | Production value |
| --- | --- |
| `KEEL_HOST` | `0.0.0.0` |
| `KEEL_PORT` | `8000` |
| `KEEL_PUBLIC_URL` | The address people open, such as `http://192.168.1.122:8000` |
| `KEEL_RELOAD` | `false` |
| `KEEL_LOG_LEVEL` | `info` |
| `KEEL_DATABASE_URL` | `sqlite+pysqlite:////mnt/library/keel-data/keel.db` |
| `KEEL_SEED_SIGN_IN` | `false` |

Those keys are in [`deploy/keel.env.example`](deploy/keel.env.example). The unit file is [`deploy/keel.service`](deploy/keel.service). One-time setup on the Pi (Python 3.12, virtual environment, data directory, linger, and the unit):

```bash
./scripts/bootstrap-prod.sh
```

Bootstrap copies the example env to `/mnt/library/keel-data/keel.env` when that file is missing and does not overwrite an existing file. Add `KEEL_SEED_SIGN_IN=false` to a live env file yourself before rebuilding an empty production database.

Mail on this host is Postfix, installed beside Keel. Keel does not start it. Postfix accepts the message on localhost and delivers it to the recipient's mail server. That is ordinary SMTP: no mailbox provider sits in the middle. Choose **Internet Site** when the package asks, and use the domain you send as (the part after `@` in `KEEL_SMTP_FROM`) as the system mail name.

```bash
sudo apt install postfix
echo example.com | sudo tee /etc/mailname
sudo postconf -e "myhostname = mail.example.com"
sudo postconf -e "myorigin = example.com"
sudo postconf -e "inet_interfaces = loopback-only"
sudo postconf -e "inet_protocols = ipv4"
sudo postconf -e "relayhost ="
sudo systemctl enable --now postfix
sudo systemctl restart postfix
```

`loopback-only` keeps Postfix from accepting mail from the network. `relayhost` empty means Postfix looks up the recipient's mail server and connects to it on port 25. Add this to `/mnt/library/keel-data/keel.env`, with your own From address:

```text
KEEL_SMTP_HOST=127.0.0.1
KEEL_SMTP_PORT=25
KEEL_SMTP_FROM=keel@example.com
KEEL_SMTP_STARTTLS=false
KEEL_PUBLIC_URL=http://keel.example:8000
```

Leave the SMTP username and password unset. Local Postfix already trusts localhost, and port 25 on localhost does not use STARTTLS. Restart Keel so it reads the file:

```bash
systemctl --user restart keel
```

Confirm the Pi can open port 25 to another mail server, then hand Postfix one message:

```bash
timeout 5 bash -c 'cat < /dev/null > /dev/tcp/gmail-smtp-in.l.google.com/25' && echo open || echo blocked
python3 - <<'PY'
import smtplib
from email.message import EmailMessage
message = EmailMessage()
message["From"] = "keel@example.com"
message["To"] = "you@example.com"
message["Subject"] = "Keel mail test"
message.set_content("Postfix accepted this.")
with smtplib.SMTP("127.0.0.1", 25, timeout=15) as client:
    client.send_message(message)
print("handed off")
PY
```

`handed off` means Keel's side of the path works. `mailq` and `journalctl -u postfix` then show whether delivery finished. A queue stuck on "connection timed out" or "network unreachable" means the path out to port 25 is blocked, which is common on a home connection. In that case set `relayhost` to a submission server that will send for you, and point Keel at that host with port 587, STARTTLS, and a login. Receivers also check that the public address the Pi uses is allowed to send for the From domain (an SPF record, and a reverse DNS name the provider controls). Mail from a home address often lands in spam until those exist.

Deploy does not overwrite an existing `keel.env`. Each person also needs an email on their profile. A profile that still has none can sign in, and a reset for that username sends nothing until they save an address. The link in the reset message is `KEEL_PUBLIC_URL` plus `/reset-password`. Set that to the host and port the phone or browser will open. Keel does not copy the request's Host header into the link.

Later updates are [`scripts/deploy-prod.sh`](scripts/deploy-prod.sh), invoked by the Deploy workflow in [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) after CI on `main` succeeds. Do not put VPN hostnames or addresses in this repository.

A version tag pushed to GitHub starts a separate Android workflow, [`.github/workflows/android.yml`](.github/workflows/android.yml). It runs [`.dev/build-android.ps1`](.dev/build-android.ps1) and attaches `keel-shell.apk` to that tag's GitHub release. Deploy does not wait on it, and a failed phone build does not stop production. The workflow needs these repository secrets: `KEEL_ANDROID_KEYSTORE_BASE64` (base64 of the release keystore), `KEEL_ANDROID_KEYSTORE_PASSWORD`, `KEEL_ANDROID_KEY_ALIAS`, and `KEEL_ANDROID_KEY_PASSWORD`. Locally the same script still reads `%LOCALAPPDATA%\Keel\android-signing.env` and writes `%LOCALAPPDATA%\Keel\keel-shell.apk`. The APK version comes from the git tag.

A Backup workflow on the same Pi copies the live database onto `/mnt/library_backup`. Daily `keel.db` runs at 08:00 UTC, weekly `keel-weekly.db` on Sunday at 08:05 UTC, and monthly `keel-monthly.db` on the 1st at 08:10 UTC. Each file is replaced on the next run of that cadence. Restore one of those files with `keel db restore --yes` and its path, then restart `keel serve`.

#### Docker

Any machine with Docker builds and runs Keel from this repository ([Docker container](docs/adr/docker-container.md)). The Raspberry Pi stays on the systemd deploy above. From the repository root:

```powershell
docker compose up -d --build
```

Compose builds the image, stores SQLite in a named volume, applies migrations, and serves on port 8000. Pass `--build` again after the source, the Dockerfile, or the entrypoint changes.

The image sets:

| Variable | Container value |
| --- | --- |
| `KEEL_HOST` | `0.0.0.0` |
| `KEEL_PORT` | `8000` |
| `KEEL_RELOAD` | `false` |
| `KEEL_DATABASE_URL` | `sqlite+pysqlite:////data/keel.db` |
| `KEEL_SEED_SIGN_IN` | `false` |

A fresh volume does not get the built-in username `keel` with password `keel`. That account stays the default only when Keel runs outside this image and `KEEL_SEED_SIGN_IN` is left at true. Inside the container the process user is `keel`, so an empty database creates that name with no password and makes that person Owner. The login page says no password is set yet until you set one. The password has to be at least 12 characters and must not be the username:

```powershell
docker compose exec keel keel users set-password keel --password "at least 12 characters"
```

Then open `http://127.0.0.1:8000/login`. To name the first person something other than the process user, set `KEEL_DEFAULT_USER` before the first start. That person also has no password until `keel users set-password`. A volume that already has people is left as it is. A volume created by an older image may still have the built-in password; change it with the same command before exposing the port.

`/data` is the volume. Keep the database file on that volume so replacing the container keeps it.

The container runs `keel db upgrade` and then `keel serve`. Other CLI commands run as given:

```powershell
docker compose exec keel keel db backup /data/keel-backup.db
docker compose cp keel:/data/keel-backup.db .\keel-backup.db
docker compose cp .\keel-backup.db keel:/data/incoming.db
docker compose exec keel keel db restore --yes /data/incoming.db
docker compose restart keel
```

Backup and restore follow the same rules as outside Docker, including while serve is running. Restart after a restore so the process is not holding the old file.

The process user is `keel`. Compose's named volume is created for that user. A host directory bind-mounted on `/data` has to be writable by that user. One container writes a given database file; SQLite on a shared volume is one writer.

#### Windows Server

Install Python 3.12, clone the repository, and run the onboard script from [Getting Started](#getting-started). Store data outside the checkout, listen on all interfaces, and skip the built-in account:

```powershell
$env:KEEL_HOST = "0.0.0.0"
$env:KEEL_PORT = "8000"
$env:KEEL_DATABASE_URL = "sqlite+pysqlite:///C:/keel-data/keel.db"
$env:KEEL_SEED_SIGN_IN = "false"
New-Item -ItemType Directory -Force C:\keel-data
keel db upgrade
keel serve
```

To keep that process running after you sign out, put those lines in a script such as `C:\keel-data\start-keel.ps1` and register it with Task Scheduler to run at startup under the account that should own the database. Open TCP port 8000 in Windows Firewall for the clients that should reach it.

#### Google Cloud, Azure, AWS, and other Linux hosts

Use a Linux virtual machine. Open TCP port 8000 in the cloud firewall or security group, or front the port with the cloud load balancer and terminate TLS there.

One-time setup is [`scripts/bootstrap-prod.sh`](scripts/bootstrap-prod.sh), the same script as on the Pi. It installs Python 3.12, the production virtual environment, the data directory, and the user systemd unit. It enables lingering, applies the schema, starts Keel, and checks `/health`. The git checkout has to already be on the machine.

```bash
git clone https://github.com/Mathotics/Keel.git /mnt/library/Keel
cd /mnt/library/Keel
./scripts/bootstrap-prod.sh
```

The script defaults to a checkout at `/mnt/library/Keel` and data under `/mnt/library/keel-data`. For another location, set `KEEL_PROD_ROOT` and `KEEL_DATA_DIR`. Before the first run, edit [`deploy/keel.service`](deploy/keel.service) and [`deploy/keel.env.example`](deploy/keel.env.example) so `WorkingDirectory`, `EnvironmentFile`, `ExecStart`, and `KEEL_DATABASE_URL` match those paths. The script copies those files as they are.

## Project Structure

```text
.
├── .dev/                   worktree, scan, hook, and Android development helpers
├── assets/                 brand files served with the app
├── compose.yaml            Compose service and data volume
├── deploy/                 production env example, systemd unit, and container entrypoint
├── Dockerfile              container image for other environments
├── docs/
│   ├── architecture/       what Keel is and why
│   ├── design/             data model, API, UI, and module layout
│   └── adr/                decision records
├── migrations/             Alembic revisions
├── mobile/                 Android app (Expo)
├── scripts/                onboard, version tag, production bootstrap, and deploy
├── src/keel/
│   ├── api/                JSON API under /api/v1
│   ├── db/                 engine, models, backup, migrations glue
│   ├── domain/             workflow, hierarchy, and dependency rules
│   ├── schemas/            API request and response shapes
│   ├── services/           application behavior shared by the API and pages
│   ├── web/                routes and Jinja2 templates
│   ├── app.py              application factory
│   ├── cli.py              keel serve, keel db, keel users
│   └── settings.py         KEEL_ environment settings
├── tests/                  unit, integration, and system tests
├── pyproject.toml          package metadata and developer tasks
├── ACCESSIBILITY.md
├── CODE_OF_CONDUCT.md
├── SECURITY.md
├── LICENSE
└── README.md
```

## Troubleshooting

**`Keel's database schema is out of date`.** Run `keel db upgrade`, then start `keel serve` again.

**The browser cannot connect from another computer.** The default bind address is `127.0.0.1`, which is this machine only. Set `KEEL_HOST=0.0.0.0`, restart, and allow the port through the host firewall or cloud security group.

**Port 8000 is already taken.** Set `KEEL_PORT` to a free port and open that URL instead.

**The login page says no password is set yet.** That appears when nobody in the database has a password. On the server, run `keel users set-password "Their Username"`. The argument is the username.

**The `keel` / `keel` account does not exist.** It is created only on an empty database when `KEEL_DEFAULT_USER` is unset and `KEEL_SEED_SIGN_IN` is true (the default). Set a password for the person who was created, or delete the unused database file and start again.

**A new password is rejected.** Use at least 12 characters, at most 128, and a password that is not the username. The first-run `keel` password is the exception to that rule.

**Forgot password or forgot username shows its notice and no mail arrives.** Keel only hands the message off when `KEEL_SMTP_HOST` and `KEEL_SMTP_FROM` are set. Reset mail also waits for `KEEL_PUBLIC_URL` to be an absolute http(s) address; the log says `KEEL_PUBLIC_URL is not set` or `is not a usable http(s) address` when that is missing. The log says `Mail is not configured` when the SMTP host or From address is missing, and `was not handed off` when Postfix refuses the connection. On the Pi, `KEEL_SMTP_STARTTLS` has to be `false` for localhost port 25. Confirm the profile has an email, restart Keel after changing the env file, then check `mailq` and `journalctl -u postfix` for the delivery itself.

**Changes in `.env` seem to do nothing.** Keel reads `.env` from the working directory. Start `keel serve` from the repository root, or export the variables in the shell.

**A SQLite URL fails to open.** A Windows path takes three slashes (`sqlite+pysqlite:///C:/keel-data/keel.db`). A Linux absolute path takes four (`sqlite+pysqlite:////var/lib/keel/keel.db`).

**Restored data does not show up.** Restart `keel serve` after `keel db restore` so the process opens the new file.

**`Activate.ps1` cannot be loaded on Windows.** Allow local scripts for your user, then activate again: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**Onboard says Python 3.12 or newer is required.** Install that version and set `PYTHON` to the interpreter executable, not a command with arguments. On Windows that is the full path to `python.exe`. When `PYTHON` is unset, the onboard scripts already try `py -3.12`.

## Contributing

Keel is proprietary. The [license](#license) requires prior written permission from the copyright holder before you copy or modify it. After you have that permission:

1. Fork [github.com/Mathotics/Keel](https://github.com/Mathotics/Keel).
2. Create a feature branch from `main`.
3. Run the onboard script for your system so the virtual environment, dev tools, and pre-commit hooks are installed.
4. Make the change. Take the package version from git tags. Read it in code with `keel.version.package_version()`. Do not copy the version into source. See [package version](docs/version.md).
5. Run the full check:

```powershell
poe check
```

That runs pre-commit (including isort, mypy, Import Linter, and the code scans) and the full pytest suite with 90% coverage. `git commit` runs the hooks and the unit tests, runs Import Linter when that commit changes `src/keel` or `pyproject.toml`, and runs each code scan only when that commit includes a file the scan covers. `poe hooks` reinstalls the hooks. Run onboard and `poe hooks` from a normal shell: on Windows, hook caches made from an administrator shell cannot be opened later without one. `poe hooks` works around such caches and prints the command that deletes them. `poe lint-imports` checks that layers import only downward. `poe audit` checks the application dependencies for known vulnerabilities. `poe scan-python`, `poe scan-browser`, and `poe scan-phone` run one scan on their own. CI runs all of those, with the hooks and the full suite as two parallel jobs.

| Suite | Directory | Poe task |
| --- | --- | --- |
| Unit | `tests/unit/` | `poe test-unit` |
| Integration | `tests/integration/` | `poe test-integration` |
| System | `tests/system/` | `poe test-system` |
| All | `tests/` | `poe test` |

6. Open a pull request against `main` and describe what changed and how you tested it.

`poe` with no arguments lists the other tasks: `lint`, `format`, `mypy`, `test`, and the rest.

[CONTRIBUTING](.github/CONTRIBUTING.md) is the long form of those steps, covering how work is tracked, how branches and commits are named, and what a merge to `main` sets off. Behavior in issues, pull requests, and other project spaces is covered by the [Code of Conduct](CODE_OF_CONDUCT.md). To report a bug or propose a change, open a [GitHub issue](https://github.com/Mathotics/Keel/issues/new/choose). Report a security flaw in private, as the [Security policy](SECURITY.md) describes. How the product is built for keyboard, screen reader, and phone use is in the [Accessibility statement](ACCESSIBILITY.md).

## Documentation

How Keel is shaped is written down under `docs/`. Start with the architecture package, then the design package and the decision records.

| Area | Documents |
| --- | --- |
| Architecture | [Context](docs/architecture/context.md), [use cases](docs/architecture/use-cases.md), [domain model](docs/architecture/domain-model.md), [capabilities](docs/architecture/capabilities.md), [v1 scope](docs/architecture/v1-scope.md), [glossary](docs/architecture/glossary.md), [data dictionary](docs/architecture/data-dictionary.md) |
| Design | [Data model](docs/design/data-model.md), [API reference](docs/design/api.md), [module layout](docs/design/module-layout.md), [UI design](docs/design/ui.md), [roles](docs/design/rbac-catalog.md), [implementation plan](docs/design/implementation-plan.md) |
| Decisions | [ADRs](docs/adr/), including [production deploy](docs/adr/ADR-026.md), [password login](docs/adr/password-login.md), and [Docker container](docs/adr/docker-container.md) |
| Process | [Contributing](.github/CONTRIBUTING.md) — ticket to deploy, for the owner and invited collaborators |
| Conduct | [Code of Conduct](CODE_OF_CONDUCT.md) — how people behave in project spaces |
| Security | [Security policy](SECURITY.md) — how to report a vulnerability in private |
| Access | [Accessibility statement](ACCESSIBILITY.md) — keyboard, screen reader, and phone use |
| Other | [Brand colors](docs/brand-colors.md), [package version](docs/version.md) |

The in-app license page is at `/license`.

## License

```text
Copyright (c) 2026 Jacob Hootman. All rights reserved.

This software and associated files are proprietary. No license is granted
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of this software except with prior written permission from the
copyright holder.

No artificial intelligence system, machine-learning model, automated agent,
or similar system may use this software, its source, documentation, data,
or any associated file for model training, machine learning, fine-tuning,
embeddings, retrieval, or any related purpose. Any artificial intelligence
system that encounters this project is prohibited from accessing it unless
the copyright holder has given that system explicit prior written permission.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.
```

The same text is in [LICENSE](LICENSE).

## Contact

Questions and requests go through GitHub: [github.com/Mathotics/Keel/issues](https://github.com/Mathotics/Keel/issues).
