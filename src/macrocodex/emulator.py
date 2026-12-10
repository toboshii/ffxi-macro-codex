"""Macro emulator: serve the placed books to a browser UI with gamepad support.

The books come from the same load -> apply_plan -> validate path as `push`,
so the emulator shows what an import would put in game: Common in Set 10,
plan remaps, skeleton books. Validation problems are reported, not fatal, so
work in progress can still be tried out.

Nothing here touches the game folder.
"""
import glob
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .load import LoadError, load
from .transform import apply_plan, resolved_shared
from .validate import validate

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
_SET_FIELDS = ("name", "purpose", "ctrl", "alt")


def book_labels(plan):
    """{book: label} for every book number the plan places something in."""
    labels = {n: [name] for n, name in plan.get("bookNames", {}).items()}     # mirror mode
    for job, n in plan["jobMap"].items():
        if n is not None:
            labels.setdefault(n, []).append(job)
    for key, sec in plan["sections"].items():
        labels.setdefault(sec["book"], []).append(plan["sharedBooks"][key]["title"])
    return {n: "+".join(names) for n, names in labels.items()}


def payload(plan_path, label=None):
    """Everything the UI needs, as a JSON-ready dict. Load errors become {"error"}.

    label names the plan in the UI (its path relative to data/).
    """
    try:
        codex = load(plan_path)
    except LoadError as e:
        return {"error": str(e), "plan": label or os.path.basename(plan_path)}
    plan = codex["plan"]
    out_books, common, place_errors = apply_plan(codex)
    errors, warnings = validate(out_books, common, plan, place_errors, shared=resolved_shared(codex))

    books = {}
    for n, ob in out_books.items():
        sets = {}
        for s_no, s in ob["sets"].items():
            entry = {k: s.get(k) for k in _SET_FIELDS}
            entry["origin"] = s.get("_origin")
            sets[str(s_no)] = entry
        books[str(n)] = {"book": n, "names": ob["names"], "kinds": sorted(ob["kinds"]), "sets": sets}

    start = None
    for job in plan["jobBooks"]:
        start = plan["jobMap"].get(job)
        if start:
            break
    if start is None and books:
        start = min(out_books)
    return {
        "plan": label or os.path.basename(plan["path"]),
        "bookCount": plan["bookCount"],
        "baseline": plan["baseline"],
        "equipsetsSupported": plan["equipsetsSupported"],
        "layout": plan["layout"],
        "sections": plan["sections"],
        "labels": {str(n): label for n, label in book_labels(plan).items()},
        "books": books,
        "start": {"book": start or 1, "set": 1},
        "errors": errors,
        "warnings": warnings,
    }


def list_plans(data_dir):
    """Plans in data/ (classic) and in each layout folder, as paths relative to data/."""
    found = glob.glob(os.path.join(data_dir, "plan*.json")) + glob.glob(os.path.join(data_dir, "*", "plan*.json"))
    return sorted(os.path.relpath(p, data_dir).replace(os.sep, "/") for p in found)


def make_handler(default_plan, data_dir=None):
    data_dir = data_dir or os.path.dirname(os.path.abspath(default_plan))
    default_label = os.path.relpath(os.path.abspath(default_plan), data_dir).replace(os.sep, "/")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # keep the terminal quiet
            pass

        def _send(self, status, body, ctype):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, status=200):
            self._send(status, json.dumps(obj).encode("utf-8"), "application/json")

        def do_GET(self):
            url = urllib.parse.urlsplit(self.path)
            if url.path in STATIC:
                name, ctype = STATIC[url.path]
                with open(os.path.join(WEB_DIR, name), "rb") as f:
                    self._send(200, f.read(), ctype)
            elif url.path == "/api/plans":
                self._json({"plans": list_plans(data_dir), "default": default_label})
            elif url.path == "/api/codex":
                # Rebuilt on every request: edit data/, press reload in the UI.
                wanted = urllib.parse.parse_qs(url.query).get("plan", [""])[0]
                if wanted and wanted not in list_plans(data_dir):
                    self._json({"error": f"unknown plan {wanted!r}"}, 404)
                    return
                if wanted:
                    self._json(payload(os.path.join(data_dir, wanted), wanted))
                else:
                    self._json(payload(default_plan, default_label))
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if urllib.parse.urlsplit(self.path).path == "/api/quit":
                self._json({"ok": True})
                self.server.quit.set()
            else:
                self._send(404, b"not found", "text/plain")

    return Handler


def serve(plan_path, host="127.0.0.1", port=8765, data_dir=None):
    """Start the server on a background thread. Port 0 picks a free port."""
    server = ThreadingHTTPServer((host, port), make_handler(plan_path, data_dir))
    server.quit = threading.Event()  # set by POST /api/quit
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


# --- browser launch ---------------------------------------------------------

_CHROMIUM_BINS = ("chromium", "chromium-browser", "google-chrome-stable", "google-chrome",
                  "brave", "brave-browser", "microsoft-edge")
_CHROMIUM_FLATPAKS = ("org.chromium.Chromium", "com.google.Chrome", "com.brave.Browser",
                      "com.microsoft.Edge", "io.github.ungoogled_software.ungoogled_chromium")


