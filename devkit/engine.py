"""Install, run and manage local Odoo Community versions (Windows native + Debian/Ubuntu)."""
import getpass
import glob
import json
import os
import re
import shlex
import shutil
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path

IS_WIN = sys.platform == "win32"
IS_LINUX = sys.platform.startswith("linux")
SUPPORTED = IS_WIN or (IS_LINUX and shutil.which("apt-get") is not None)

APP_NAME = "Odojo"  # display name; also set in ui.html and installer/odojo.nsi
AUTHOR = "Ebrahiem Abdellatef"
APP_HOME = Path.home() / ".odoo-devkit"
SETTINGS_FILE = APP_HOME / "settings.json"
ODOO_REPO = "https://github.com/odoo/odoo.git"
OWN_PG_PORT = 5433  # Odojo's own PostgreSQL on Windows, when the existing one cannot be used
NO_WINDOW = 0x08000000 if IS_WIN else 0

# Python 3.12 is accepted by 17.0-20.0 and has prebuilt Windows wheels for their compiled dependencies.
# py_min/py_max/pg_min are fallbacks: the values declared in the downloaded source win.
VERSIONS = {
    "20.0": {"python": "3.12", "py_min": (3, 12), "py_max": (3, 14), "pg_min": 16, "port": 8020, "tag": "Latest"},
    "19.0": {"python": "3.12", "py_min": (3, 10), "py_max": (3, 14), "pg_min": 13, "port": 8019, "tag": "Supported"},
    "18.0": {"python": "3.12", "py_min": (3, 10), "py_max": (3, 14), "pg_min": 12, "port": 8018, "tag": "Supported"},
    "17.0": {"python": "3.12", "py_min": (3, 10), "py_max": (3, 14), "pg_min": 12, "port": 8017, "tag": "Older"},
}
WKHTML_MIN = (0, 12, 2)

WINGET = {
    "git": "Git.Git",
    "postgres": "PostgreSQL.PostgreSQL.16",
    "wkhtmltopdf": "wkhtmltopdf.wkhtmltox",
    "node": "OpenJS.NodeJS.LTS",
}

APT_LIBS = [
    "build-essential", "libpq-dev", "libxml2-dev", "libxslt1-dev", "libldap2-dev",
    "libsasl2-dev", "libjpeg-dev", "zlib1g-dev", "libffi-dev", "libssl-dev",
]

WIN_DIRS = {
    "git": [r"%ProgramFiles%\Git\cmd"],
    "wkhtmltopdf": [r"%ProgramFiles%\wkhtmltopdf\bin"],
    "node": [r"%ProgramFiles%\nodejs"],
    "npm": [r"%ProgramFiles%\nodejs"],
    "rtlcss": [r"%APPDATA%\npm"],
    "code": [r"%LOCALAPPDATA%\Programs\Microsoft VS Code\bin", r"%ProgramFiles%\Microsoft VS Code\bin"],
    "uv": [r"%USERPROFILE%\.local\bin", r"%LOCALAPPDATA%\Microsoft\WinGet\Links"],
    "winget": [r"%LOCALAPPDATA%\Microsoft\WindowsApps"],
}

WHY = {
    "git": "Downloads the Odoo source code. Later it tracks the modules you write.",
    "postgres": "The database. Every Odoo record, from partners to invoices to your own models, is stored here.",
    "python": "Odoo is written in Python. Each Odoo version gets its own isolated environment, so packages never clash.",
    "wkhtmltopdf": "Turns Odoo's HTML reports into PDF files. Without it, printing an invoice fails.",
    "rtlcss": "Builds right-to-left styles. Needed to use Odoo in Arabic.",
    "libs": "C headers that a few Python packages compile against (PostgreSQL, LDAP, XML, images).",
    "code": "Editor. Odojo writes a ready debug setup for each version.",
}


class StepError(Exception):
    """A failure with a plain-language hint for the UI."""

    def __init__(self, message, hint=""):
        super().__init__(message)
        self.hint = hint


# ---------------------------------------------------------------- settings

def default_workspace():
    # Short ASCII path on Windows: avoids long-path and non-ASCII profile issues.
    if IS_WIN:
        return str(Path(os.environ.get("SystemDrive", "C:") + "\\") / "odoo-dev")
    return str(Path.home() / "odoo-dev")


def load_settings():
    data = {"workspace": default_workspace(), "pg_password": "postgres", "lang": "en"}
    try:
        data.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return data


def save_settings(changes):
    data = load_settings()
    data.update(changes)
    APP_HOME.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


class Paths:
    def __init__(self, version):
        self.root = Path(load_settings()["workspace"]) / version
        self.odoo = self.root / "odoo"
        self.venv = self.root / "venv"
        self.custom = self.root / "custom-addons"
        self.data = self.root / "data"
        self.logs = self.root / "logs"
        self.log = self.logs / "odoo.log"
        self.conf = self.root / "odoo.conf"
        self.pid = self.root / "odoo.pid"
        self.marker = self.root / ".devkit.json"
        self.checks = self.root / "checks.json"
        self.check_log = self.logs / "check.log"
        self.python = self.venv / ("Scripts/python.exe" if IS_WIN else "bin/python")


def pg_port(version=None):
    """Port of the PostgreSQL this version uses: its odoo.conf wins, then the Odojo setting."""
    if version:
        try:
            m = re.search(r"^db_port\s*=\s*(\d+)", Paths(version).conf.read_text(encoding="utf-8"), re.M)
            if m:
                return int(m.group(1))
        except OSError:
            pass
    return int(load_settings().get("pg_port", 5432))


def db_user(version):
    return "odoo" + version.split(".")[0]


# ---------------------------------------------------------------- tool lookup

def refresh_path():
    """Pick up PATH changes made by installers since this process started."""
    if not IS_WIN:
        return
    import winreg
    found = []
    for root, key in (
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
        (winreg.HKEY_CURRENT_USER, "Environment"),
    ):
        try:
            with winreg.OpenKey(root, key) as k:
                found += winreg.QueryValueEx(k, "Path")[0].split(";")
        except OSError:
            pass
    current = os.environ.get("PATH", "").split(";")
    merged = dict.fromkeys(p for p in current + [os.path.expandvars(x) for x in found] if p)
    os.environ["PATH"] = ";".join(merged)


def pg_bin_dir():
    if not IS_WIN:
        return None
    base = os.path.expandvars(r"%ProgramFiles%\PostgreSQL")
    hits = glob.glob(os.path.join(base, "*", "bin", "psql.exe"))

    def major(p):
        name = Path(p).parents[1].name
        return int(name) if name.isdigit() else 0

    return str(Path(max(hits, key=major)).parent) if hits else None


def find_tool(name):
    if name == "uv" and os.environ.get("UV") and os.path.exists(os.environ["UV"]):
        return os.environ["UV"]
    hit = shutil.which(name)
    if hit or not IS_WIN:
        return hit
    dirs = [os.path.expandvars(d) for d in WIN_DIRS.get(name, [])]
    if name in ("psql", "pg_dump") and pg_bin_dir():
        dirs.append(pg_bin_dir())
    for d in dirs:
        for ext in (".exe", ".cmd", ".bat"):
            cand = os.path.join(d, name + ext)
            if os.path.exists(cand):
                return cand
    return None


