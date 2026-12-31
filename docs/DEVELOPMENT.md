# How Odojo is built

One-click local Odoo Community for junior developers: installs every requirement, keeps several Odoo
versions side by side, and puts the developer in a ready `custom-addons` folder. Windows (native) and
Ubuntu/Debian.

Community tool. Not made or endorsed by Odoo S.A.

## Run from source

| OS | How |
| --- | --- |
| Windows | Double-click `launch.vbs` (no console) or `start.bat` (console, for debugging) |
| Ubuntu/Debian | `bash start.sh`, or `bash install-linux.sh` to add the applications-menu entry |
| Preview the window only (any OS, nothing installed) | `start.bat --demo`, `bash start.sh --demo`, or double-click `Odojo-demo.command` on macOS |

Odojo serves its window on `127.0.0.1:8765` and opens it as an Edge/Chrome app window. Closing the window
quits Odojo; Odoo servers that were started keep running. The interface is English and Arabic (RTL); tool
output, check details and error hints stay in English.

## Build the downloads

`bash scripts/build.sh` writes `dist/Odojo-Setup.exe` (NSIS, per-user, bundles uv) and `dist/odojo-linux.tar.gz`.
The installer is not code-signed, so Windows SmartScreen warns on downloaded copies.

The README's download buttons point at the files in `downloads/` on the `main` branch. To publish a new build,
copy the three files from `dist/` into `downloads/` and commit them.

The display name lives in three places: `APP_NAME` in `devkit/engine.py`, the title and brand in `devkit/ui.html`,
and `APP` in `installer/odojo.nsi`. Internal names (`.odoo-devkit`, `devkit_hello`, `postgresql-devkit-16`) are
kept so existing installs keep working.

## Versions

Odoo 17.0, 18.0, 19.0 and 20.0 (Community).

| Odoo | Python it accepts | Odojo uses | PostgreSQL | wkhtmltopdf | Port |
| --- | --- | --- | --- | --- | --- |
| 20.0 | 3.12 to 3.14 | 3.12 | 16+ | 0.12.2+ (module `base_report_wkhtmltox`) | 8020 |
| 19.0 | 3.10 to 3.14 | 3.12 | 13+ | 0.12.2+ | 8019 |
| 18.0 | 3.10 to 3.14 | 3.12 | 12+ | 0.12.2+ | 8018 |
| 17.0 | 3.10 to 3.14 | 3.12 | 12+ | 0.12.2+ | 8017 |

Python and PostgreSQL limits are read from each branch (`odoo/release.py`, `odoo/__init__.py`), not assumed.
Odojo re-reads them from the downloaded source and checks the machine against them.

## What Install does

Each step installs, then verifies its own result before the next step starts.

| Step | Installs | Then verifies |
| --- | --- | --- |
| System tools | Windows: winget (Git, PostgreSQL 16, wkhtmltopdf, Node.js + rtlcss). Linux: one root script (apt, patched-Qt wkhtmltopdf, PostgreSQL service, role for the login user, rtlcss in `/usr/local`) | Each tool runs; PostgreSQL answers; wkhtmltopdf is 0.12.2+ and converts a test page |
| Database user | `odooNN` / `odoo` (re-applied on every run, so a changed password is repaired) | Login over localhost as that user; server version against the source's minimum; CREATEDB |
| Source | `git clone --depth 1 --branch NN.0`; an interrupted clone is detected and restarted | Branch matches; declared Python/PostgreSQL limits |
| Python | `uv venv` (managed 3.12), `uv pip install -r requirements.txt`, setuptools<81, watchdog | Python in range; every pin installed (`uv pip install --dry-run`); `uv pip check`; `odoo-bin --version` |
| Config | `odoo.conf`, `.vscode/`, `custom-addons/` with the example module `devkit_hello` | Config parses; addons paths exist; custom-addons holds a module |
| Test run | Throwaway database `devkit_check_NN` with base + web | No errors in the init log; addons paths accepted; a custom module is visible; a QWeb report renders to PDF; libsass; rtlcss with Odoo's `rtlcss.json`; login page + CSS bundle over HTTP on port 81NN; database dropped |

Results are saved per version in `checks.json` and shown as "Health check". "Run checks" repeats all of it
without changing anything. Every step is idempotent: a failed install is resumed by clicking Install again.

## Layout

```
<workspace>/            C:\odoo-dev  or  ~/odoo-dev
  18.0/
    odoo/  venv/  custom-addons/  data/  logs/  odoo.conf  .vscode/
~/.odoo-devkit/         settings.json, system-setup.sh (Linux root script)
```

## Design decisions

- **Python 3.12 for every version.** All four branches accept it, and with 3.12 every compiled dependency
  has a Windows wheel. At most five packages build from source on Windows: four are pure Python, and rjsmin falls
  back to pure Python when no compiler exists (verified). So Windows needs no C++ Build Tools. gevent and
  python-ldap are excluded on Windows by Odoo's own markers.
