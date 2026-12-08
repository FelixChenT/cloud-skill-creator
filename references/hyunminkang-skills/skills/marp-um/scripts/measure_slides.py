#!/usr/bin/env python3
"""Measure a deck's slides in a headless browser: overflow, wrapped bullets and titles.

Usage:
  python3 measure_slides.py DECK.html | DECK_review.html [--browser PATH] [--json]

Opens the page in headless Chrome, Chromium or Edge and reads what the
measuring code (viewer/measure.js, the code the review page runs for the
instructor) found once the slides were drawn: every slide whose content runs
past its padding ("34 px too tall; runs into the footer area"), every list
item whose own text wraps onto a second line (taller than about 1.6 line
heights), every slide title (h1, h2) that wraps the same way, math errors,
and each slide's content height. Nothing is written beside the page.

Two kinds of page:
  * a tiers 1-2 slides page (<deck>.html, already rendered): the fast path.
    A light copy goes into a temporary folder: the slides as built, without
    the slide viewer's navigation script, every slide shown, and only
    measure.js added. No engine runs; it takes seconds.
  * a review page (make_review.py; build_deck.py writes one): it first draws
    every slide with the 3.4 MB engine bundle (and MathJax), then measures.
    Slower: the only way for a tier-3 deck, whose slides page draws itself.
A tier-3 slides page is refused (measure its review page).

The browser is --browser, else $CHROME_PATH, else the first found of
/Applications/Google Chrome.app (macOS), Chromium.app, Microsoft Edge.app,
and google-chrome, google-chrome-stable, chromium, chromium-browser, chrome,
msedge on PATH. It runs with a throw-away profile, so the instructor's
browser and its saved review comments are never touched. Without a browser
the exit code is 2 (build_deck.py then keeps check_deck's estimate).

How it talks to the browser: on macOS and Linux, through Chrome's DevTools
pipe (--remote-debugging-pipe), in real time: it asks the page every quarter
second whether the measurements are in, so a page that never finishes is
reported with its state ("the page loaded but did not finish measuring")
instead of hanging. On Windows, where that pipe is not available from
Python, it uses --dump-dom with a virtual-time budget. (The virtual-time
route hung in Claude.ai's sandbox; the pipe route does not depend on it.)

As a module: find_browser() -> path or None; measure(page, browser=None) ->
{"overflow": [[slide, text]], "wraps": [[slide, text]], "titles": [[slide,
text]], "math": [[slide, text]], "sizes": [{"slide", "content", "used",
"room"}], "slides": N, "browser": path, "page": "slides" or "review"};
raises MeasureError when the browser fails; light_copy(html) -> the
measuring copy of a tiers 1-2 slides page.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the skill folder

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine  # noqa: E402

BROWSER_APPS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)
BROWSER_NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome",
                 "msedge")
RESULT = re.compile(r'<script type="application/json" id="mu-measured">(.*?)</script>', re.DOTALL)
READY = re.compile(r'data-mu-review-ready="([^"]*)"')
TIME_BUDGET_MS = 60000  # Windows only (virtual time): fonts, images and two frames settle long before
POLL_S = 0.25  # how often the pipe route asks the page whether its measurements are in
# Asked of the page through the pipe: the measurements, or how far it got.
PAGE_STATE = """(() => {
  const out = document.getElementById('mu-measured')
  const ready = document.querySelector('[data-mu-review-ready]')
  return JSON.stringify({
    url: location.href, state: document.readyState, measurer: !!window.MarpUMMeasure,
    ready: ready ? ready.getAttribute('data-mu-review-ready') : null,
    result: out ? out.textContent : null })
})()"""
# A review page draws every slide first (3.4 MB engine, MathJax): slow in a
# chat sandbox. The light copy of a slides page measures in seconds; past
# these limits the browser is stuck.
TIMEOUT_S = 120
SLIDES_TIMEOUT_S = 60
REVIEW_PAGE = re.compile(r'id="mu-review-data"')
TIER3_PAGE = re.compile(r'id="mu-markdown"')
SLIDE_SVG = re.compile(r"<svg\b[^>]*\bdata-marpit-svg")
SCRIPT = re.compile(r"<script\b[^>]*>.*?</script\s*>", re.DOTALL | re.IGNORECASE)
BODY_END = re.compile(r"</body\s*>", re.IGNORECASE)
# Every slide shown, one under another, at its own size: the slide viewer's
# styles key on classes and attributes its script sets, which the copy lacks.
SHOW_ALL = ("<style>svg[data-marpit-svg]{display:block!important;position:static!important;"
            "width:1280px!important;height:auto!important;margin:0 0 16px!important;"
            "visibility:visible!important;opacity:1!important;transform:none!important}</style>")
# The page is a local file and needs no network. Chat sandboxes block most
# hosts, and Chrome's background services (updates, sync, safe browsing) then
# hang on their connections: switch them off, and make every host name fail
# at once instead of waiting for a timeout.
QUIET = ["--disable-background-networking", "--disable-component-update", "--disable-sync",
         "--disable-default-apps", "--disable-domain-reliability", "--no-pings",
         "--disable-client-side-phishing-detection", "--metrics-recording-only",
         "--disable-features=Translate,OptimizationHints,MediaRouter,AutofillServerCommunication",
         "--host-resolver-rules=MAP * ~NOTFOUND", "--no-proxy-server"]
# The page must keep drawing and running its timers although no one looks at it.
AWAKE = ["--disable-background-timer-throttling", "--disable-renderer-backgrounding",
         "--disable-backgrounding-occluded-windows"]


class MeasureError(Exception):
    """The browser could not be run or the page did not report its measurements."""


def find_browser() -> str | None:
    """The path of a Chrome-family browser to run headless, or None."""
    given = os.environ.get("CHROME_PATH", "").strip()
    if given and Path(given).is_file():
        return given
    for app in BROWSER_APPS:
        if Path(app).is_file():
            return app
    for name in BROWSER_NAMES:
        found = shutil.which(name)
        if found:
            return found
    return None


def browser_command(browser: str, profile: Path, url: str, pipe: bool = False) -> list[str]:
    """The headless command line: with pipe, driven over the DevTools pipe
    (fds 3 and 4) in real time; without, --dump-dom after a virtual-time budget."""
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
           "--disable-extensions", "--mute-audio", f"--user-data-dir={profile}", *QUIET, *AWAKE]
    if sys.platform.startswith("linux"):
        # containers: Chrome refuses to start as root with its sandbox, and /dev/shm is small
        cmd += ["--disable-dev-shm-usage"] + (["--no-sandbox"] if os.geteuid() == 0 else [])
    cmd.append("--window-size=1400,1000")
    if pipe:
        return cmd + ["--remote-debugging-pipe", url]
    return cmd + [f"--virtual-time-budget={TIME_BUDGET_MS}", "--dump-dom", url]


def read_result(dom: str) -> dict:
    """The measurements a dumped review page holds; MeasureError when absent."""
    m = RESULT.search(dom)
    if not m:
        ready = READY.search(dom)
        state = {"error": "the page could not draw the slides"}.get(ready.group(1) if ready else "",
                                                                    "the page did not finish measuring")
        raise MeasureError(state)
    try:
        result = json.loads(m.group(1))
    except ValueError as e:
        raise MeasureError(f"unreadable measurements ({e})") from None
    result.setdefault("titles", [])  # a review page built before title wraps were measured
    return result


def light_copy(page: str) -> str:
    """The measuring copy of a tiers 1-2 slides page: its scripts kept except
    the slide viewer's (bespoke) navigation, every slide shown, and
    viewer/measure.js added, run at once."""
    kept = SCRIPT.sub(lambda m: "" if "bespoke" in m.group(0) else m.group(0), page)
    code = engine.script_safe(engine.skill_text(engine.VIEWER, "measure.js"), "measure.js")
    tail = f"{SHOW_ALL}\n<script>{code}</script>\n<script>window.MarpUMMeasure.standalone()</script>\n"
    m = None
    for m in BODY_END.finditer(kept):
        pass
    return kept[:m.start()] + tail + kept[m.start():] if m else kept + tail


def page_kind(text: str) -> str:
    """"review" for a review page, "slides" for a tiers 1-2 slides page;
    MeasureError for anything else."""
    if REVIEW_PAGE.search(text):
        return "review"
    if TIER3_PAGE.search(text):
        raise MeasureError("a tier-3 slides page draws itself when opened: measure its review "
                           "page (<deck>_review.html) instead")
    if SLIDE_SVG.search(text):
        return "slides"
    raise MeasureError("not a marp-um slides page or review page")


def stderr_tail(err) -> str:
    """The browser's last few error lines, for a failure message: they name the
    cause (a sandbox refusal, a missing library, a blocked host) when there is one."""
    if isinstance(err, bytes):
        err = err.decode("utf-8", "replace")
    lines = [ln.strip() for ln in (err or "").splitlines() if ln.strip()]
    tail = " | ".join(lines[-3:])
    return f"; its last messages: {tail[-400:]}" if tail else "; it printed no error"


def browser_env() -> dict:
    # Containers have no D-Bus; Chrome's complaints about it are harmless.
    return dict(os.environ, DBUS_SESSION_BUS_ADDRESS="/dev/null", DBUS_SYSTEM_BUS_ADDRESS="/dev/null")


def run_browser(browser: str, page: Path, timeout: int) -> str:
    """The page's measurements, as a document read_result() reads."""
    if os.name == "posix":
        return run_browser_pipe(browser, page, timeout)
    return run_browser_dump(browser, page, timeout)