def out(cmd, timeout=15, env=None):
    """Run a quick command, return its output or None."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env,
                           stdin=subprocess.DEVNULL, creationflags=NO_WINDOW,
                           encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return None
    return (r.stdout or r.stderr or "").strip() if r.returncode == 0 else None


def port_open(port, timeout=0.25):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex(("127.0.0.1", port)) == 0


def first_number(text):
    m = re.search(r"\d+(\.\d+)+", text or "")
    return m.group(0) if m else ""


# ---------------------------------------------------------------- machine check

_tools_cache = {"at": 0.0, "data": None}


def invalidate_tools():
    _tools_cache["at"] = 0.0


def apt_missing(packages):
    res = out(["dpkg-query", "-W", "-f", "${Package} ${Status}\n"] + packages) or ""
    if not res:
        try:
            r = subprocess.run(["dpkg-query", "-W", "-f", "${Package} ${Status}\n"] + packages,
                               capture_output=True, text=True, timeout=15)
            res = r.stdout
        except (OSError, subprocess.SubprocessError):
            res = ""
    ok = {line.split()[0] for line in res.splitlines() if line.endswith("install ok installed")}
    return [p for p in packages if p not in ok]


def check_tools(force=False):
    if not force and _tools_cache["data"] and time.time() - _tools_cache["at"] < 20:
        return _tools_cache["data"]
    refresh_path()
    tools = []

    def add(tid, name, path, version, required=True, note=""):
        tools.append({"id": tid, "name": name, "ok": bool(path), "version": version,
                      "required": required, "why": WHY[tid], "note": note})

    git = find_tool("git")
    add("git", "Git", git, first_number(out([git, "--version"])) if git else "")

    psql = find_tool("psql")
    listening = port_open(pg_port())
    pg_ver = first_number(out([psql, "--version"])) if psql else ""
    note = "" if listening or not psql else "Installed, but the server is not running."
    add("postgres", "PostgreSQL", psql and listening, pg_ver, note=note)

    uv = find_tool("uv")
    add("python", "Python 3.12", uv, "via uv" if uv else "")

    wk = find_tool("wkhtmltopdf")
    add("wkhtmltopdf", "wkhtmltopdf", wk, first_number(out([wk, "--version"])) if wk else "")

    if IS_LINUX and SUPPORTED:
        missing = apt_missing(APT_LIBS)
        add("libs", "Build libraries", not missing, "" if missing else "ready",
            note=("Missing: " + ", ".join(missing)) if missing else "")

    rtl = find_tool("rtlcss")
    add("rtlcss", "Node.js + rtlcss", rtl, first_number(out([rtl, "--version"])) if rtl else "",
        required=False)

    code = find_tool("code")
    add("code", "VS Code", code, "found" if code else "", required=False)

    _tools_cache.update(at=time.time(), data=tools)
    return tools


# ---------------------------------------------------------------- jobs

class Job:
    _count = 0

    def __init__(self, kind, version, steps, strict=True):
        Job._count += 1
        self.strict = strict
        self.checks = []
        self.seq = Job._count
        self.kind = kind
        self.version = version
        self.steps = [{"id": s[0], "title": s[1], "status": "pending"} for s in steps]
        self._fns = [s[2] for s in steps]
        self.log = []
        self.status = "running"
        self.error = ""
        self.hint = ""
        self._transient = False
        self._lock = threading.Lock()

    def say(self, line, transient=False):
        line = line.rstrip()
        if not line:
            return
        with self._lock:
            if self._transient and self.log:
                self.log[-1] = line
            else:
                self.log.append(line)
            self._transient = transient
            if len(self.log) > 1500:
                del self.log[:500]

    def check(self, name, ok, detail="", hint=""):
        """Record one verification. ok is True, False, or None for a note."""
        self.checks.append({"name": name, "ok": ok, "detail": detail})
        self.say(f"  [{ {True: 'PASS', False: 'FAIL', None: 'NOTE'}[ok] }] {name}: {detail}")
        if ok is False and self.strict:
            raise StepError(f"{name}: {detail}", hint)
        return ok

    def save_checks(self):
        p = Paths(self.version)
        if self.checks and p.root.exists() and self.kind != "remove":
            p.checks.write_text(json.dumps({"at": time.strftime("%d %b %Y, %H:%M"), "items": self.checks}),
                                encoding="utf-8")

    def run(self):
        for step, fn in zip(self.steps, self._fns):
            step["status"] = "running"
            self.say(f"== {step['title']}")
            try:
                fn(self)
            except StepError as e:
                step["status"] = "failed"
                self.status, self.error, self.hint = "failed", str(e), e.hint
                self.say(f"FAILED: {e}")
                break
            except Exception as e:  # unexpected: surface it instead of hanging the UI
                step["status"] = "failed"
                self.status, self.error = "failed", f"{type(e).__name__}: {e}"
                self.hint = "Copy the log below and ask your mentor."
                self.say(f"FAILED: {self.error}")
                break
            step["status"] = "done"
        else:
            failed = sum(1 for c in self.checks if c["ok"] is False)
            if failed:
                self.status, self.error = "failed", f"{failed} check(s) failed."
                self.hint = "Each failed line in the log says what is wrong."
            else:
                self.status = "done"
        try:
            self.save_checks()
        except OSError:
            pass
        invalidate_tools()
        try:
            write_report()
        except Exception:  # the report is a convenience, never a reason to fail a task
            pass

    def snapshot(self):
        with self._lock:
            tail = self.log[-250:]
        return {"seq": self.seq, "kind": self.kind, "version": self.version, "steps": self.steps,
                "status": self.status, "error": self.error, "hint": self.hint, "log": tail}


JOB = None
_job_lock = threading.Lock()


def start_job(kind, version, steps, strict=True):
    global JOB
    with _job_lock:
        if JOB and JOB.status == "running":
            raise StepError("Another task is still running.", "Wait for it to finish, then try again.")
        JOB = Job(kind, version, steps, strict)
        threading.Thread(target=JOB.run, daemon=True).start()
    return JOB


def run(job, cmd, cwd=None, env=None, check=True, label=None, hint=""):
    """Run a command and stream its output into the job log."""
    cmd = [str(c) for c in cmd]
    job.say("$ " + (label or " ".join(cmd)))
    try:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
    except OSError as e:
        raise StepError(f"Could not run {Path(cmd[0]).name}: {e}", hint)
    pending = ""
    collected = []
    while True:
        chunk = p.stdout.read1(4096)
        if not chunk:
            break
        parts = re.split(r"(\r\n|\n|\r)", pending + chunk.decode("utf-8", errors="replace"))
        pending = parts.pop()
        for text, sep in zip(parts[0::2], parts[1::2]):
            # A bare \r is a progress update: overwrite it with the next line.
            job.say(text, transient=(sep == "\r"))
            if sep != "\r" and text.strip():
                collected.append(text)
    job.say(pending)
    rc = p.wait()
    if check and rc != 0:
        raise StepError(f"{Path(cmd[0]).name} stopped with an error (exit code {rc}).", hint)
    return rc, "\n".join(collected[-40:])


# ---------------------------------------------------------------- system tools: Windows

def winget_install(job, key, tool):
    if find_tool(tool):
        job.say(f"{tool}: already installed")
        return
    winget = find_tool("winget") or "winget"
    job.say("Windows may ask for permission (a blue-and-yellow shield prompt). Click Yes.")
    run(job, [winget, "install", "--id", WINGET[key], "-e", "--source", "winget", "--silent",
              "--accept-package-agreements", "--accept-source-agreements"], check=False,
        hint="winget is missing. Install 'App Installer' from the Microsoft Store, then click Install again.")
    refresh_path()
    if not find_tool(tool):
        raise StepError(f"{key} did not install.",
                        f"Run this in PowerShell to see why:  winget install --id {WINGET[key]} -e")


def wait_port(port, seconds=90):
    for _ in range(seconds):
        if port_open(port):
            return True
        time.sleep(1)
    return False


def existing_pg_problem(version):
    """Why the PostgreSQL already on this Windows machine cannot serve this Odoo version, or None."""
    if not port_open(pg_port()):
        return "it is not running"
    ok, res = psql_admin("SHOW server_version_num")
    if not ok:
        return "Odojo cannot log in as its 'postgres' user (the password is not the one saved in Settings)"
    major, need = int(res) // 10000, VERSIONS[version]["pg_min"]
    if major < need:
        return f"it is version {major}, and Odoo {version} needs {need} or newer"
    return None


def install_own_pg(job):
    """A separate PostgreSQL 16 on its own port and service; an existing PostgreSQL is left alone."""
    own = {"pg_port": OWN_PG_PORT, "pg_password": "postgres"}
    if port_open(OWN_PG_PORT):
        save_settings(own)
        if psql_admin("SELECT 1")[0]:
            job.say(f"Odojo's PostgreSQL on port {OWN_PG_PORT}: already running")
            return
        raise StepError(f"Port {OWN_PG_PORT} is used by a PostgreSQL that Odojo cannot log in to.",
                        "Enter its 'postgres' password in Settings, then click Install again.")
    if os.path.isdir(os.path.expandvars(r"%ProgramFiles%\PostgreSQL\16")):
        raise StepError("PostgreSQL 16 is installed on this computer but Odojo cannot use it.",
                        "Start its service and enter its 'postgres' password in Settings, then click Install again.")
    winget = find_tool("winget") or "winget"
    job.say("Windows may ask for permission (a blue-and-yellow shield prompt). Click Yes.")
    run(job, [winget, "install", "--id", WINGET["postgres"], "-e", "--source", "winget",
              "--accept-package-agreements", "--accept-source-agreements", "--override",
              f"--mode unattended --unattendedmodeui none --superpassword postgres --serverport {OWN_PG_PORT} "
              "--servicename postgresql-devkit-16 --disable-components pgAdmin,stackbuilder"], check=False,
        hint="winget is missing. Install 'App Installer' from the Microsoft Store, then click Install again.")
    refresh_path()
    job.say("Waiting for Odojo's PostgreSQL service...")
    if not wait_port(OWN_PG_PORT, 120):
        raise StepError(f"PostgreSQL 16 did not start on port {OWN_PG_PORT}.",
                        "Open 'Services', start postgresql-devkit-16, then click Install again.")
    save_settings(own)


def win_postgres(job, version):
    if not find_tool("psql"):
        winget_install(job, "postgres", "psql")
        job.say("Waiting for the PostgreSQL service...")
        if not wait_port(5432):
            raise StepError("PostgreSQL is installed but not answering on port 5432.",
                            "Open 'Services', start the service named postgresql-x64-16, then click Install again.")
        return
    reason = existing_pg_problem(version)
    if not reason:
        job.say(f"PostgreSQL on port {pg_port()}: usable")
        return
    if pg_port() == OWN_PG_PORT:
        raise StepError(f"Odojo's own PostgreSQL has a problem: {reason}.",
                        "Open 'Services', start postgresql-devkit-16, then click Install again.")
    job.say(f"The PostgreSQL already on this computer cannot be used: {reason}.")
    job.say(f"Installing a separate PostgreSQL 16 for Odojo on port {OWN_PG_PORT}. The existing one is not touched.")
    install_own_pg(job)


def win_system_tools(job, version, rtl):
    winget_install(job, "git", "git")
    win_postgres(job, version)
    winget_install(job, "wkhtmltopdf", "wkhtmltopdf")
    if rtl and not find_tool("rtlcss"):
        winget_install(job, "node", "npm")
        run(job, [find_tool("npm"), "install", "-g", "rtlcss"],
            hint="Arabic (RTL) support is optional. Untick it and install again to skip this.")


# ---------------------------------------------------------------- system tools: Linux

def linux_user():
    user = getpass.getuser()
    if not re.fullmatch(r"[a-z_][a-z0-9_-]*", user):
        raise StepError(f"Unsupported Linux username: {user}")
    return user


def linux_role_ready():
    res = out(["psql", "-d", "postgres", "-tAc",
               "SELECT rolcreaterole AND rolcreatedb FROM pg_roles WHERE rolname = current_user"])
    return res == "t"


def apt_candidate_major(package):
    res = out(["apt-cache", "policy", package]) or ""
    m = re.search(r"Candidate:\s*(\d+)", res)
    return int(m.group(1)) if m else 0


def wkhtml_info():
    """(path, version tuple, patched-Qt build?)"""
    wk = find_tool("wkhtmltopdf")
    text = (out([wk, "--version"]) or "") if wk else ""
    nums = tuple(int(n) for n in first_number(text).split(".")[:3]) if first_number(text) else ()
    return wk, nums, "patched qt" in text


# Official wkhtmltopdf builds with patched Qt (the build Odoo recommends), by distro codename.
WKHTML_DEB = r'''. /etc/os-release
case "${VERSION_CODENAME:-}" in
  bookworm|trixie) WK=0.12.6.1-3/wkhtmltox_0.12.6.1-3.bookworm ;;
  bullseye) WK=0.12.6.1-2/wkhtmltox_0.12.6.1-2.bullseye ;;
  *) WK=0.12.6.1-3/wkhtmltox_0.12.6.1-3.jammy ;;
esac
WKURL="https://github.com/wkhtmltopdf/packaging/releases/download/${WK}_$(dpkg --print-architecture).deb"
if curl -fsSL -o /tmp/wkhtmltox.deb "$WKURL" && apt-get install -y /tmp/wkhtmltox.deb; then
  echo "wkhtmltopdf: installed the patched-Qt build"
else
  echo "wkhtmltopdf: patched build unavailable, using the distro package"
  apt-get install -y wkhtmltopdf
fi'''


def linux_system_tools(job, rtl):
    user = linux_user()
    packages = apt_missing(["git", "curl", "ca-certificates"] + APT_LIBS)
    head = ["#!/bin/bash", "# Written by Odojo: everything it changes on the system is in this file.",
            "set -e", "export DEBIAN_FRONTEND=noninteractive"]
    lines = []

    need_pg = not shutil.which("psql") or not port_open(pg_port())
    if not shutil.which("psql"):
        if apt_candidate_major("postgresql") >= 16:
            packages += ["postgresql", "postgresql-client"]
        else:
            # Distro PostgreSQL is too old for Odoo 20: use the official PostgreSQL repository.
            lines += [
                "apt-get update", "apt-get install -y curl ca-certificates",
                "install -d /usr/share/postgresql-common/pgdg",
                "curl -fsSo /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc "
                "https://www.postgresql.org/media/keys/ACCC4CF8.asc",
                '. /etc/os-release',
                'echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] '
                'https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main" '
                "> /etc/apt/sources.list.d/pgdg.list",
            ]
            packages += ["postgresql-16", "postgresql-client-16"]
    need_node = rtl and not shutil.which("rtlcss")
    if need_node and not shutil.which("npm"):
        packages += ["nodejs", "npm"]
    _wk, wk_ver, wk_patched = wkhtml_info()
    need_wk = wk_ver < WKHTML_MIN or not wk_patched

    if packages or need_wk:
        lines += ["apt-get update"]
    if packages:
        lines += ["apt-get install -y --no-install-recommends " + " ".join(packages)]
    if need_wk:
        lines += [WKHTML_DEB]
    if need_pg:
        lines += ["systemctl enable --now postgresql 2>/dev/null || service postgresql start"]
    if need_pg or not linux_role_ready():
        lines += [
            "for i in $(seq 1 30); do runuser -u postgres -- psql -c 'SELECT 1' >/dev/null 2>&1 && break; sleep 1; done",
            f"runuser -u postgres -- psql -tAc \"SELECT 1 FROM pg_roles WHERE rolname='{user}'\" | grep -q 1 "
            f"|| runuser -u postgres -- createuser {user}",
            f"runuser -u postgres -- psql -c 'ALTER ROLE \"{user}\" CREATEDB CREATEROLE'",
        ]
    if need_node:
        # Fixed prefix: whatever npm the user has, rtlcss lands in /usr/local/bin, which is on every PATH.
        npm = shutil.which("npm")
        node_dir = shlex.quote(os.path.dirname(npm)) if npm else "/usr/bin"
        lines += [f'PATH={node_dir}:"$PATH" npm install -g --prefix /usr/local rtlcss']

    if not lines:
        job.say("System tools: nothing to install")
        return
    APP_HOME.mkdir(parents=True, exist_ok=True)
    script = APP_HOME / "system-setup.sh"
    script.write_text("\n".join(head + lines) + "\n", encoding="utf-8")
    run_root(job, script)


def run_root(job, script):
    manual = f"Run this in a terminal, then click the button again:\n  sudo bash {script}"
    if os.geteuid() == 0:
        cmd = ["bash", script]
    elif out(["sudo", "-n", "true"]) is not None:
        cmd = ["sudo", "-n", "bash", script]
    elif shutil.which("pkexec") and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        job.say("Linux will ask for your password to install system packages.")
        cmd = ["pkexec", "bash", script]
    else:
        raise StepError("System packages need administrator rights.", manual)
    run(job, cmd, hint=manual)


# ---------------------------------------------------------------- verification

def fmt(t):
    return ".".join(str(n) for n in t)


def declared(version):
    """Requirements the downloaded Odoo source declares; falls back to the table."""
    info = VERSIONS[version]
    req = {"py_min": info["py_min"], "py_max": info["py_max"], "pg_min": info["pg_min"], "branch": ""}
    p = Paths(version)
    text = ""
    for f in (p.odoo / "odoo" / "release.py", p.odoo / "odoo" / "__init__.py"):
        try:
            text += f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    for key, pat in (("py_min", r"MIN_PY_VERSION\s*=\s*\((\d+),\s*(\d+)\)"),
                     ("py_max", r"MAX_PY_VERSION\s*=\s*\((\d+),\s*(\d+)\)")):
        m = re.search(pat, text)
        if m:
            req[key] = (int(m.group(1)), int(m.group(2)))
    m = re.search(r"MIN_PG_VERSION\s*=\s*(\d+)", text)
    if m:
        req["pg_min"] = int(m.group(1))
    m = re.search(r"version_info\s*=\s*\((\d+),\s*(\d+)", text)
    if m:
        req["branch"] = f"{m.group(1)}.{m.group(2)}"
    return req


def psql_role(version, sql, db="postgres"):
    """Run SQL as this version's own database user, the way Odoo connects."""
    psql = find_tool("psql")
    if not psql:
        return False, "psql was not found"
    env = dict(os.environ, PGPASSWORD="odoo", PGCONNECT_TIMEOUT="10")
    cmd = [psql, "-h", "localhost", "-p", str(pg_port(version)), "-U", db_user(version), "-w", "-d", db,
           "-v", "ON_ERROR_STOP=1", "-tAc", sql]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, env=env, stdin=subprocess.DEVNULL,
                           creationflags=NO_WINDOW, encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return r.returncode == 0, (r.stdout if r.returncode == 0 else r.stderr).strip()


