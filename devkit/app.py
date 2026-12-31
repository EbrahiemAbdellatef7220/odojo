"""Odojo: local window (served on 127.0.0.1) on top of engine.py."""
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).parent))
import engine  # noqa: E402
from engine import StepError  # noqa: E402

HERE = Path(__file__).parent
PORT = 8765
TOKEN = secrets.token_urlsafe(24)
DEMO = "--demo" in sys.argv
IDLE_QUIT = 150  # seconds without a poll; browsers slow a hidden window's timers to one per minute
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}


def demo_state():
    """Canned state so the window can be previewed without installing anything."""
    real = engine.state()
    for t in real["tools"]:
        t.update(ok=t["id"] != "code", version={"git": "2.47.1", "postgres": "16.6", "wkhtmltopdf": "0.12.6",
                                                 "rtlcss": "4.3.0", "python": "via uv"}.get(t["id"], ""),
                 note="")
    ws = "C:\\odoo-dev" if engine.IS_WIN else "/home/dev/odoo-dev"
    sep = "\\" if engine.IS_WIN else "/"
    for v in real["versions"]:
        v.update(installed=v["version"] in ("19.0", "18.0"), running=v["version"] == "18.0",
                 managed=v["version"] == "18.0", root=ws + sep + v["version"],
                 custom=ws + sep + v["version"] + sep + "custom-addons")
        if v["installed"]:
            items = [{"name": n, "ok": True, "detail": d} for n, d in (
                ("Git", "2.47.1"), ("PostgreSQL server", "client 16.6, answering on port 5432"),
                ("wkhtmltopdf", "0.12.6 (Odoo needs 0.12.2 or newer)"),
                ("wkhtmltopdf makes a PDF", "converted a test page"), ("rtlcss (Arabic layout)", "4.3.0"),
                ("Database login", v["db_user"] + " logs in over localhost"),
                ("PostgreSQL version", "16 (Odoo %s needs %s or newer)" % (v["version"], v["pg_min"])),
                ("Can create databases", "yes"),
                ("Odoo source", "branch %s; it declares Python 3.10 to 3.14 and PostgreSQL %s+" % (v["version"], v["pg_min"])),
                ("Python", "3.12.13 (Odoo %s accepts 3.10 to 3.14)" % v["version"]),
                ("Packages from requirements.txt", "all 104 pinned packages installed at Odoo's versions"),
                ("Package conflicts", "none"), ("Odoo imports and runs", "Odoo Server " + v["version"]),
                ("odoo.conf", "port %s, database user %s, 2 addons folders" % (v["port"], v["db_user"])),
                ("custom-addons folder", v["custom"]),
                ("Creates a database", "base and web installed, no errors in the log"),
                ("Addons folders accepted", "Odoo loaded every folder in addons_path"),
                ("Your modules are visible to Odoo", "Odoo found devkit_hello from custom-addons"),
                ("Prints a PDF report", "Odoo rendered a 14 KB PDF through wkhtmltopdf"),
                ("Compiles stylesheets", "libsass works"),
                ("Right-to-left styles", "rtlcss flipped a rule with Odoo's own settings"),
                ("Web server", "login page loads, 412 KB stylesheet compiled"))]
            v["checks"] = {"at": "31 Dec 2026, 14:50", "items": items, "passed": len(items), "failed": 0, "notes": 0}
    real.update(workspace=ws, supported=True, demo=True, job={
        "seq": 1, "kind": "install", "version": "20.0", "status": "running", "error": "", "hint": "",
        "steps": [{"id": "system", "title": "System tools", "status": "done"},
                  {"id": "database", "title": "Database user", "status": "done"},
                  {"id": "source", "title": "Odoo source code", "status": "running"},
                  {"id": "python", "title": "Python environment and packages", "status": "pending"},
                  {"id": "config", "title": "Configuration and custom-addons folder", "status": "pending"},
                  {"id": "test", "title": "Test run: database, PDF report, login page", "status": "pending"}],
        "log": ["== Database user", "Database user odoo20 is ready (password: odoo)",
                "  [PASS] Database login: odoo20 logs in over localhost",
                "  [PASS] PostgreSQL version: 16 (Odoo 20.0 needs 16 or newer)",
                "  [PASS] Can create databases: yes",
                "== Odoo source code", "Downloading Odoo. This is the slowest step.",
                "$ git clone --depth 1 --branch 20.0 https://github.com/odoo/odoo.git",
                "Receiving objects:  61% (29914/49039), 412.50 MiB | 6.10 MiB/s"],
    })
    return real