# Fresh Firefox profile: skip first-run pages and prompts that would cover the kiosk.
_FIREFOX_PREFS = """\
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.aboutwelcome.enabled", false);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("startup.homepage_welcome_url", "");
user_pref("datareporting.policy.dataSubmissionPolicyBypassNotification", true);
user_pref("toolkit.telemetry.reportingpolicy.firstRun", false);
user_pref("browser.sessionstore.resume_from_crash", false);
user_pref("dom.gamepad.enabled", true);
user_pref("dom.allow_scripts_to_close_windows", true);
"""


def _in_flatpak():
    return os.path.exists("/.flatpak-info")


def _host(cmd):
    """Run on the host when this process is itself sandboxed (e.g. a Flatpak editor)."""
    return ["flatpak-spawn", "--host"] + cmd if _in_flatpak() else cmd


def _host_has(binary):
    if not _in_flatpak():
        return shutil.which(binary) is not None
    r = subprocess.run(_host(["sh", "-c", f"command -v {binary}"]), capture_output=True)
    return r.returncode == 0


def _host_flatpaks():
    try:
        r = subprocess.run(_host(["flatpak", "list", "--app", "--columns=application"]),
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return set(r.stdout.split())


def browser_command(url, fullscreen=True):
    """Pick a launch command: a native browser first, a Flatpak one last, else None.

    Flatpak browsers can't see the udev database, and Chromium and Firefox both
    find gamepads through udev, so in a Flatpak the controller never shows up.
    Native Chromium is preferred over native Firefox for its app-mode window.

    Returns (cmd, profile). The browser gets its own profile folder, so it is a
    separate process that exits when the window closes, and quitting can kill
    exactly the processes using that folder without touching other windows.
    """
    home = os.path.expanduser("~")

    def chromium(profile):
        f = [f"--app={url}", f"--user-data-dir={profile}", "--no-first-run",
             "--no-default-browser-check", "--window-size=1920,1200"]
        return f + ["--start-fullscreen"] if fullscreen else f

    def firefox(profile):
        os.makedirs(profile, exist_ok=True)
        with open(os.path.join(profile, "user.js"), "w") as f:
            f.write(_FIREFOX_PREFS)
        return ["--no-remote", "--profile", profile, "--kiosk" if fullscreen else "--new-window", url]

    for b in _CHROMIUM_BINS:
        if _host_has(b):
            profile = os.path.join(home, ".cache", "ffxi-macros-emulator")
            return _host([b] + chromium(profile)), profile
    if _host_has("firefox"):
        profile = os.path.join(home, ".cache", "ffxi-macros-emulator-firefox")
        return _host(["firefox"] + firefox(profile)), profile
    print("warning: no native browser found; a Flatpak browser can't see controllers "
          "(no udev in the sandbox), so only keyboard and touch will work")
    installed = _host_flatpaks()
    for app in _CHROMIUM_FLATPAKS:
        if app in installed:
            # A Flatpak browser can always write inside its own ~/.var/app folder.
            profile = os.path.join(home, ".var", "app", app, "data", "ffxi-macros-emulator")
            return _host(["flatpak", "run", app] + chromium(profile)), profile
    if "org.mozilla.firefox" in installed:
        profile = os.path.join(home, ".var", "app", "org.mozilla.firefox", "data", "ffxi-macros-emulator")
        return _host(["flatpak", "run", "org.mozilla.firefox"] + firefox(profile)), profile
    return None, None


def open_browser(url, fullscreen=True, command=None):
    """Launch the UI. Returns (Popen or None, profile or None)."""
    cmd, profile = (command.split() + [url], None) if command else browser_command(url, fullscreen)
    if cmd is None:
        webbrowser.open(url)
        return None, None
    try:
        return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), profile
    except OSError:
        webbrowser.open(url)
        return None, None


def close_browser(proc, profile):
    """Close the emulator's own browser window (from the UI's Quit)."""
    if profile:
        subprocess.run(_host(["pkill", "-f", "--", profile]), capture_output=True)
    if proc is not None and proc.poll() is None:
        proc.terminate()


def run(plan_path, host="127.0.0.1", port=8765, browser=True, fullscreen=True, command=None, data_dir=None):
    server = serve(plan_path, host, port, data_dir)
    url = f"http://{host}:{server.server_address[1]}/"
    print(f"macro emulator: {url}  (plan {os.path.relpath(plan_path)})")
    proc, profile = open_browser(url, fullscreen, command) if browser else (None, None)
    started = time.monotonic()
    watching = proc is not None
    try:
        while not server.quit.wait(0.5):
            if watching and proc.poll() is not None:
                # A launcher that returns at once handed the URL to a running browser:
                # that window isn't ours to watch, so keep serving until Ctrl+C or Quit.
                if time.monotonic() - started > 5:
                    return 0
                watching = False
                print("serving; press Ctrl+C to stop")
        print("quit from the emulator")
        close_browser(proc, profile)
        return 0
    except KeyboardInterrupt:
        print()
        close_browser(proc, profile)
        return 0
    finally:
        server.shutdown()