def want_rtl(version):
    try:
        return bool(json.loads(Paths(version).marker.read_text(encoding="utf-8")).get("rtl"))
    except (OSError, ValueError):
        return False


def verify_system(job, version, rtl):
    refresh_path()
    again = "Click Install again so Odojo can set it up."
    git = find_tool("git")
    gv = first_number(out([git, "--version"])) if git else ""
    job.check("Git", bool(gv), gv or "not found", again)

    psql = find_tool("psql")
    pv = first_number(out([psql, "--version"])) if psql else ""
    port = pg_port(version)
    job.check("PostgreSQL server", bool(pv) and port_open(port),
              f"client {pv}, answering on port {port}" if pv and port_open(port)
              else ("installed but not running" if pv else "not found"), PG_DOWN_HINT)

    wk, ver, patched = wkhtml_info()
    if job.check("wkhtmltopdf", ver >= WKHTML_MIN,
                 f"{fmt(ver)} (Odoo needs {fmt(WKHTML_MIN)} or newer)" if ver else "not found", again):
        try:
            r = subprocess.run([wk, "--quiet", "-", "-"], input=b"<html><body><h1>Odojo</h1></body></html>",
                               capture_output=True, timeout=60, creationflags=NO_WINDOW)
            made = r.stdout[:4] == b"%PDF"
        except (OSError, subprocess.SubprocessError):
            made = False
        job.check("wkhtmltopdf makes a PDF", made, "converted a test page" if made else "did not produce a PDF", again)
        if not patched:
            job.check("wkhtmltopdf build", None,
                      "not the patched-Qt build: PDFs print, but page headers and footers can be missing")

    rtlcss = find_tool("rtlcss")
    rv = first_number(out([rtlcss, "--version"])) if rtlcss else ""
    if rtl:
        job.check("rtlcss (Arabic layout)", bool(rv), rv or "not found", again)
    elif not rv:
        job.check("rtlcss (Arabic layout)", None, "not installed: tick Arabic support and install again if you need RTL")


