"""
screenshot.py
Silent screenshots for OverAI.

Uses Apple's own `screencapture` tool with -x, which turns off the shutter
sound. No flash, floating thumbnail or cursor is shown. The OverAI window is
excluded from screen captures (NSWindowSharingNone), so it never appears in
the image.
"""

import os
import subprocess
import tempfile
import threading

from AppKit import NSEvent, NSScreen
from PyObjCTools import AppHelper

try:
    from Quartz import CGPreflightScreenCaptureAccess, CGRequestScreenCaptureAccess
except Exception:
    CGPreflightScreenCaptureAccess = None
    CGRequestScreenCaptureAccess = None

SCREENCAPTURE = "/usr/sbin/screencapture"


def has_screen_capture_permission(prompt=True):
    """True if this process may capture the screen; optionally ask for it."""
    if CGPreflightScreenCaptureAccess is None:
        return True
    try:
        if CGPreflightScreenCaptureAccess():
            return True
        if prompt and CGRequestScreenCaptureAccess is not None:
            CGRequestScreenCaptureAccess()
    except Exception:
        return True
    return False


def _display_under_mouse():
    """1-based index of the display the mouse is on (what screencapture -D wants)."""
    try:
        loc = NSEvent.mouseLocation()
        for index, screen in enumerate(NSScreen.screens()):
            f = screen.frame()
            if (f.origin.x <= loc.x < f.origin.x + f.size.width
                    and f.origin.y <= loc.y < f.origin.y + f.size.height):
                return index + 1
    except Exception:
        pass
    return 1


def capture_screen_silently(callback):
    """Capture the display under the mouse without any sound.

    `callback(png_bytes, error)` is called on the main thread: png_bytes is the
    PNG as bytes on success, otherwise None and `error` explains why.
    """
    display = _display_under_mouse()  # AppKit: read on the main thread

    def work():
        png, error = None, None
        fd, path = tempfile.mkstemp(prefix="overai-shot-", suffix=".png")
        os.close(fd)
        try:
            attempts = [["-D", str(display)], []]  # fall back to the main display
            for extra in attempts:
                result = subprocess.run(
                    [SCREENCAPTURE, "-x", "-t", "png"] + extra + [path],
                    capture_output=True, text=True, timeout=20,
                )
                if result.returncode == 0 and os.path.getsize(path) > 0:
                    with open(path, "rb") as f:
                        png = f.read()
                    break
                error = (result.stderr or result.stdout or "").strip() or f"exit code {result.returncode}"
        except Exception as e:
            error = str(e)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        if png:
            error = None
        AppHelper.callAfter(callback, png, error)

    threading.Thread(target=work, name="overai-screenshot", daemon=True).start()