class Handler(BaseHTTPRequestHandler):
    last_seen = time.time()

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, payload, code=200):
        self._send(code, json.dumps(payload))

    def _guard(self, need_token):
        # Host check blocks DNS rebinding; the token blocks other local pages from calling the API.
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            self._json({"error": "Bad host"}, 403)
            return False
        if need_token and self.headers.get("X-DevKit-Token") != TOKEN:
            self._json({"error": "Reload the Odojo window."}, 403)
            return False
        return True

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/":
            if self._guard(False):
                html = (HERE / "ui.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
                self._send(200, html, "text/html")
        elif url.path == "/guide":
            if self._guard(False):
                ar = parse_qs(url.query).get("lang", [""])[0] == "ar"
                self._send(200, (HERE / ("guide-ar.html" if ar else "guide.html")).read_bytes(), "text/html")
        elif url.path == "/icon.svg":
            self._send(200, (HERE / "icon.svg").read_bytes(), "image/svg+xml")
        elif url.path == "/api/state":
            if self._guard(True):
                Handler.last_seen = time.time()
                self._json(demo_state() if DEMO else engine.state())
        elif url.path == "/api/log":
            if self._guard(True):
                version = parse_qs(url.query).get("version", [""])[0]
                if version not in engine.VERSIONS:
                    return self._json({"error": "Unknown version"}, 400)
                self._json({"lines": engine.tail(engine.Paths(version).log, 300)})
        else:
            self._send(404, "Not found", "text/plain")

    def do_POST(self):
        if urlparse(self.path).path == "/api/bye":
            # Sent by the window as it closes (a beacon cannot set headers, so the token is the body).
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
            if self.headers.get("Host") in ALLOWED_HOSTS and body == TOKEN:
                Handler.last_seen = time.time() - (IDLE_QUIT - 8)  # 8 s grace covers a page reload
            return self._json({"ok": True})
        if not self._guard(True):
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            result = self._route(urlparse(self.path).path, body)
            self._json({"ok": True, **(result or {})})
        except StepError as e:
            self._json({"error": str(e), "hint": e.hint}, 400)
        except Exception as e:  # keep the window alive on unexpected errors
            self._json({"error": f"{type(e).__name__}: {e}", "hint": ""}, 500)

    def _route(self, path, body):
        version = body.get("version", "")
        if path == "/api/quit":
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return None
        if path == "/api/settings" and set(body) == {"lang"}:
            engine.save_settings({"lang": "ar" if body["lang"] == "ar" else "en"})
            return None
        if DEMO:
            raise StepError("Demo mode: nothing is installed or started.", "Start Odojo without --demo.")
        if path == "/api/install":
            engine.install(version, rtl=bool(body.get("rtl", True)))
        elif path == "/api/update":
            engine.update(version)
        elif path == "/api/check":
            engine.run_checks(version)
        elif path == "/api/remove":
            engine.remove(version)
        elif path == "/api/start":
            engine.start(version)
        elif path == "/api/stop":
            engine.stop(version)
        elif path == "/api/open":
            if body.get("target") == "odoo":
                engine.require_installed(version)
                # Default browser, so Odoo opens where the developer has their tools and logins.
                webbrowser.open(f"http://localhost:{engine.VERSIONS[version]['port']}")
            else:
                engine.open_target(version, body.get("target", ""))
        elif path == "/api/scaffold":
            return {"path": engine.scaffold(version, body.get("name", ""))}
        elif path == "/api/report":
            report = engine.write_report()
            engine.open_path(Path(report).parent)
            return {"path": report}
        elif path == "/api/recheck":
            engine.check_tools(force=True)
        elif path == "/api/settings":
            changes = {}
            if body.get("workspace"):
                ws = Path(body["workspace"]).expanduser()
                if not ws.is_absolute():
                    raise StepError("Use a full path, for example C:\\odoo-dev or /home/you/odoo-dev")
                try:
                    ws.mkdir(parents=True, exist_ok=True)
                except OSError as e:
                    raise StepError(f"Could not create that folder: {e}")
                changes["workspace"] = str(ws)
            if body.get("pg_password"):
                changes["pg_password"] = body["pg_password"]
            engine.save_settings(changes)
        else:
            raise StepError("Unknown action.")
        return None


def open_window(url):
    """Open as a chrome-less app window when Edge/Chrome exists, else the default browser."""
    if engine.IS_WIN:
        roots = [os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        cands = [os.path.join(r, sub) for r in roots if r for sub in
                 (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe")]
    elif sys.platform == "darwin":
        cands = [f"/Applications/{app}.app/Contents/MacOS/{app}" for app in
                 ("Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium")]
    else:
        cands = [shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")]
    for exe in cands:
        if exe and os.path.exists(exe):
            try:
                subprocess.Popen([exe, f"--app={url}", "--window-size=1200,820"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            except OSError:
                continue
    webbrowser.open(url)


def arg_value(flag):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv and sys.argv.index(flag) + 1 < len(sys.argv) else None


def run_cli(kind, versions):
    """Headless mode: run install or checks in the console and write the report. For testing and mentors."""
    import shutil as sh
    try:
        sys.stdout.reconfigure(errors="replace")
    except AttributeError:
        pass
    report_dir = arg_value("--report-dir")
    live = open(Path(report_dir) / "devkit-test.log", "a", encoding="utf-8") if report_dir else None

    progress = re.compile(r"(Counting|Compressing|Receiving|Resolving|Updating)[^:]*:\s+\d+%")

    def emit(line):
        print(line, flush=True)
        # Keep download percentages out of the file, except each final "done" line.
        if live and not (progress.search(line) and "done" not in line):
            live.write(line + "\n")
            live.flush()

    def exercise(version):
        """Start, stop and scaffold: the buttons a junior clicks after installing."""
        port = engine.VERSIONS[version]["port"]
        try:
            engine.start(version)
            status = engine.http_get(f"http://127.0.0.1:{port}/web/database/selector")[0]
            emit(f"  [{'PASS' if status == 200 else 'FAIL'}] Start: Odoo answers on port {port} (HTTP {status})")
            engine.stop(version)
            for _ in range(40):
                if not engine.port_open(port):
                    break
                time.sleep(0.5)
            stopped = not engine.port_open(port)
            emit(f"  [{'PASS' if stopped else 'FAIL'}] Stop: port {port} is {'free again' if stopped else 'still in use'}")
            dest = Path(engine.scaffold(version, "devkit_scaffold_test", reveal=False))
            made = (dest / "__manifest__.py").exists() and (dest / "models").is_dir()
            emit(f"  [{'PASS' if made else 'FAIL'}] New module: Odoo scaffolded {dest}")
            engine.force_rmtree(dest)
            return status == 200 and stopped and made
        except StepError as e:
            emit(f"  [FAIL] {e} | {e.hint}")
            return False

    failed = False
    tries = 0
    queue = list(versions)
    while queue:
        version = queue.pop(0)
        emit(f"##### {kind} Odoo {version} #####")
        try:
            job = (engine.install(version, rtl="--no-rtl" not in sys.argv) if kind == "install"
                   else engine.run_checks(version))
        except StepError as e:
            emit(f"FAILED: {e} | {e.hint}")
            failed = True
            break
        seen = 0
        while True:
            running = job.status == "running"
            log = list(job.log)
            for line in log[seen:]:
                emit(line)
            # A progress line that is still being overwritten is printed once it settles.
            seen = len(log) - (1 if running and job._transient else 0)
            if not running:
                break
            time.sleep(1)
        passed = sum(1 for c in job.checks if c["ok"] is True)
        bad = [c for c in job.checks if c["ok"] is False]
        emit(f"##### Odoo {version}: {job.status.upper()} - {passed} checks passed, {len(bad)} failed #####")
        if job.status != "done":
            emit(f"ERROR: {job.error}")
            emit(f"HINT: {job.hint}")
            if "rejected the password" in job.error and sys.stdin and sys.stdin.isatty() and tries < 3:
                # Typed locally in this console; never printed or logged.
                import getpass
                pw = getpass.getpass("Type the PostgreSQL password for user 'postgres' (hidden), then press Enter: ")
                if pw:
                    engine.save_settings({"pg_password": pw})
                    tries += 1
                    queue.insert(0, version)
                    continue
            failed = True
            break
        if "--exercise" in sys.argv and not exercise(version):
            failed = True
            break
    report = engine.write_report()
    if report_dir:
        sh.copyfile(report, Path(report_dir) / "devkit-report.txt")
    emit(f"Report: {report}")
    emit("RESULT: " + ("FAILED" if failed else "ALL PASSED"))
    return 1 if failed else 0


def run_uninstall():
    """Console uninstall: shows exactly what goes, asks for a typed confirmation, reports what is left."""
    delete, keep = engine.uninstall_plan()
    print("Odojo uninstall\n\nThis PERMANENTLY deletes:")
    for line in delete:
        print("  - " + line)
    print("\nThis is kept:")
    for line in keep:
        print("  - " + line)
    print("\nModules you wrote in custom-addons are deleted too. Copy them elsewhere first if you need them.")
    if "--yes" not in sys.argv and input("\nType DELETE and press Enter to continue: ").strip() != "DELETE":
        print("Nothing was deleted.")
        return 0
    left = engine.uninstall_all(lambda line: print(line, flush=True))
    if left:
        print("\nNot removed:")
        for line in left:
            print("  - " + line)
        return 1
    print("\nDone. Everything Odojo installed is gone.")
    return 0


def watchdog(server):
    """Quit when the window is gone: it says bye on close, and a long silence covers a crash."""
    Handler.last_seen = time.time() + 40  # allow a slow first start
    while True:
        time.sleep(5)
        busy = engine.JOB and engine.JOB.status == "running"
        if not busy and time.time() - Handler.last_seen > IDLE_QUIT:
            server.shutdown()
            return


def main():
    if "--uninstall" in sys.argv:
        sys.exit(run_uninstall())
    for flag in ("--install", "--check"):
        if arg_value(flag):
            sys.exit(run_cli(flag[2:], re.split(r"[,+;]", arg_value(flag))))
    url = f"http://127.0.0.1:{PORT}/"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print("Odojo is already running. Opening its window.")
        open_window(url)
        return
    print(f"Odojo is running at {url}")
    if "--no-window" not in sys.argv:
        open_window(url)
        threading.Thread(target=watchdog, args=(server,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()


if __name__ == "__main__":
    main()