def verify_database(job, version):
    role = db_user(version)
    ok, res = psql_role(version, "SHOW server_version_num")
    why = next((ln.strip() for ln in res.splitlines() if "FATAL" in ln or "refused" in ln), res.strip()[:200] or "failed")
    job.check("Database login", ok, f"{role} logs in over localhost" if ok else why,
              f"Odoo connects as {role} with password 'odoo'. Click Install again to recreate the user.")
    if not ok:
        return
    major, need = int(res) // 10000, declared(version)["pg_min"]
    job.check("PostgreSQL version", major >= need, f"{major} (Odoo {version} needs {need} or newer)",
              f"Upgrade PostgreSQL to {need}+, or use an older Odoo version.")
    ok, res = psql_role(version, "SELECT rolcreatedb FROM pg_roles WHERE rolname = current_user")
    job.check("Can create databases", ok and res == "t", "yes" if ok and res == "t" else "no",
              "Click Install again to recreate the user.")


def verify_source(job, version):
    p = Paths(version)
    req = declared(version)
    ok = (p.odoo / "odoo-bin").exists() and (p.odoo / "requirements.txt").exists() and req["branch"] == version
    job.check("Odoo source", ok,
              f"branch {req['branch']}; it declares Python {fmt(req['py_min'])} to {fmt(req['py_max'])} "
              f"and PostgreSQL {req['pg_min']}+" if ok else "incomplete or wrong branch",
              "Click Install again. Odojo downloads the source again.")


def verify_python(job, version):
    p = Paths(version)
    req = declared(version)
    again = "Click Install again to rebuild the Python environment."
    pv = out([str(p.python), "-c", "import sys; print('%d.%d.%d' % sys.version_info[:3])"]) or ""
    cur = tuple(int(n) for n in pv.split(".")[:2]) if pv else ()
    job.check("Python", bool(cur) and req["py_min"] <= cur <= req["py_max"],
              f"{pv} (Odoo {version} accepts {fmt(req['py_min'])} to {fmt(req['py_max'])})" if pv
              else "environment is missing", again)
    if not cur:
        return
    uv = find_tool("uv")
    if uv:
        dry = out([uv, "pip", "install", "--dry-run", "--python", str(p.python), "-r",
                   str(p.odoo / "requirements.txt")], timeout=180) or ""
        n = re.search(r"(\d+) packages?", dry)
        job.check("Packages from requirements.txt", "no changes" in dry,
                  f"all {n.group(1) if n else ''} pinned packages installed at Odoo's versions".replace("  ", " ")
                  if "no changes" in dry else "some packages are missing or at another version", again)
        conflicts = out([uv, "pip", "check", "--python", str(p.python)], timeout=120)
        job.check("Package conflicts", conflicts is not None, "none" if conflicts is not None else "found", again)
    ver = out([str(p.python), str(p.odoo / "odoo-bin"), "--version"], timeout=120) or ""
    job.check("Odoo imports and runs", version in ver, ver or "odoo-bin --version failed", again)


def custom_module(version):
    """Name of one module in custom-addons, or None."""
    custom = Paths(version).custom
    if not custom.is_dir():
        return None
    for d in sorted(custom.iterdir()):
        if d.is_dir() and (d / "__manifest__.py").exists() and (d / "__init__.py").exists():
            return d.name
    return None