class _Pipe:
    """Chrome's DevTools protocol over --remote-debugging-pipe: JSON messages
    ending in a NUL byte, commands on the browser's fd 3, replies on its fd 4."""

    def __init__(self, write_fd: int, read_fd: int, deadline: float):
        self.w, self.r, self.deadline = write_fd, read_fd, deadline
        self.buf, self.next_id = b"", 0

    def call(self, method: str, params: dict | None = None, session: str | None = None) -> dict:
        self.next_id += 1
        msg = {"id": self.next_id, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        os.write(self.w, json.dumps(msg).encode() + b"\0")
        while True:
            while b"\0" in self.buf:
                raw, self.buf = self.buf.split(b"\0", 1)
                reply = json.loads(raw.decode("utf-8", "replace"))
                if reply.get("id") == self.next_id:
                    return reply
            left = self.deadline - time.monotonic()
            if left <= 0 or not select.select([self.r], [], [], left)[0]:
                raise TimeoutError
            chunk = os.read(self.r, 1 << 16)
            if not chunk:
                raise EOFError
            self.buf += chunk


def run_browser_pipe(browser: str, page: Path, timeout: int) -> str:
    """Open the page and ask it, every POLL_S, whether its measurements are in."""
    started = time.monotonic()
    to_browser_r, to_browser_w = os.pipe()
    from_browser_r, from_browser_w = os.pipe()

    def child_fds():  # runs in the child: the pipe ends become its fds 3 and 4
        import fcntl
        a = fcntl.fcntl(to_browser_r, fcntl.F_DUPFD, 10)
        b = fcntl.fcntl(from_browser_w, fcntl.F_DUPFD, 10)
        os.dup2(a, 3)
        os.dup2(b, 4)
        os.set_inheritable(3, True)
        os.set_inheritable(4, True)

    seen = {}
    stage = "did not answer"
    with tempfile.TemporaryDirectory(prefix="marp-um-profile-") as tmp, \
            tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.Popen(browser_command(browser, Path(tmp), page.as_uri(), pipe=True),
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err,
                                    env=browser_env(), pass_fds=(3, 4), preexec_fn=child_fds)
        except (OSError, subprocess.SubprocessError) as e:
            for fd in (to_browser_r, to_browser_w, from_browser_r, from_browser_w):
                os.close(fd)
            raise MeasureError(f"{Path(browser).name} could not be run ({e})") from None
        os.close(to_browser_r)
        os.close(from_browser_w)
        chan = _Pipe(to_browser_w, from_browser_r, started + timeout)
        try:
            session = None
            while session is None:
                pages = [t for t in chan.call("Target.getTargets").get("result", {}).get("targetInfos", [])
                         if t.get("type") == "page"]
                if pages:
                    stage = "did not open the page"
                    reply = chan.call("Target.attachToTarget", {"targetId": pages[0]["targetId"],
                                                                "flatten": True})
                    session = reply.get("result", {}).get("sessionId")
                if session is None:
                    time.sleep(POLL_S)
            stage = "opened the page, but it did not finish measuring"
            while True:
                reply = chan.call("Runtime.evaluate", {"expression": PAGE_STATE, "returnByValue": True},
                                  session)
                value = reply.get("result", {}).get("result", {}).get("value")
                if value:  # an error reply (the page was between documents) just asks again
                    seen = json.loads(value)
                    if seen.get("url", "").startswith("file:"):
                        if seen.get("result") is not None:
                            return ('<script type="application/json" id="mu-measured">'
                                    f'{seen["result"]}</script>')
                        if seen.get("ready") == "error":
                            raise MeasureError("the page could not draw the slides")
                time.sleep(POLL_S)
        except (TimeoutError, EOFError, OSError, ValueError) as e:
            elapsed = time.monotonic() - started
            ended = (f"the browser exited after {elapsed:.0f} s" if isinstance(e, EOFError)
                     else f"stopped waiting after {timeout} s")
            state = ""
            if seen:
                state = (f" (page {seen.get('state')}; measuring code "
                         f"{'loaded' if seen.get('measurer') else 'not loaded'})")
            err.seek(0)
            raise MeasureError(f"{Path(browser).name} {stage}{state}; {ended}"
                               f"{stderr_tail(err.read())}") from None
        finally:
            try:
                chan.deadline = time.monotonic() + 2
                chan.call("Browser.close")
            except Exception:  # noqa: BLE001 - closing is best effort; the kill below is not
                pass
            for fd in (to_browser_w, from_browser_r):
                os.close(fd)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def run_browser_dump(browser: str, page: Path, timeout: int) -> str:
    """Windows: --dump-dom after a virtual-time budget."""
    started = time.monotonic()
    env = browser_env()
    with tempfile.TemporaryDirectory(prefix="marp-um-profile-") as tmp:
        try:
            run = subprocess.run(browser_command(browser, Path(tmp), page.as_uri()),
                                 capture_output=True, text=True, errors="replace", timeout=timeout,
                                 env=env)
        except subprocess.TimeoutExpired as e:
            raise MeasureError(f"{Path(browser).name} did not finish within {timeout} s"
                               + stderr_tail(e.stderr)) from None
        except (OSError, subprocess.SubprocessError) as e:
            raise MeasureError(f"{Path(browser).name} could not be run ({e})") from None
    if not RESULT.search(run.stdout):
        # read_result names the page state; add the browser's own messages
        try:
            read_result(run.stdout)
        except MeasureError as e:
            raise MeasureError(f"{e} after {time.monotonic() - started:.0f} s (exit code "
                               f"{run.returncode}){stderr_tail(run.stderr)}") from None
    return run.stdout


def measure(page, browser: str | None = None) -> dict:
    """Open the page (a tiers 1-2 slides page, through its light copy, or a
    review page) in a headless browser and return its measurements (see the
    module docstring)."""
    page = Path(page).resolve()
    browser = browser or find_browser()
    if not browser:
        raise MeasureError("no Chrome, Chromium or Edge found")
    text = page.read_text(encoding="utf-8", errors="replace")
    kind = page_kind(text)
    if kind == "review":
        result = read_result(run_browser(browser, page, TIMEOUT_S))
    else:
        with tempfile.TemporaryDirectory(prefix="marp-um-measure-") as tmp:
            copy = Path(tmp) / f"{page.stem}_measure.html"
            copy.write_text(light_copy(text), encoding="utf-8")
            result = read_result(run_browser(browser, copy, SLIDES_TIMEOUT_S))
    result["browser"] = browser
    result["page"] = kind
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("page", type=Path, help="a tiers 1-2 slides page (<deck>.html) or a review page "
                                            "(<deck>_review.html)")
    ap.add_argument("--browser", help="the browser to run (default: found automatically)")
    ap.add_argument("--json", action="store_true", help="print the measurements as JSON")
    a = ap.parse_args()
    if not a.page.is_file():
        print(f"measure_slides: {a.page} not found", file=sys.stderr)
        return 1
    browser = a.browser or find_browser()
    if not browser:
        print("measure_slides: no Chrome, Chromium or Edge found; open the review page to measure",
              file=sys.stderr)
        return 2
    try:
        r = measure(a.page, browser)
    except MeasureError as e:
        print(f"measure_slides: {e}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r, indent=2, ensure_ascii=False))
        return 0
    print(f"{a.page.name}: {r['slides']} slides measured in {Path(browser).name}")
    for n, text in r["overflow"]:
        print(f"  overflow, slide {n}: {text}")
    for n, text in r["wraps"]:
        print(f"  bullet wraps, slide {n}: {text}")
    for n, text in r["titles"]:
        print(f"  title wraps, slide {n}: {text}")
    for n, text in r["math"]:
        print(f"  math error, slide {n}: {text}")
    if not (r["overflow"] or r["wraps"] or r["titles"] or r["math"]):
        print("  every slide fits; no bullet or title wraps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