- **Example module in `custom-addons`.** Odoo 19 and 20 drop an addons folder that holds no module, so an
  empty folder would silently disappear from `addons_path`.
- **`setuptools<81` in every venv.** Odoo 17 imports `pkg_resources`, which newer setuptools no longer ships.
- **Update = fetch + reset, not pull.** A depth-1 clone cannot fast-forward. Update refuses when tracked
  files in `odoo/` were edited.
- **Windows: own PostgreSQL 16 on port 5433 when the existing one is unusable** (unknown `postgres` password,
  stopped, or too old for the Odoo version). Service `postgresql-devkit-16`; the existing server is untouched.
  The port is written to each version's `odoo.conf`, which then decides where that version connects.
- **One PostgreSQL role per version** instead of `dbfilter`. Odoo lists only databases owned by `db_user`,
  so versions sharing one server never see each other's databases.
- **Port = 8000 + major version.** All versions can run at once.
- **Windows workspace is `C:\odoo-dev`.** Avoids long paths and non-ASCII profile names (Arabic usernames).
- **Remove never deletes `custom-addons`, `odoo.conf` or databases.**
- **No `logfile` in `odoo.conf`.** Odojo redirects output to `logs/odoo.log` itself, so a server started from
  VS Code or a terminal still logs to the console.
- **Local API is guarded** by a per-run token and a Host check, because it can run installers.
- **Stdlib only.** No pip dependencies for the app itself.

## Test status

Ubuntu 24.04, clean machine (no PostgreSQL, no dev libraries), normal user with sudo:

| Test | Result |
| --- | --- |
| Install 17.0, 18.0, 19.0, 20.0 with Arabic support | 22 of 22 checks pass on each |
| All four running together | Each serves its port and lists only its own databases |
| Junior flow on 17.0 and 20.0: create database in the browser screen, log in, install a scaffolded module | Works, no errors in the log |
| PostgreSQL stopped | Start explains it; checks flag it; Install again restarts it |
| Database user's password changed | Checks flag it; Install again repairs it |
| custom-addons emptied on 20.0 | Checks flag it; Install again restores the example module |
| Download killed mid-clone | Job fails with a hint; Install again restarts the download and finishes |
| Update (upstream had moved), update again, update with an edited source file | Moves to the new commit; no-op; refuses and names the file |
| Remove | Deletes source and venv; keeps custom-addons, odoo.conf, databases |
| Start twice, bad module name, duplicate module name | Clear errors |

Windows 11 x64 (real laptop that already had Git, wkhtmltopdf, Node.js + rtlcss and a PostgreSQL 13 with an
unknown password), run with `test-windows.bat`:

| Test | Result |
| --- | --- |
| Launcher, uv, tool detection | Works |
| Existing PostgreSQL 13 unusable | Odojo installed its own PostgreSQL 16 on port 5433 through winget; PostgreSQL 13 untouched |
| Install 17.0, 18.0, 19.0, 20.0 with Arabic support | 22 of 22 checks pass on each; every package installed from wheels, no compiler |
| Start, Stop, New module on each version | Pass |

Not tested:

- Windows with nothing preinstalled: winget installing Git, wkhtmltopdf and Node.js, PostgreSQL on the default
  port 5432, and the launcher's first-run download of uv. Run `test-windows.bat` on one clean Windows VM.
- The Odojo window itself on Windows (start.bat opening the Edge app window) was not observed.
- The graphical password prompt (pkexec) on Linux.

## Headless mode and reports

- `test-windows.bat` (or `start.bat --install 17.0+18.0 --exercise --report-dir <folder>`) installs and verifies
  versions in the console, then exercises Start, Stop and New module. `bash start.sh --check 18.0` re-runs checks.
- "Save report" in the window, and every finished task, writes `devkit-report.txt` in the workspace: OS, tools,
  check results and the full task log, without passwords. Juniors send that one file when they are stuck.

## Uninstall

`uninstall-windows.bat` (or `bash start.sh --uninstall`) lists what it will delete, asks for a typed DELETE, then
removes the workspace, Odojo's settings, and on Windows Odojo's own PostgreSQL 16. It keeps shared tools and
any PostgreSQL that was there before. Tested on Linux; the Windows PostgreSQL removal has not been run yet.

## Known limits (v1)

- Linux support is apt-based distros only.
- Community edition only. Enterprise needs repository access and one more `addons_path` entry.
- Linux: if PostgreSQL older than 16 is already installed, Odoo 20 is refused with a clear message. Odojo
  does not upgrade an existing cluster.
- pgvector (Odoo 19/20 AI features) is not installed.
- Odoo servers keep running after Odojo quits.

## Add a version

Add one entry to `VERSIONS` in `devkit/engine.py` (Python version, minimum PostgreSQL, port, label).