def verify_config(job, version):
    import configparser
    p = Paths(version)
    again = "Delete odoo.conf and click Install again."
    cfg = configparser.RawConfigParser()
    try:
        cfg.read(p.conf, encoding="utf-8")
        opts = dict(cfg.items("options"))
    except (configparser.Error, OSError) as e:
        job.check("odoo.conf", False, f"cannot be read: {e}", again)
        return
    paths = [x.strip() for x in opts.get("addons_path", "").split(",") if x.strip()]
    missing = [x for x in paths if not os.path.isdir(x)]
    in_path = os.path.normcase(str(p.custom)) in [os.path.normcase(x) for x in paths]
    job.check("odoo.conf", not missing and in_path,
              f"port {opts.get('http_port')}, database user {opts.get('db_user')}, {len(paths)} addons folders"
              if not missing and in_path else "addons_path is wrong: " + ", ".join(missing or ["custom-addons not listed"]),
              again)
    # Odoo 19+ drops an addons folder that holds no module; older versions only need the folder.
    strict_folder = int(version.split(".")[0]) >= 19
    if custom_module(version):
        job.check("custom-addons folder", True, str(p.custom))
    else:
        job.check("custom-addons folder", False if strict_folder else None,
                  "holds no module, so this Odoo version ignores the folder until one is added" if strict_folder
                  else "empty: create a module with New module",
                  "Click Install again to restore the example module.")


SMOKE_SCRIPT = r'''
import json
r = {}
Report = env['ir.actions.report']
try:
    r['pdf_state'] = (Report.get_pdf_engine_state('wkhtmltopdf') if hasattr(Report, 'get_pdf_engine_state')
                      else Report.get_wkhtmltopdf_state())
except Exception as e:
    r['pdf_state'] = 'error: %r' % e
try:
    ids = env['ir.model'].search([], limit=1).ids
    pdf = Report._render_qweb_pdf('base.report_ir_model_overview', ids)[0]
    r['pdf_ok'] = pdf[:4] == b'%PDF'
    r['pdf_size'] = len(pdf)
except Exception as e:
    r['pdf_ok'] = False
    r['pdf_error'] = repr(e)[:300]
try:
    import sass
    r['sass'] = 'right' in sass.compile(string='$d: right; a { float: $d; }')
except Exception as e:
    r['sass'] = False
r['modules'] = env['ir.module.module'].search_count([('state', '=', 'installed')])
r['custom_seen'] = env['ir.module.module'].search_count([('name', '=', '__PROBE__')])
print('DEVKIT_RESULT ' + json.dumps(r))
'''


def http_get(url, timeout=120):
    import urllib.request
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never route localhost via a proxy
    with opener.open(url, timeout=timeout) as r:
        return r.status, r.read()


def smoke_test(job, version):
    """Create a throwaway database, print a PDF, load the login page, then clean up."""
    p = Paths(version)
    db = "devkit_check_" + version.split(".")[0]
    port = VERSIONS[version]["port"] + 100
    env = odoo_env()
    base = [str(p.python), "odoo-bin", "-c", str(p.conf)]
    p.logs.mkdir(parents=True, exist_ok=True)
    probe = custom_module(version)
    if not psql_role(version, f'DROP DATABASE IF EXISTS "{db}"')[0]:
        job.check("Test run", False, "skipped: Odoo's database user cannot log in", PG_DOWN_HINT)
        return
    try:
        job.say("Creating a test database (about a minute)...")
        r = subprocess.run(base + ["-d", db, "-i", "base,web", "--stop-after-init", "--no-http"], cwd=str(p.odoo),
                           env=env, capture_output=True, text=True, timeout=1200, stdin=subprocess.DEVNULL,
                           creationflags=NO_WINDOW, encoding="utf-8", errors="replace")
        log = r.stdout + r.stderr
        p.check_log.write_text(log, encoding="utf-8")
        errors = [ln for ln in log.splitlines() if re.search(r" (ERROR|CRITICAL) ", ln)]
        skipped = [ln for ln in log.splitlines() if "invalid addons directory" in ln or "no such directory" in ln]
        ok = r.returncode == 0 and not errors
        if not job.check("Creates a database", ok,
                         "base and web installed, no errors in the log" if ok
                         else (errors or log.strip().splitlines() or ["failed"])[-1][-220:],
                         f"Full output: {p.check_log}"):
            return
        job.check("Addons folders accepted", not skipped,
                  "Odoo loaded every folder in addons_path" if not skipped
                  else skipped[0].split("odoo.tools.config: ")[-1][:200],
                  "Click Install again to restore the example module in custom-addons.")

        r = subprocess.run([str(p.python), "odoo-bin", "shell", "-c", str(p.conf), "-d", db, "--no-http"],
                           cwd=str(p.odoo), env=env, input=SMOKE_SCRIPT.replace("__PROBE__", probe or ""),
                           capture_output=True, text=True, timeout=600, creationflags=NO_WINDOW,
                           encoding="utf-8", errors="replace")
        with open(p.check_log, "a", encoding="utf-8") as f:
            f.write("\n===== shell =====\n" + r.stdout + r.stderr)
        m = re.search(r"DEVKIT_RESULT (\{.*\})", r.stdout)
        res = json.loads(m.group(1)) if m else {}
        if not res:
            job.check("Odoo shell", False, (r.stderr.strip().splitlines() or ["no output"])[-1][-220:],
                      f"Full output: {p.check_log}")
            return
        if probe:
            job.check("Your modules are visible to Odoo", bool(res.get("custom_seen")),
                      f"Odoo found {probe} from custom-addons" if res.get("custom_seen")
                      else f"Odoo did not find {probe} from custom-addons",
                      "Check addons_path in odoo.conf.")
        pdf_ok = res.get("pdf_state") == "ok" and res.get("pdf_ok")
        job.check("Prints a PDF report", bool(pdf_ok),
                  f"Odoo rendered a {res.get('pdf_size', 0) // 1024 or 1} KB PDF through wkhtmltopdf" if pdf_ok
                  else f"engine state: {res.get('pdf_state')}. {res.get('pdf_error', '')}".strip(),
                  "Click Install again so Odojo can set up wkhtmltopdf.")
        job.check("Compiles stylesheets", bool(res.get("sass")), "libsass works" if res.get("sass") else "libsass failed")

        rtlcss = find_tool("rtlcss")
        if rtlcss:
            try:
                rr = subprocess.run([rtlcss, "-c", str(p.odoo / "odoo/addons/base/data/rtlcss.json"), "-"],
                                    input="a{margin-left:1px}", capture_output=True, text=True, timeout=60,
                                    env=env, creationflags=NO_WINDOW)
                flipped = "margin-right" in rr.stdout
            except (OSError, subprocess.SubprocessError):
                flipped = False
            job.check("Right-to-left styles", flipped,
                      "rtlcss flipped a rule with Odoo's own settings" if flipped else "rtlcss did not run")
        elif want_rtl(version):
            job.check("Right-to-left styles", False, "rtlcss not found", "Click Install again with Arabic support ticked.")

        job.say("Starting Odoo on a test port and loading the login page...")
        with open(p.check_log, "ab") as lf:
            proc = spawn_odoo(version, ["-d", db, "--db-filter", f"^{db}$", "--http-port", str(port)], lf)
        try:
            for _ in range(180):
                if port_open(port) or proc.poll() is not None:
                    break
                time.sleep(0.5)
            if not port_open(port):
                job.check("Web server", False, "Odoo did not open its port", f"Full output: {p.check_log}")
                return
            status, body = http_get(f"http://127.0.0.1:{port}/web/login")
            css = re.search(r'href="(/web/assets/[^"]+\.css)"', body.decode("utf-8", "replace"))
            size = len(http_get(f"http://127.0.0.1:{port}{css.group(1)}")[1]) if css else 0
            good = status == 200 and b"login" in body.lower() and size > 20000
            job.check("Web server", good,
                      f"login page loads, {size // 1024} KB stylesheet compiled" if good
                      else f"login page status {status}, stylesheet {size} bytes", f"Full output: {p.check_log}")
        except Exception as e:  # network-level failure: report it as a failed check
            job.check("Web server", False, f"{type(e).__name__}: {e}", f"Full output: {p.check_log}")
        finally:
            kill_tree(proc.pid)
            for _ in range(20):
                if not port_open(port):
                    break
                time.sleep(0.5)
    finally:
        for _ in range(5):
            if psql_role(version, f'DROP DATABASE IF EXISTS "{db}"')[0]:
                break
            time.sleep(1)
        force_rmtree(p.data / "filestore" / db)


# ---------------------------------------------------------------- install steps

PG_DOWN_HINT = ("PostgreSQL is installed but stopped. Windows: open Services and start the postgresql service. "
                "Linux: run  sudo systemctl start postgresql  (or: sudo service postgresql start).")


def psql_admin(sql, port=None):
    """Run SQL as a role that may create other roles. Returns (ok, output)."""
    psql = find_tool("psql")
    if not psql:
        raise StepError("psql was not found.", "Run Install again so Odojo can set up PostgreSQL.")
    env = dict(os.environ, PGCONNECT_TIMEOUT="10")
    cmd = [psql, "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-tAc", sql]
    if IS_WIN:
        env["PGPASSWORD"] = load_settings()["pg_password"]
        cmd[1:1] = ["-h", "localhost", "-p", str(port or pg_port()), "-U", "postgres", "-w"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, env=env,
                           stdin=subprocess.DEVNULL, creationflags=NO_WINDOW,
                           encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return r.returncode == 0, (r.stdout if r.returncode == 0 else r.stderr).strip()


def step_system(version, rtl):
    def fn(job):
        if IS_WIN:
            win_system_tools(job, version, rtl)
        else:
            linux_system_tools(job, rtl)
        invalidate_tools()
        verify_system(job, version, rtl)
    return fn


def step_database(version):
    def fn(job):
        port = pg_port(version)
        ok, res = psql_admin("SHOW server_version_num", port)
        if not ok:
            job.say(res)
            if "password" in res.lower():
                raise StepError("PostgreSQL rejected the password for its 'postgres' user.",
                                "PostgreSQL was installed before Odojo with its own password. "
                                "Enter that password in Settings, then click Install again.")
            raise StepError("Could not connect to PostgreSQL.", PG_DOWN_HINT)
        role = db_user(version)
        ok, res = psql_admin(f"SELECT 1 FROM pg_roles WHERE rolname = '{role}'", port)
        # ALTER also repairs a user whose password or rights were changed.
        verb = "ALTER" if ok and res == "1" else "CREATE"
        ok, res = psql_admin(f"{verb} ROLE {role} LOGIN CREATEDB PASSWORD 'odoo'", port)
        if not ok:
            job.say(res)
            raise StepError(f"Could not set up the database user {role}.")
        job.say(f"Database user {role} is ready on port {port} (password: odoo)")
        verify_database(job, version)
    return fn


def force_rmtree(path):
    def onerror(func, p, _exc):
        # Git marks pack files read-only on Windows.
        os.chmod(p, stat.S_IWRITE)
        func(p)
    if Path(path).exists():
        shutil.rmtree(path, onerror=onerror)


def step_source(version):
    def fn(job):
        p = Paths(version)
        complete = p.odoo / ".devkit-clone-ok"
        if complete.exists() and (p.odoo / "odoo-bin").exists():
            job.say("Odoo source: already downloaded")
        else:
            # No marker means an earlier download was interrupted: start clean.
            force_rmtree(p.odoo)
            p.root.mkdir(parents=True, exist_ok=True)
            job.say("Downloading Odoo. This is the slowest step.")
            env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
            run(job, [find_tool("git"), "-c", "core.longpaths=true", "clone", "--progress", "--depth", "1",
                      "--branch", version, "--single-branch", ODOO_REPO, p.odoo], env=env,
                hint="Check your internet connection, then click Install again. The download restarts cleanly.")
            complete.write_text("ok", encoding="utf-8")
        verify_source(job, version)
    return fn


def step_python(version):
    def fn(job):
        p = Paths(version)
        uv = find_tool("uv")
        if not uv:
            raise StepError("uv was not found.", "Close Odojo and start it again with the start script.")
        hint = "Check your internet connection, then click Install again."
        if not p.python.exists():
            force_rmtree(p.venv)
            run(job, [uv, "venv", "--python", VERSIONS[version]["python"],
                      "--python-preference", "only-managed", "--seed", p.venv], hint=hint)
        run(job, [uv, "pip", "install", "--python", p.python, "-r", p.odoo / "requirements.txt"], hint=hint)
        # Odoo 17 imports pkg_resources, which newer setuptools no longer ships.
        run(job, [uv, "pip", "install", "--python", p.python, "setuptools<81"], hint=hint)
        # watchdog powers Odoo's auto-reload in --dev mode.
        run(job, [uv, "pip", "install", "--python", p.python, "watchdog"], check=False)
        verify_python(job, version)
    return fn


def conf_text(version):
    p = Paths(version)
    lines = [
        "[options]",
        "; Written by Odojo. Safe to edit.",
        f"addons_path = {p.odoo / 'addons'},{p.custom}",
        f"data_dir = {p.data}",
        f"http_port = {VERSIONS[version]['port']}",
        "db_host = localhost",
        f"db_port = {pg_port()}",
        f"db_user = {db_user(version)}",
        "db_password = odoo",
        "; Master password asked by the database manager screen. Development only.",
        "admin_passwd = admin",
    ]
    if pg_bin_dir():
        lines.append(f"pg_path = {pg_bin_dir()}")
    return "\n".join(lines) + "\n"


def vscode_files(version):
    p = Paths(version)
    interp = "${workspaceFolder}/venv/" + ("Scripts/python.exe" if IS_WIN else "bin/python")
    launch = {
        "name": f"Odoo {version}", "type": "debugpy", "request": "launch",
        "program": "${workspaceFolder}/odoo/odoo-bin",
        "args": ["-c", "${workspaceFolder}/odoo.conf", "--dev=xml,reload"],
        "console": "integratedTerminal", "justMyCode": False,
    }
    if IS_WIN:
        extra = [d for d in (pg_bin_dir(), os.path.expandvars(WIN_DIRS["wkhtmltopdf"][0])) if d]
        launch["env"] = {"PATH": ";".join(extra + ["${env:PATH}"])}
    settings = {"python.defaultInterpreterPath": interp,
                "python.analysis.extraPaths": ["${workspaceFolder}/odoo"]}
    vs = p.root / ".vscode"
    vs.mkdir(exist_ok=True)
    if not (vs / "launch.json").exists():
        (vs / "launch.json").write_text(
            json.dumps({"version": "0.2.0", "configurations": [launch]}, indent=2), encoding="utf-8")
    if not (vs / "settings.json").exists():
        (vs / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")


EXAMPLE_MANIFEST = '''{
    "name": "Odojo Hello (example)",
    "summary": "Smallest possible Odoo module. Copy it, or delete it once you have your own.",
    "version": "1.0",
    "license": "LGPL-3",
    "depends": ["base"],
    "data": [],
    "installable": True,
}
'''


def seed_example_module(version):
    """Odoo 19+ ignores an addons folder with no module in it, so keep one there."""
    custom = Paths(version).custom
    if custom_module(version):
        return False
    mod = custom / "devkit_hello"
    mod.mkdir(exist_ok=True)
    (mod / "__manifest__.py").write_text(EXAMPLE_MANIFEST, encoding="utf-8")
    (mod / "__init__.py").write_text("# Import your models package here, for example: from . import models\n",
                                     encoding="utf-8")
    return True


def step_config(version, rtl):
    def fn(job):
        p = Paths(version)
        for d in (p.custom, p.data, p.logs):
            d.mkdir(parents=True, exist_ok=True)
        if p.conf.exists():
            job.say("odoo.conf: kept your existing file")
        else:
            p.conf.write_text(conf_text(version), encoding="utf-8")
            job.say(f"Wrote {p.conf}")
        if seed_example_module(version):
            job.say("Added the example module devkit_hello to custom-addons")
        vscode_files(version)
        verify_config(job, version)
        p.marker.write_text(json.dumps({"version": version, "rtl": bool(rtl),
                                        "installed_at": time.strftime("%Y-%m-%d %H:%M")}), encoding="utf-8")
        job.say(f"Your modules go in: {p.custom}")
    return fn


def step_smoke(version):
    return lambda job: smoke_test(job, version)


def install(version, rtl=True):
    require_version(version)
    if not SUPPORTED:
        raise StepError("Installing works on Windows and on Debian/Ubuntu Linux.")
    workspace = Path(load_settings()["workspace"])
    try:
        workspace.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise StepError(f"Odojo cannot write to {workspace}.", "Choose another workspace folder in Settings.")
    return start_job("install", version, [
        ("system", "System tools", step_system(version, rtl)),
        ("database", "Database user", step_database(version)),
        ("source", "Odoo source code", step_source(version)),
        ("python", "Python environment and packages", step_python(version)),
        ("config", "Configuration and custom-addons folder", step_config(version, rtl)),
        ("test", "Test run: database, PDF report, login page", step_smoke(version)),
    ])


def run_checks(version):
    """Re-verify an installed version without changing it."""
    require_installed(version)
    rtl = want_rtl(version)
    return start_job("check", version, [
        ("system", "System tools", lambda job: verify_system(job, version, rtl)),
        ("database", "Database user", lambda job: verify_database(job, version)),
        ("source", "Odoo source code", lambda job: verify_source(job, version)),
        ("python", "Python environment and packages", lambda job: verify_python(job, version)),
        ("config", "Configuration and custom-addons folder", lambda job: verify_config(job, version)),
        ("test", "Test run: database, PDF report, login page", step_smoke(version)),
    ], strict=False)


def update(version):
    require_installed(version)
    p = Paths(version)
    if is_running(version):
        raise StepError(f"Stop Odoo {version} before updating it.")

    def pull(job):
        git = find_tool("git")
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        dirty = out([git, "-C", str(p.odoo), "status", "--porcelain", "--untracked-files=no"], timeout=120)
        if dirty:
            files = ", ".join(ln.split(maxsplit=1)[-1] for ln in dirty.splitlines()[:5])
            raise StepError("Files inside the odoo folder were edited, so Odojo will not overwrite them.",
                            f"Edited: {files}\nUndo those edits (git checkout -- <file>), then update again. "
                            "Your own code belongs in custom-addons.")
        before = out([git, "-C", str(p.odoo), "rev-parse", "--short", "HEAD"]) or "?"
        # A shallow clone cannot fast-forward: fetch the new tip and move to it.
        run(job, [git, "-C", p.odoo, "fetch", "--depth", "1", "--progress", "origin", version], env=env,
            hint="Check your internet connection, then update again.")
        run(job, [git, "-C", p.odoo, "reset", "--hard", "FETCH_HEAD"], env=env)
        run(job, [git, "-C", p.odoo, "gc", "--prune=now", "--quiet"], env=env, check=False)
        after = out([git, "-C", str(p.odoo), "rev-parse", "--short", "HEAD"]) or "?"
        job.say(f"Source is current ({before})" if before == after else f"Source moved from {before} to {after}")
        verify_source(job, version)

    def recheck(job):
        verify_system(job, version, want_rtl(version))
        verify_database(job, version)
        verify_config(job, version)

    return start_job("update", version, [
        ("source", "Get the latest fixes for this version", pull),
        ("python", "Python packages", step_python(version)),
        ("checks", "System tools, database user and configuration", recheck),
        ("test", "Test run: database, PDF report, login page", step_smoke(version)),
    ])


def remove(version):
    require_version(version)
    p = Paths(version)
    if is_running(version):
        raise StepError(f"Stop Odoo {version} before removing it.")

    def wipe(job):
        for target in (p.odoo, p.venv):
            job.say(f"Deleting {target}")
            force_rmtree(target)
        p.marker.unlink(missing_ok=True)
        p.checks.unlink(missing_ok=True)
        job.say(f"Kept: {p.custom}, odoo.conf and your databases.")

    return start_job("remove", version, [("remove", "Delete source and Python environment", wipe)])


# ---------------------------------------------------------------- run / stop

def require_version(version):
    if version not in VERSIONS:
        raise StepError(f"Unknown Odoo version: {version}")


def require_installed(version):
    require_version(version)
    if not Paths(version).marker.exists():
        raise StepError(f"Odoo {version} is not installed yet.")


def is_running(version):
    return port_open(VERSIONS[version]["port"])


def read_pid(version):
    try:
        return int(Paths(version).pid.read_text().strip())
    except (OSError, ValueError):
        return None


def tail(path, lines=200):
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 60000))
            return f.read().decode("utf-8", errors="replace").splitlines()[-lines:]
    except OSError:
        return []


def odoo_env():
    """Environment for Odoo: PostgreSQL tools and wkhtmltopdf on PATH."""
    refresh_path()
    env = dict(os.environ)
    extra = [d for d in (pg_bin_dir(), os.path.expandvars(WIN_DIRS["wkhtmltopdf"][0]) if IS_WIN else None) if d]
    env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
    return env


def spawn_odoo(version, args, log):
    p = Paths(version)
    kwargs = {"creationflags": 0x00000200 | NO_WINDOW} if IS_WIN else {"start_new_session": True}
    return subprocess.Popen([str(p.python), "odoo-bin", "-c", str(p.conf)] + args, cwd=str(p.odoo),
                            env=odoo_env(), stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kwargs)


def kill_tree(pid, wait_port=None):
    if IS_WIN:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
        return
    try:
        os.killpg(pid, signal.SIGTERM)
        for _ in range(20):
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                return
            if wait_port and not port_open(wait_port):
                return
            time.sleep(0.5)
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def start(version):
    require_installed(version)
    p = Paths(version)
    port = VERSIONS[version]["port"]
    if port_open(port):
        raise StepError(f"Port {port} is already in use.",
                        f"Odoo {version} may already be running. Open http://localhost:{port}")
    if not port_open(pg_port(version)):
        raise StepError("PostgreSQL is not running, so Odoo cannot open its databases.", PG_DOWN_HINT)
    p.logs.mkdir(parents=True, exist_ok=True)
    with open(p.log, "ab") as log:
        log.write(f"\n===== started by Odojo {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n".encode())
        log.flush()
        proc = spawn_odoo(version, [], log)
    p.pid.write_text(str(proc.pid))
    for _ in range(90):
        if port_open(port):
            return
        if proc.poll() is not None:
            p.pid.unlink(missing_ok=True)
            last = "\n".join(tail(p.log, 12))
            raise StepError(f"Odoo {version} stopped right after starting.", "Last log lines:\n" + last)
        time.sleep(0.5)
    raise StepError(f"Odoo {version} is taking long to start.", "Open Logs to see what it is doing.")


def stop(version):
    require_version(version)
    p = Paths(version)
    pid = read_pid(version)
    if not pid:
        raise StepError(f"Odoo {version} was not started by Odojo.",
                        "Stop it where you started it (terminal or VS Code).")
    kill_tree(pid, wait_port=VERSIONS[version]["port"])
    p.pid.unlink(missing_ok=True)


# ---------------------------------------------------------------- uninstall

OWN_PG_SERVICE = "postgresql-devkit-16"

REMOVE_PG_PS1 = r'''# Written by Odojo: removes only Odojo's own PostgreSQL 16 (service postgresql-devkit-16).
$dir = Join-Path $env:ProgramFiles "PostgreSQL\16"
$un = Join-Path $dir "uninstall-postgresql.exe"
if (Test-Path $un) { Start-Process $un -ArgumentList "--mode", "unattended" -Wait }
for ($i = 0; $i -lt 90 -and ((Get-Service "postgresql-devkit-16" -ErrorAction SilentlyContinue) -or (Test-Path $un)); $i++) { Start-Sleep 2 }
if (Get-Service "postgresql-devkit-16" -ErrorAction SilentlyContinue) { Stop-Service "postgresql-devkit-16" -Force -ErrorAction SilentlyContinue; sc.exe delete "postgresql-devkit-16" | Out-Null }
for ($i = 0; $i -lt 10 -and (Test-Path $dir); $i++) { Remove-Item -Recurse -Force $dir -ErrorAction SilentlyContinue; Start-Sleep 2 }
'''


def own_pg_installed():
    """True only for the PostgreSQL that Odojo itself installed on Windows."""
    if not IS_WIN or int(load_settings().get("pg_port", 5432)) != OWN_PG_PORT:
        return False
    r = subprocess.run(["sc", "query", OWN_PG_SERVICE], capture_output=True, creationflags=NO_WINDOW)
    return r.returncode == 0


def uninstall_plan():
    """What Uninstall deletes and what it leaves, for the confirmation screen."""
    ws = Path(load_settings()["workspace"])
    delete = [f"{ws}  (every Odoo version, their Python environments, odoo.conf files and custom-addons)",
              f"{APP_HOME}  (Odojo settings)"]
    if own_pg_installed():
        delete.append(f"Odojo's own PostgreSQL 16 (service {OWN_PG_SERVICE}, port {OWN_PG_PORT}) with all its databases")
    else:
        delete.append("The database users odoo17 to odoo20, where they own no database")
    keep = ["Git, wkhtmltopdf, Node.js, rtlcss, uv and VS Code", "Any PostgreSQL that was on this computer before Odojo",
            "The Odojo program folder itself"]
    return delete, keep


def uninstall_all(say):
    """Remove everything Odojo installed. Returns the list of things that could not be removed."""
    left = []
    ws = Path(load_settings()["workspace"])
    for v in VERSIONS:
        pid = read_pid(v)
        if pid:
            say(f"Stopping Odoo {v}")
            kill_tree(pid, wait_port=VERSIONS[v]["port"])
    if own_pg_installed():
        say("Removing Odojo's PostgreSQL 16. Windows asks for permission: click Yes.")
        APP_HOME.mkdir(parents=True, exist_ok=True)
        script = APP_HOME / "remove-postgres.ps1"
        script.write_text(REMOVE_PG_PS1, encoding="utf-8")
        inner = f'-NoProfile -ExecutionPolicy Bypass -File "{script}"'.replace("'", "''")
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList '{inner}'"],
                       capture_output=True, creationflags=NO_WINDOW)
        pg_dir = Path(os.path.expandvars(r"%ProgramFiles%\PostgreSQL\16"))
        if port_open(OWN_PG_PORT) or own_pg_installed():
            left.append(f"PostgreSQL 16 service {OWN_PG_SERVICE} is still there (was the Windows prompt declined?)")
        elif pg_dir.exists():
            left.append(f"Folder {pg_dir} could not be deleted")
        else:
            say("PostgreSQL 16 removed")
    elif find_tool("psql") and port_open(pg_port()):
        for v in VERSIONS:
            role = db_user(v)
            ok, res = psql_admin(f"SELECT count(*) FROM pg_database d JOIN pg_roles r ON r.oid = d.datdba "
                                 f"WHERE r.rolname = '{role}'")
            if ok and res == "0":
                if psql_admin(f"DROP ROLE IF EXISTS {role}")[0]:
                    say(f"Database user {role} removed")
            elif ok:
                left.append(f"Database user {role} still owns {res} database(s): kept, with its databases")
    elif find_tool("psql"):
        left.append("PostgreSQL is stopped, so the database users odoo17 to odoo20 were left in place")
    if ws.exists():
        say(f"Deleting {ws} (this can take a few minutes)")
        try:
            force_rmtree(ws)
        except OSError as err:
            left.append(f"{ws} could not be fully deleted: {err}")
    if not ws.exists():
        say(f"{ws} deleted")
    try:
        force_rmtree(APP_HOME)
        say(f"{APP_HOME} deleted")
    except OSError as err:
        left.append(f"{APP_HOME} could not be deleted: {err}")
    invalidate_tools()
    return left


# ---------------------------------------------------------------- developer helpers

def open_path(path):
    path = str(path)
    if IS_WIN:
        os.startfile(path)  # noqa: S606 - opens Explorer
    else:
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.Popen([opener, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def open_target(version, target):
    require_installed(version)
    p = Paths(version)
    if target == "addons":
        open_path(p.custom)
    elif target == "root":
        open_path(p.root)
    elif target == "code":
        code = find_tool("code")
        if not code:
            raise StepError("VS Code was not found.", "Install VS Code, then reopen Odojo.")
        subprocess.Popen([code, str(p.root)], creationflags=NO_WINDOW,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        raise StepError("Unknown target.")


def scaffold(version, name, reveal=True):
    require_installed(version)
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,40}", name or ""):
        raise StepError("Use a lowercase technical name, for example: library_books",
                        "Letters, digits and underscores only. It must start with a letter.")
    p = Paths(version)
    dest = p.custom / name
    if dest.exists():
        raise StepError(f"A module named {name} already exists in custom-addons.")
    r = subprocess.run([str(p.python), "odoo-bin", "scaffold", name, str(p.custom)], cwd=str(p.odoo),
                       capture_output=True, text=True, timeout=120, creationflags=NO_WINDOW)
    if r.returncode != 0 or not dest.exists():
        raise StepError("Odoo could not create the module.", (r.stderr or r.stdout)[-600:])
    if reveal:
        open_path(dest)
    return str(dest)


# ---------------------------------------------------------------- state for the UI

def version_state(version):
    info = VERSIONS[version]
    p = Paths(version)
    installed = p.marker.exists()
    checks = None
    try:
        data = json.loads(p.checks.read_text(encoding="utf-8"))
        items = data["items"]
        checks = {"at": data["at"], "items": items,
                  "passed": sum(1 for c in items if c["ok"] is True),
                  "failed": sum(1 for c in items if c["ok"] is False),
                  "notes": sum(1 for c in items if c["ok"] is None)}
    except (OSError, ValueError, KeyError):
        pass
    return {
        "version": version, "tag": info["tag"], "python": info["python"], "pg_min": info["pg_min"],
        "port": info["port"], "installed": installed,
        "running": installed and is_running(version),
        "managed": bool(read_pid(version)),
        "root": str(p.root), "custom": str(p.custom), "db_user": db_user(version), "checks": checks,
    }


def write_report():
    """One text file with everything a mentor needs to diagnose this machine. No passwords."""
    import platform
    ws = Path(load_settings()["workspace"])
    mark = {True: "PASS", False: "FAIL", None: "NOTE"}
    lines = ["Odojo report", time.strftime("%Y-%m-%d %H:%M:%S"),
             f"OS: {platform.platform()} ({platform.machine()})", f"Odojo Python: {sys.version.split()[0]}",
             f"Workspace: {ws}", "", "Tools:"]
    for t in check_tools(force=True):
        lines.append(f"  {'ok     ' if t['ok'] else 'MISSING'} {t['name']} {t['version']} {t['note']}".rstrip())
    for v in VERSIONS:
        st = version_state(v)
        lines += ["", f"Odoo {v}: installed={st['installed']} running={st['running']}"]
        if st["checks"]:
            lines.append(f"  health check {st['checks']['at']}")
            lines += [f"  {mark[c['ok']]} {c['name']}: {c['detail']}" for c in st["checks"]["items"]]
    if JOB:
        j = JOB.snapshot()
        lines += ["", f"Last task: {j['kind']} {j['version']} -> {j['status']}", f"  error: {j['error']}",
                  f"  hint: {j['hint']}"]
        lines += [f"  step {s['status']}: {s['title']}" for s in j["steps"]]
        lines += ["", "Task log:"] + list(JOB.log)
        p = Paths(JOB.version)
        for name, f, n in (("check.log", p.check_log, 60), ("odoo.log", p.log, 40)):
            if f.exists():
                lines += ["", f"Last lines of {name} ({JOB.version}):"] + tail(f, n)
    try:
        ws.mkdir(parents=True, exist_ok=True)
        target = ws / "devkit-report.txt"
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        APP_HOME.mkdir(parents=True, exist_ok=True)
        target = APP_HOME / "devkit-report.txt"
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(target)


def state():
    settings = load_settings()
    return {
        "app": APP_NAME, "author": AUTHOR, "lang": settings.get("lang", "en"),
        "platform": "Windows" if IS_WIN else ("Linux" if IS_LINUX else sys.platform),
        "supported": SUPPORTED,
        "workspace": settings["workspace"],
        "tools": check_tools(),
        "versions": [version_state(v) for v in VERSIONS],
        "job": JOB.snapshot() if JOB else None,
    }
