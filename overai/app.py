

# Python libraries
import os
import sys
import time

import objc
from AppKit import *
from AppKit import NSWindowSharingNone
from WebKit import *
from Quartz import *
from AVFoundation import AVCaptureDevice, AVMediaTypeAudio
# Accessibility prompt import with fallback
try:
    from Quartz import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
except ImportError:
    try:
        from Quartz.CoreGraphics import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
    except ImportError:
        AXIsProcessTrustedWithOptions = None
        kAXTrustedCheckOptionPrompt = None
from Foundation import NSObject, NSURL, NSURLRequest, NSDate, NSTimer, NSData
from PyObjCTools import AppHelper
from CoreFoundation import kCFRunLoopCommonModes

# Local libraries
from .constants import (
    APP_TITLE,
    CORNER_RADIUS,
    DRAG_AREA_HEIGHT,
    LOGO_BLACK_PATH,
    LOGO_WHITE_PATH,
    FRAME_SAVE_NAME,
    STATUS_ITEM_CONTEXT,
    WEBSITE,
    AUTO_START_TRANSCRIPTION,
)
from .launcher import (
    install_startup,
    uninstall_startup,
)
from .listener import (
    global_show_hide_listener,
    load_custom_launcher_trigger,
    set_custom_launcher_trigger,
)
from .meeting_detector import MeetingDetector
from .screenshot import capture_screen_silently, has_screen_capture_permission
from .transcription_service import TranscriptionService


# Add AI service endpoints
AI_SERVICES = {
    "Grok": "https://grok.com",
    "Gemini": "https://gemini.google.com",
    "ChatGPT": "https://chat.openai.com",
    "Claude": "https://claude.ai/chat",
    "DeepSeek": "https://chat.deepseek.com",
}

# Custom window (contains entire application).
class AppWindow(NSWindow):
    # Explicitly allow key window status
    def canBecomeKeyWindow(self):
        return True

    # Required to capture "Command+..." sequences.
    def keyDown_(self, event):
        delegate = self.delegate()
        if delegate and hasattr(delegate, 'keyDown_'):
            delegate.keyDown_(event)
        else:
            # Fallback to default handling
            objc.super(AppWindow, self).keyDown_(event)


# ---------------------------------------------------------------------------
# Window chrome: top bar, grip, resize handle, glass tint, status dot
# ---------------------------------------------------------------------------

COLLAPSED_WIDTH = 250
DEFAULT_WINDOW_SIZE = (560, 640)
SNAP_DISTANCE = 18
SCREEN_MARGIN = 8
GLASS_DEFAULTS_KEY = "OverAIGlassLevel"
DEFAULT_GLASS_LEVEL = 0.82


# Top bar: drag anywhere on it to move (with edge snapping), double-click to collapse.
class DragArea(NSView):
    def initWithFrame_(self, frame):
        self = objc.super(DragArea, self).initWithFrame_(frame)
        if self is None:
            return None
        self.setWantsLayer_(True)
        self.onDoubleClick = None
        self._dragStart = None
        return self

    # Kept for compatibility with the page-colour handler (bar is transparent now).
    def setBackgroundColor_(self, color):
        pass

    def acceptsFirstMouse_(self, event):
        return True

    def mouseDown_(self, event):
        if event.clickCount() == 2:
            self._dragStart = None
            if self.onDoubleClick:
                self.onDoubleClick()
            return
        self._dragStart = (NSEvent.mouseLocation(), self.window().frame().origin)

    def mouseDragged_(self, event):
        if not self._dragStart:
            return
        startMouse, startOrigin = self._dragStart
        now = NSEvent.mouseLocation()
        x = startOrigin.x + (now.x - startMouse.x)
        y = startOrigin.y + (now.y - startMouse.y)
        win = self.window()
        delegate = win.delegate()
        if delegate is not None and hasattr(delegate, "snapOrigin"):
            x, y = delegate.snapOrigin(x, y, win.frame().size, now)
        win.setFrameOrigin_(NSMakePoint(x, y))

    def mouseUp_(self, event):
        self._dragStart = None


# Three short lines in the middle of the bar showing where to grab. Clicks pass through.
class GripView(NSView):
    def isOpaque(self):
        return False

    def hitTest_(self, point):
        return None

    def drawRect_(self, rect):
        b = self.bounds()
        NSColor.tertiaryLabelColor().setStroke()
        for i in range(3):
            y = b.size.height / 2 - 4 + i * 4
            path = NSBezierPath.bezierPath()
            path.setLineWidth_(1.6)
            path.setLineCapStyle_(1)  # round
            path.moveToPoint_(NSMakePoint(b.size.width / 2 - 11, y))
            path.lineToPoint_(NSMakePoint(b.size.width / 2 + 11, y))
            path.stroke()


# Text label that doesn't swallow clicks (so the bar can still be dragged).
class PassThroughLabel(NSTextField):
    def hitTest_(self, point):
        return None


# Bottom-right handle for resizing (borderless windows have no visible edges).
class ResizeGrip(NSView):
    def initWithFrame_(self, frame):
        self = objc.super(ResizeGrip, self).initWithFrame_(frame)
        if self is None:
            return None
        self._start = None
        return self

    def isOpaque(self):
        return False

    def acceptsFirstMouse_(self, event):
        return True

    def drawRect_(self, rect):
        b = self.bounds()
        NSColor.tertiaryLabelColor().setStroke()
        for offset in (4, 8, 12):
            path = NSBezierPath.bezierPath()
            path.setLineWidth_(1.3)
            path.moveToPoint_(NSMakePoint(b.size.width - offset, 2))
            path.lineToPoint_(NSMakePoint(b.size.width - 2, offset))
            path.stroke()

    def mouseDown_(self, event):
        self._start = (NSEvent.mouseLocation(), self.window().frame())

    def mouseDragged_(self, event):
        if not self._start:
            return
        startMouse, f = self._start
        now = NSEvent.mouseLocation()
        minSize = self.window().minSize()
        w = max(max(minSize.width, 320), f.size.width + (now.x - startMouse.x))
        h = max(max(minSize.height, 240), f.size.height - (now.y - startMouse.y))
        top = f.origin.y + f.size.height
        self.window().setFrame_display_(NSMakeRect(f.origin.x, top - h, w, h), True)

    def mouseUp_(self, event):
        self._start = None


# Tint layered over the blur: how "solid" the overlay looks. Follows light/dark mode.
class TintView(NSView):
    def initWithFrame_(self, frame):
        self = objc.super(TintView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.level = DEFAULT_GLASS_LEVEL
        return self

    def isOpaque(self):
        return False

    def hitTest_(self, point):
        return None

    def viewDidChangeEffectiveAppearance(self):
        self.setNeedsDisplay_(True)

    def drawRect_(self, rect):
        NSColor.windowBackgroundColor().colorWithAlphaComponent_(self.level).setFill()
        NSRectFillUsingOperation(rect, NSCompositingOperationSourceOver)


# Little dot: green = listening, orange = muted, yellow = starting, grey = off.
class StatusDot(NSView):
    def initWithFrame_(self, frame):
        self = objc.super(StatusDot, self).initWithFrame_(frame)
        if self is None:
            return None
        self.setWantsLayer_(True)
        self.layer().setCornerRadius_(frame.size.width / 2)
        self.setState_("off")
        return self

    def hitTest_(self, point):
        return None

    @objc.python_method
    def setState_(self, state):
        colors = {
            "listening": NSColor.systemGreenColor(),
            "muted": NSColor.systemOrangeColor(),
            "starting": NSColor.systemYellowColor(),
            "off": NSColor.tertiaryLabelColor(),
            "error": NSColor.systemRedColor(),
        }
        tips = {
            "listening": "Listening - transcribing what plays on your Mac",
            "muted": "Muted (⌘M to resume)",
            "starting": "Starting transcription...",
            "off": "Interview Assistant is off",
            "error": "Can't hear system audio - allow Screen & System Audio Recording for Terminal, then restart",
        }
        self.layer().setBackgroundColor_(colors.get(state, colors["off"]).CGColor())
        self.setToolTip_(tips.get(state, ""))


# Page CSS/JS used when the overlay is see-through: page backgrounds become
# transparent (big layout areas only), so the blurred desktop shows behind
# the text; message bubbles, code blocks, menus and the message box keep
# their own backgrounds so everything stays readable.
GLASS_PAGE_SCRIPT = """
    window.__overaiGlass = false;
    window.__overaiGlassScan = function() {
        if (!window.__overaiGlass || !document.body) return;
        const vw = window.innerWidth, vh = window.innerHeight;
        const skip = '[role="dialog"],[role="menu"],[role="listbox"],[role="tooltip"],[role="alertdialog"],' +
                     'pre,code,button,textarea,input,select,[contenteditable="true"],form';
        for (const el of document.body.querySelectorAll('*')) {
            if (el.hasAttribute('data-overai-glass')) continue;
            const r = el.getBoundingClientRect();
            if (r.width < vw * 0.5 || r.height < vh * 0.25) continue;
            if (el.closest(skip)) continue;
            const bg = window.getComputedStyle(el).backgroundColor;
            if (!bg || bg === 'transparent' || bg === 'rgba(0, 0, 0, 0)') continue;
            el.style.setProperty('background-color', 'transparent', 'important');
            el.setAttribute('data-overai-glass', '1');
        }
    };
    window.__overaiSetGlass = function(on) {
        window.__overaiGlass = !!on;
        let st = document.getElementById('overai-glass-style');
        if (on) {
            if (!st) {
                st = document.createElement('style');
                st.id = 'overai-glass-style';
                st.textContent = 'html, body { background: transparent !important; background-color: transparent !important; }';
                (document.head || document.documentElement).appendChild(st);
            }
            window.__overaiGlassScan();
        } else {
            if (st) st.remove();
            document.querySelectorAll('[data-overai-glass]').forEach(el => {
                el.style.removeProperty('background-color');
                el.removeAttribute('data-overai-glass');
            });
        }
        return window.__overaiGlass;
    };
    // Pages keep changing (new messages, new chats): rescan at most once a second.
    let __overaiGlassPending = false;
    new MutationObserver(() => {
        if (!window.__overaiGlass || __overaiGlassPending) return;
        __overaiGlassPending = true;
        setTimeout(() => { __overaiGlassPending = false; window.__overaiGlassScan(); }, 1000);
    }).observe(document.documentElement, { childList: true, subtree: true });
"""


# The main delegate for running the overlay app.
class AppDelegate(NSObject):
    # The main application setup.
    def applicationDidFinishLaunching_(self, notification):
        # Placeholders for event tap and its run loop source
        self.eventTap = None
        self.eventTapSource = None
        # Meeting detection and transcription
        self.meetingDetector = None
        self.transcriptionService = None
        self.isTranscriptionEnabled = False
        self.isTranscriptionMuted = False  # True when user is speaking
        self.meetingCheckTimer = None
        self.lastTranscribedText = ""
        self.accumulatedTranscribedText = ""  # Accumulated text across auto-restarts
        self.lastManualRestartTime = None  # Debounce for manual restarts
        # Silent screenshot to chat
        self.isCapturingScreenshot = False
        self.screenshot_button = None
        # Run as accessory app
        NSApp.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
        # Create a borderless, floating, resizable window
        self.isCollapsed = False
        self._expandedFrame = None
        self._fadeToken = 0
        self.window = AppWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(500, 200, DEFAULT_WINDOW_SIZE[0], DEFAULT_WINDOW_SIZE[1]),
            NSBorderlessWindowMask | NSResizableWindowMask,
            NSBackingStoreBuffered,
            False
        )
        self.window.setLevel_(NSFloatingWindowLevel)
        self.window.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorStationary
        )
        self.window.setMinSize_(NSMakeSize(320, 240))
        self.window.setHasShadow_(True)
        # Save the last position and size
        self.window.setFrameAutosaveName_(FRAME_SAVE_NAME)
        # If it was saved while collapsed (or too small), open at normal size
        saved = self.window.frame()
        if saved.size.width < 320 or saved.size.height < 240:
            top = saved.origin.y + saved.size.height
            self.window.setFrame_display_(NSMakeRect(saved.origin.x, top - DEFAULT_WINDOW_SIZE[1],
                                                     DEFAULT_WINDOW_SIZE[0], DEFAULT_WINDOW_SIZE[1]), False)
        self._ensureOnScreen()
        # Create the webview for the main application.
        config = WKWebViewConfiguration.alloc().init()
        config.preferences().setJavaScriptCanOpenWindowsAutomatically_(True)
        # Initialize the WebView with a frame
        self.webview = WKWebView.alloc().initWithFrame_configuration_(
            ((0, 0), (800, 600)),  # Frame: origin (0,0), size (800x600)
            config
        )
        self.webview.setUIDelegate_(self)
        self.webview.setNavigationDelegate_(self)
        # Let the glass show through wherever the page itself is transparent
        try:
            self.webview.setValue_forKey_(False, "drawsBackground")
        except Exception:
            pass
        try:
            self.webview.setUnderPageBackgroundColor_(NSColor.clearColor())
        except Exception:
            pass
        # Set a custom user agent
        safari_user_agent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
        self.webview.setCustomUserAgent_(safari_user_agent)
        # Make window transparent so that the corners can be rounded
        self.window.setOpaque_(False)
        self.window.setBackgroundColor_(NSColor.clearColor())
        # Prevent overlay from appearing in screenshots or screen recordings
        self.window.setSharingType_(NSWindowSharingNone)
        # Content view with rounded corners
        content_view = NSView.alloc().initWithFrame_(self.window.contentView().bounds())
        content_view.setWantsLayer_(True)
        content_view.layer().setCornerRadius_(CORNER_RADIUS)
        content_view.layer().setMasksToBounds_(True)
        content_view.layer().setBorderWidth_(0.5)
        content_view.layer().setBorderColor_(NSColor.colorWithWhite_alpha_(0.5, 0.35).CGColor())
        self.window.setContentView_(content_view)
        content_bounds = content_view.bounds()

        # Frosted glass (blurs what's behind the overlay) + adjustable tint on top
        self.glass_view = NSVisualEffectView.alloc().initWithFrame_(content_bounds)
        self.glass_view.setMaterial_(NSVisualEffectMaterialPopover)
        self.glass_view.setBlendingMode_(NSVisualEffectBlendingModeBehindWindow)
        self.glass_view.setState_(NSVisualEffectStateActive)
        self.glass_view.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)
        content_view.addSubview_(self.glass_view)
        self.tint_view = TintView.alloc().initWithFrame_(content_bounds)
        self.tint_view.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)
        content_view.addSubview_(self.tint_view)
        self.glassLevel = DEFAULT_GLASS_LEVEL
        try:
            stored = NSUserDefaults.standardUserDefaults().objectForKey_(GLASS_DEFAULTS_KEY)
            if stored is not None:
                self.glassLevel = min(1.0, max(0.3, float(stored)))
        except Exception:
            pass
        self.tint_view.level = self.glassLevel

        # Top bar
        self.drag_area = DragArea.alloc().initWithFrame_(
            NSMakeRect(0, content_bounds.size.height - DRAG_AREA_HEIGHT, content_bounds.size.width, DRAG_AREA_HEIGHT)
        )
        self.drag_area.onDoubleClick = lambda: self.toggleCollapsed_(None)
        content_view.addSubview_(self.drag_area)

        self.close_button = self._makeBarButton("xmark.circle.fill", "hideWindow:", "Hide (⌘H)")
        self.drag_area.addSubview_(self.close_button)

        self.ai_selector = NSPopUpButton.alloc().initWithFrame_(NSMakeRect(36, 8, 130, 22))
        self.ai_selector.setControlSize_(NSControlSizeSmall)
        self.ai_selector.setFont_(NSFont.systemFontOfSize_(NSFont.smallSystemFontSize()))
        for name in AI_SERVICES.keys():
            self.ai_selector.addItemWithTitle_(name)
        self.ai_selector.setTarget_(self)
        self.ai_selector.setAction_("aiServiceChanged:")
        self.drag_area.addSubview_(self.ai_selector)

        self.status_dot = StatusDot.alloc().initWithFrame_(NSMakeRect(0, 0, 9, 9))
        self.drag_area.addSubview_(self.status_dot)

        self.grip_view = GripView.alloc().initWithFrame_(NSMakeRect(0, 0, 40, 20))
        self.drag_area.addSubview_(self.grip_view)

        self.title_label = PassThroughLabel.labelWithString_(APP_TITLE)
        self.title_label.setFont_(NSFont.systemFontOfSize_weight_(12, NSFontWeightSemibold))
        self.title_label.setTextColor_(NSColor.secondaryLabelColor())
        self.title_label.setHidden_(True)
        self.drag_area.addSubview_(self.title_label)

        self.glass_slider = NSSlider.sliderWithValue_minValue_maxValue_target_action_(
            self.glassLevel, 0.3, 1.0, self, "glassChanged:"
        )
        self.glass_slider.setControlSize_(NSControlSizeSmall)
        self.glass_slider.setContinuous_(True)
        self.glass_slider.setToolTip_("Transparency - left: see-through, right: solid")
        self.drag_area.addSubview_(self.glass_slider)

        self.screenshot_button = self._makeBarButton("camera.fill", "takeScreenshot:", "Screenshot to chat (⌘⇧1) - silent")
        self.drag_area.addSubview_(self.screenshot_button)

        self.collapse_button = self._makeBarButton("chevron.up", "toggleCollapsed:", "Collapse (or double-click the bar)")
        self.drag_area.addSubview_(self.collapse_button)

        # Web content below the bar, resize handle in the corner
        content_view.addSubview_(self.webview)
        self.resize_grip = ResizeGrip.alloc().initWithFrame_(NSMakeRect(0, 0, 16, 16))
        content_view.addSubview_(self.resize_grip)
        self._layoutChrome()
        self._updateStatusDot()
        self.statusTimer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0, self, "statusTimerFired:", None, True
        )
        # Contat the target website.
        url = NSURL.URLWithString_(WEBSITE)
        request = NSURLRequest.requestWithURL_(url)
        self.webview.loadRequest_(request)
        # Set up script message handler for background color changes
        configuration = self.webview.configuration()
        user_content_controller = configuration.userContentController()
        user_content_controller.addScriptMessageHandler_name_(self, "backgroundColorHandler")
        # Add message handler for input field cleared (user sent message)
        user_content_controller.addScriptMessageHandler_name_(self, "inputClearedHandler")
        # Reports which chat box transcripts/screenshots go into
        user_content_controller.addScriptMessageHandler_name_(self, "debugHandler")
        # Inject JavaScript to monitor background color changes
        script = """
            function sendBackgroundColor() {
                var bgColor = window.getComputedStyle(document.body).backgroundColor;
                window.webkit.messageHandlers.backgroundColorHandler.postMessage(bgColor);
            }
            window.addEventListener('load', sendBackgroundColor);
            new MutationObserver(sendBackgroundColor).observe(document.body, { attributes: true, attributeFilter: ['style'] });
        """
        user_script = WKUserScript.alloc().initWithSource_injectionTime_forMainFrameOnly_(script, WKUserScriptInjectionTimeAtDocumentEnd, True)
        user_content_controller.addUserScript_(user_script)
        glass_script = WKUserScript.alloc().initWithSource_injectionTime_forMainFrameOnly_(
            GLASS_PAGE_SCRIPT, WKUserScriptInjectionTimeAtDocumentEnd, True)
        user_content_controller.addUserScript_(glass_script)
        
        # Inject JavaScript for auto-filling chat input fields and monitoring
        autoFillScript = """
            // Track last known input value to detect when user sends message
            window.lastInputValue = '';
            window.monitoredInput = null;

            // ---- Find the AI chat's message box (the composer) ----
            // Site-specific selectors first, then a heuristic: the visible, editable
            // box nearest the bottom of the page that is NOT inside a chat message,
            // canvas/document editor, sidebar or dialog.
            window.findChatInput = function() {
                const isVisible = (el) => {
                    if (!el || !el.isConnected) return false;
                    const r = el.getBoundingClientRect();
                    const st = window.getComputedStyle(el);
                    return r.width > 40 && r.height > 10 &&
                        st.display !== 'none' && st.visibility !== 'hidden' && st.opacity !== '0' &&
                        r.bottom > 0 && r.top < window.innerHeight;
                };
                const isEditable = (el) =>
                    !el.disabled && !el.readOnly &&
                    (el.tagName === 'TEXTAREA' || el.isContentEditable);
                const excluded = (el) => !!el.closest(
                    'article, [data-message-author-role], [data-testid*="conversation-turn"], ' +
                    '[data-testid*="canvas"], [class*="canvas" i], [id*="canvas" i], ' +
                    'nav, aside, [role="dialog"], [aria-modal="true"]'
                );
                const ok = (el) => el && isVisible(el) && isEditable(el) && !excluded(el);

                const host = location.hostname;
                const siteSelectors = [];
                if (host.includes('chatgpt.com') || host.includes('openai.com')) {
                    siteSelectors.push('#prompt-textarea', 'textarea[name="prompt"]',
                                       '#mobile-composer-prompt', 'form textarea[placeholder]');
                } else if (host.includes('claude.ai')) {
                    siteSelectors.push('[data-testid="chat-input"][contenteditable="true"]',
                                       'div[data-testid="chat-input"] [contenteditable="true"]',
                                       'fieldset div.ProseMirror[contenteditable="true"]',
                                       'div[contenteditable="true"][aria-label*="prompt" i]',
                                       'div[contenteditable="true"][aria-label*="Claude" i]',
                                       'div.ProseMirror[contenteditable="true"]',
                                       'div[contenteditable="true"][role="textbox"]',
                                       '[aria-label="Write your prompt to Claude"]',
                                       '#static-composer-input');
                } else if (host.includes('gemini.google.com')) {
                    siteSelectors.push('rich-textarea div.ql-editor[contenteditable="true"]',
                                       'rich-textarea [contenteditable="true"]');
                } else if (host.includes('grok.com')) {
                    siteSelectors.push('form textarea', 'form [contenteditable="true"]');
                } else if (host.includes('deepseek.com')) {
                    siteSelectors.push('#chat-input', 'textarea');
                }
                // 1) The message box you last clicked into yourself wins.
                if (window.__overaiPreferred && ok(window.__overaiPreferred)) return window.__overaiPreferred;
                // 2) Known composer of this site.
                for (const sel of siteSelectors) {
                    for (const el of document.querySelectorAll(sel)) {
                        if (ok(el)) return el;
                    }
                }

                // Generic fallback: lowest on-screen editable box, preferring ones in a <form>.
                let best = null, bestScore = -Infinity;
                for (const el of document.querySelectorAll('textarea, [contenteditable="true"]')) {
                    if (!ok(el)) continue;
                    // skip nested editables (use the outermost editable root)
                    if (el.parentElement && el.parentElement.closest('[contenteditable="true"]')) continue;
                    const r = el.getBoundingClientRect();
                    const score = r.bottom + (el.closest('form') ? 10000 : 0);
                    if (score > bestScore) { best = el; bestScore = score; }
                }
                return best;
            };

            // Replace the composer's text in a way the page's editor (React/ProseMirror) notices.
            window.setComposerText = function(el, text) {
                window.__overaiEditing = true;
                setTimeout(() => { window.__overaiEditing = false; }, 400);
                window.__overaiProgrammaticFocus = true;
                el.focus();
                window.__overaiProgrammaticFocus = false;
                const isField = el.tagName === 'TEXTAREA' || el.tagName === 'INPUT';
                let done = false;
                try {
                    if (isField) {
                        el.select();
                    } else {
                        const range = document.createRange();
                        range.selectNodeContents(el);
                        const sel = window.getSelection();
                        sel.removeAllRanges();
                        sel.addRange(range);
                    }
                    done = text
                        ? document.execCommand('insertText', false, text)
                        : document.execCommand('delete', false, null);
                } catch (e) { done = false; }
                if (!done) {
                    window.__overaiFallbackSet(el, text);
                    return;
                }
                // Some rich editors (Claude's ProseMirror) undo DOM edits they didn't
                // make themselves. Check shortly after; if the text didn't stick,
                // insert it as a paste, which these editors always accept.
                if (!isField && text) {
                    setTimeout(() => {
                        const now = (el.innerText || '').replace(/\\s+/g, ' ').trim();
                        const want = text.replace(/\\s+/g, ' ').trim();
                        if (now === want) return;
                        window.__overaiEditing = true;
                        setTimeout(() => { window.__overaiEditing = false; }, 400);
                        try {
                            el.focus();
                            const range = document.createRange();
                            range.selectNodeContents(el);
                            const sel = window.getSelection();
                            sel.removeAllRanges();
                            sel.addRange(range);
                            const dt = new DataTransfer();
                            dt.setData('text/plain', text);
                            el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
                        } catch (e) {}
                        setTimeout(() => {
                            const after = (el.innerText || '').replace(/\\s+/g, ' ').trim();
                            if (after !== want) window.__overaiFallbackSet(el, text);
                        }, 60);
                    }, 60);
                }
            };

            window.__overaiFallbackSet = function(el, text) {
                const isField = el.tagName === 'TEXTAREA' || el.tagName === 'INPUT';
                if (isField) {
                    const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
                    const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
                    setter.call(el, text);
                } else {
                    const p = document.createElement('p');
                    p.textContent = text;
                    el.replaceChildren(p);
                }
                el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: text }));
            };

            // Remember the box you click into yourself (real clicks only, not ours).
            if (!window.__overaiFocusHook) {
                window.__overaiFocusHook = true;
                document.addEventListener('focusin', (e) => {
                    if (!e.isTrusted || window.__overaiProgrammaticFocus) return;
                    const t = e.target;
                    if (t && (t.tagName === 'TEXTAREA' || t.isContentEditable)) {
                        const root = t.isContentEditable ? (t.closest('[contenteditable="true"]') || t) : t;
                        window.__overaiPreferred = root;
                    }
                }, true);
            }

            // Tell the app (terminal) which box is being used, once per change.
            window.__overaiReportTarget = function(el) {
                if (window.__overaiReported === el) return;
                window.__overaiReported = el;
                try {
                    const r = el.getBoundingClientRect();
                    const ph = el.getAttribute('placeholder') || el.getAttribute('data-placeholder') || el.getAttribute('aria-label') || '';
                    window.webkit.messageHandlers.debugHandler.postMessage(
                        el.tagName + (el.id ? '#' + el.id : '') + (el.name ? ' name=' + el.name : '') +
                        ' placeholder="' + ph.slice(0, 40) + '" at y=' + Math.round(r.top) + ' of ' + window.innerHeight +
                        (window.__overaiPreferred === el ? ' (the box you clicked)' : ''));
                } catch (e) {}
            };

            window.fillChatInput = function(text) {
                const el = window.findChatInput();
                if (!el) return false;
                window.__overaiReportTarget(el);
                const current = (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') ? el.value : el.innerText;
                if ((current || '').trim() === (text || '').trim()) return true;
                window.setComposerText(el, text);
                // (Re)attach send-detection if the page swapped its composer (e.g. new chat)
                if (window.monitoredInput !== el) {
                    window.monitoredInput = el;
                    window.startInputMonitoring(el);
                }
                window.lastInputValue = text;
                return true;
            };

            // Describe editable boxes (printed to the terminal when none fits)
            window.__overaiDescribeCandidates = function() {
                const out = [];
                for (const el of document.querySelectorAll('textarea, [contenteditable="true"]')) {
                    const r = el.getBoundingClientRect();
                    if (r.width < 5 || r.height < 5) continue;
                    out.push(el.tagName + (el.id ? '#' + el.id : '') +
                        (el.getAttribute('aria-label') ? ' "' + el.getAttribute('aria-label').slice(0, 30) + '"' : '') +
                        ' ' + Math.round(r.width) + 'x' + Math.round(r.height) + '@y' + Math.round(r.top));
                }
                return out.slice(0, 8).join(' | ') || 'none';
            };

            // Monitor input field for when user sends message (field becomes empty)
            window.__overaiCheckSent = function(inputElement) {
                if (window.__overaiEditing) return;
                const read = () => (inputElement.tagName === 'TEXTAREA' || inputElement.tagName === 'INPUT')
                    ? inputElement.value : inputElement.innerText;
                const current = (read() || '').trim();
                if (window.lastInputValue.length > 5 && current.length <= 2) {
                    const before = window.lastInputValue;
                    clearTimeout(window.__overaiSentTimer);
                    // Only count it as "sent" if the box stays empty (editors briefly
                    // empty themselves while re-rendering).
                    window.__overaiSentTimer = setTimeout(() => {
                        if (!inputElement.isConnected || ((read() || '').trim().length <= 2 && !window.__overaiEditing)) {
                            console.log('[INPUT MONITOR] Message sent detected, notifying app...');
                            window.webkit.messageHandlers.inputClearedHandler.postMessage('cleared');
                        } else {
                            window.lastInputValue = before;
                        }
                    }, 600);
                }
                window.lastInputValue = current;
            };
            window.startInputMonitoring = function(inputElement) {
                // Use MutationObserver to detect changes
                const observer = new MutationObserver(() => window.__overaiCheckSent(inputElement));

                // Also listen to input events
                inputElement.addEventListener('input', () => window.__overaiCheckSent(inputElement));

                // Observe changes to the input element
                observer.observe(inputElement, {
                    characterData: true,
                    childList: true,
                    subtree: true,
                    attributes: true,
                    attributeFilter: ['value']
                });
            };

            // Focus the chat composer (used before pasting a screenshot).
            window.focusChatInput = function() {
                const el = window.findChatInput();
                if (!el) return false;
                window.__overaiReportTarget(el);
                window.__overaiProgrammaticFocus = true;
                el.focus();
                window.__overaiProgrammaticFocus = false;
                try {
                    if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') {
                        const n = el.value.length;
                        el.setSelectionRange(n, n);
                    } else {
                        const range = document.createRange();
                        range.selectNodeContents(el);
                        range.collapse(false);
                        const sel = window.getSelection();
                        sel.removeAllRanges();
                        sel.addRange(range);
                    }
                } catch (e) {}
                return true;
            };
        """
        autoFillUserScript = WKUserScript.alloc().initWithSource_injectionTime_forMainFrameOnly_(
            autoFillScript, WKUserScriptInjectionTimeAtDocumentEnd, True
        )
        user_content_controller.addUserScript_(autoFillUserScript)
        # Create status bar item with logo
        self.status_item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSSquareStatusItemLength)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        logo_white_path = os.path.join(script_dir, LOGO_WHITE_PATH)
        self.logo_white = NSImage.alloc().initWithContentsOfFile_(logo_white_path)
        self.logo_white.setSize_(NSSize(18, 18))
        logo_black_path = os.path.join(script_dir, LOGO_BLACK_PATH)
        self.logo_black = NSImage.alloc().initWithContentsOfFile_(logo_black_path)
        self.logo_black.setSize_(NSSize(18, 18))
        # Set the initial logo image based on the current appearance
        self.updateStatusItemImage()
        # Observe system appearance changes
        self.status_item.button().addObserver_forKeyPath_options_context_(
            self, "effectiveAppearance", NSKeyValueObservingOptionNew, STATUS_ITEM_CONTEXT
        )
        # Create status bar menu
        menu = NSMenu.alloc().init()

        # Show/Hide group
        show_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Show " + APP_TITLE, "showWindow:", "")
        show_item.setTarget_(self)
        show_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("rectangle.on.rectangle.angled", None))
        menu.addItem_(show_item)

        hide_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Hide " + APP_TITLE, "hideWindow:", "h")
        hide_item.setTarget_(self)
        hide_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("eye.slash", None))
        menu.addItem_(hide_item)

        menu.addItem_(NSMenuItem.separatorItem())

        # Navigation group
        home_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Home", "goToWebsite:", "g")
        home_item.setTarget_(self)
        home_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("house", None))
        menu.addItem_(home_item)

        clear_data_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Clear Web Cache", "clearWebViewData:", "")
        clear_data_item.setTarget_(self)
        clear_data_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("trash", None))
        menu.addItem_(clear_data_item)

        set_trigger_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Set New Trigger", "setTrigger:", "")
        set_trigger_item.setTarget_(self)
        set_trigger_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("bolt.fill", None))
        menu.addItem_(set_trigger_item)

        menu.addItem_(NSMenuItem.separatorItem())

        # Meeting Transcription group
        self.transcription_toggle_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Enable Interview Assistant", "toggleTranscription:", "")
        self.transcription_toggle_item.setTarget_(self)
        self.transcription_toggle_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("mic.fill", None))
        menu.addItem_(self.transcription_toggle_item)

        # Add mute toggle for when user is speaking
        self.mute_toggle_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("🎤 I'm Speaking (Mute Transcription)", "toggleMute:", "m")
        self.mute_toggle_item.setTarget_(self)
        self.mute_toggle_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("mic.slash", None))
        self.mute_toggle_item.setEnabled_(False)  # Disabled until transcription starts
        menu.addItem_(self.mute_toggle_item)

        screenshot_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Screenshot to Chat (⌘⇧1)", "takeScreenshot:", "")
        screenshot_item.setTarget_(self)
        screenshot_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("camera.fill", None))
        menu.addItem_(screenshot_item)

        menu.addItem_(NSMenuItem.separatorItem())

        collapse_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Collapse / Expand (double-click bar)", "toggleCollapsed:", "")
        collapse_item.setTarget_(self)
        collapse_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("capsule", None))
        menu.addItem_(collapse_item)

        reset_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Reset Window Position", "resetWindowPosition:", "")
        reset_item.setTarget_(self)
        reset_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("arrow.counterclockwise", None))
        menu.addItem_(reset_item)

        menu.addItem_(NSMenuItem.separatorItem())

        # Autolaunch group
        install_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Install Autolauncher", "install:", "")
        install_item.setTarget_(self)
        install_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("arrow.up.app", None))
        menu.addItem_(install_item)

        uninstall_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Uninstall Autolauncher", "uninstall:", "")
        uninstall_item.setTarget_(self)
        uninstall_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("arrow.down.app", None))
        menu.addItem_(uninstall_item)

        menu.addItem_(NSMenuItem.separatorItem())

        # Quit item
        quit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Quit", "terminate:", "q")
        quit_item.setTarget_(NSApp)
        quit_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("power", None))
        menu.addItem_(quit_item)

        # Set the menu for the status item
        self.status_item.setMenu_(menu)
        # Add resize observer
        NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
            self, 'windowDidResize:', NSWindowDidResizeNotification, self.window
        )
        # Add local mouse event monitor for left mouse down
        self.local_mouse_monitor = NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
            NSEventMaskLeftMouseDown,  # Monitor left mouse-down events
            self.handleLocalMouseEvent  # Handler method
        )
        # Create and store the event tap for key-down events
        self.eventTap = CGEventTapCreate(
            kCGHIDEventTap,
            kCGHeadInsertEventTap,
            kCGEventTapOptionDefault,
            CGEventMaskBit(kCGEventKeyDown),
            global_show_hide_listener(self),
            None
        )
        # Prompt for Accessibility if API is available
        if AXIsProcessTrustedWithOptions and kAXTrustedCheckOptionPrompt:
            AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})
        # Prompt for microphone permission when running via Python
        AVCaptureDevice.requestAccessForMediaType_completionHandler_(
            AVMediaTypeAudio,
            lambda granted: print("Microphone access granted:", granted)
        )
        if self.eventTap:
            # Create and add the run loop source
            self.eventTapSource = CFMachPortCreateRunLoopSource(None, self.eventTap, 0)
            CFRunLoopAddSource(CFRunLoopGetCurrent(), self.eventTapSource, kCFRunLoopCommonModes)
            CGEventTapEnable(self.eventTap, True)
        else:
            print("Failed to create event tap. Check Accessibility permissions.")
        # Load the custom launch trigger if the user set it.
        load_custom_launcher_trigger()
        
        # Initialize meeting detector and transcription service
        try:
            self.transcriptionService = TranscriptionService.alloc().init()
            if not self.transcriptionService:
                print("⚠️  Warning: Transcription service initialization failed. Meeting transcription will not be available.")
                print("   This might be due to locale issues. Transcription will be limited.")
                # Try to create a minimal transcription service that still works
                try:
                    # Create with just en-US locale
                    from Speech import SFSpeechRecognizer
                    recognizer = SFSpeechRecognizer.alloc().initWithLocale_("en-US")
                    if recognizer and recognizer.isAvailable():
                        # Service partially initialized, continue
                        print("   Speech recognition is available, continuing with limited functionality...")
                    else:
                        self.transcriptionService = None
                except:
                    self.transcriptionService = None
        except Exception as e:
            print(f"⚠️  Error initializing transcription service: {e}")
            import traceback
            traceback.print_exc()
            print("   Attempting to continue without full transcription features...")
            self.transcriptionService = None
        
        self.meetingDetector = MeetingDetector(callback=self.onMeetingStatusChanged)
        
        # Start meeting detection polling (check every 2 seconds)
        self.meetingCheckTimer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            2.0,  # interval
            self,  # target
            "checkMeetingStatus:",  # selector
            None,  # userInfo
            True  # repeats
        )
        
        # Turn the Interview Assistant on automatically at launch
        if AUTO_START_TRANSCRIPTION and self.transcriptionService:
            AppHelper.callLater(1.0, self._autoEnableTranscription)

        # Set the delegate of the window to this parent application.
        self.window.setDelegate_(self)
        # Make sure this window is shown and focused.
        self.showWindow_(None)

    # Logic to show the overlay, make it the key window, and focus on the typing area.
    def showWindow_(self, sender):
        was_hidden = NSApp.isHidden() or not self.window.isVisible()
        self._fadeToken += 1
        # Unhide and activate the app
        NSApp.unhide_(None)
        NSApp.activateIgnoringOtherApps_(True)
        if was_hidden:
            self.window.setAlphaValue_(0.0)
        # Bring window to front
        self.window.orderFront_(None)
        self.window.makeKeyAndOrderFront_(None)
        if was_hidden or self.window.alphaValue() < 1.0:
            self._fadeWindow(1.0)
        # Re-enable event tap when showing overlay
        if self.eventTap:
            CGEventTapEnable(self.eventTap, True)
        # Focus the message box
        if not self.isCollapsed:
            self.webview.evaluateJavaScript_completionHandler_(
                "window.focusChatInput ? window.focusChatInput() : (document.querySelector('textarea') && document.querySelector('textarea').focus());", None
            )

    # Hide the overlay (fades out) and allow focus to return to the previous app.
    def hideWindow_(self, sender):
        # Do not disable event tap when hiding overlay, so the global hotkey remains active
        self._fadeToken += 1
        token = self._fadeToken

        def done():
            if token == self._fadeToken:
                NSApp.hide_(None)
                self.window.setAlphaValue_(1.0)
        self._fadeWindow(0.0, done)
    
    # Go to the default landing website for the overlay (in case accidentally navigated away).
    def goToWebsite_(self, sender):
        url = NSURL.URLWithString_(WEBSITE)
        request = NSURLRequest.requestWithURL_(url)
        self.webview.loadRequest_(request)
    
    # Clear the webview cache data (in case cookies cause errors).
    def clearWebViewData_(self, sender):
        dataStore = self.webview.configuration().websiteDataStore()
        dataTypes = WKWebsiteDataStore.allWebsiteDataTypes()
        dataStore.removeDataOfTypes_modifiedSince_completionHandler_(
            dataTypes,
            NSDate.distantPast(),
            lambda: print("Data cleared")
        )

    # Go to the default landing website for the overlay (in case accidentally navigated away).
    def install_(self, sender):
        if install_startup():
            # Exit the current process since a new one will launch.
            print("Installation successful, exiting.", flush=True)
            NSApp.terminate_(None)
        else:
            print("Installation unsuccessful.", flush=True)

    # Go to the default landing website for the overlay (in case accidentally navigated away).
    def uninstall_(self, sender):
        if uninstall_startup():
            NSApp.hide_(None)

    # Handle the 'Set Trigger' menu item click.
    def setTrigger_(self, sender):
        set_custom_launcher_trigger(self)

    # For capturing key commands while the key window (in focus).
    def keyDown_(self, event):
        modifiers = event.modifierFlags()
        key_command = modifiers & NSCommandKeyMask
        key_alt = modifiers & NSAlternateKeyMask
        key_shift = modifiers & NSShiftKeyMask
        key_control = modifiers & NSControlKeyMask
        key = event.charactersIgnoringModifiers()
        # Command (NOT alt)
        if (key_command or key_control) and (not key_alt):
            # Select all
            if key == 'a':
                self.window.firstResponder().selectAll_(None)
            # Copy
            elif key == 'c':
                self.window.firstResponder().copy_(None)
            # Cut
            elif key == 'x':
                self.window.firstResponder().cut_(None)
            # Paste
            elif key == 'v':
                self.window.firstResponder().paste_(None)
            # Hide
            elif key == 'h':
                self.hideWindow_(None)
            # Quit
            elif key == 'q':
                NSApp.terminate_(None)
            # # Undo (causes crash for some reason)
            # elif key == 'z':
            #     self.window.firstResponder().undo_(None)

    # Handler for capturing a click-and-drag event when not already the key window.
    @objc.python_method
    def handleLocalMouseEvent(self, event):
        if event.window() == self.window and not self.window.isKeyWindow():
            self.showWindow_(None)
        return event  # let the bar/buttons/page handle the click normally

    # Handler for when the window resizes (adjusts the drag area).
    def windowDidResize_(self, notification):
        self._layoutChrome()

    # Handler for setting the background color based on the web page background color.
    def userContentController_didReceiveScriptMessage_(self, userContentController, message):
        if message.name() == "backgroundColorHandler":
            bg_color_str = message.body()
            # Convert CSS color to NSColor (assuming RGB for simplicity)
            if bg_color_str.startswith("rgb") and ("(" in bg_color_str) and (")" in bg_color_str):
                rgb_values = [float(val) for val in bg_color_str[bg_color_str.index("(")+1:bg_color_str.index(")")].split(",")]
                r, g, b = [val / 255.0 for val in rgb_values[:3]]
                color = NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, 1.0)
                self.drag_area.setBackgroundColor_(color)

        elif message.name() == "debugHandler":
            print(f"[CHAT INPUT] Writing into: {message.body()}")

        elif message.name() == "inputClearedHandler":
            # User sent a message (input field cleared), manually restart transcription
            # Debounce: ignore if we just restarted within the last 2 seconds
            now = NSDate.date()
            if self.lastManualRestartTime:
                time_since_last = now.timeIntervalSinceDate_(self.lastManualRestartTime)
                if time_since_last < 2.0:
                    print(f"[APP] Ignoring duplicate message sent detection ({time_since_last:.1f}s ago)")
                    return

            print("[APP] Message sent detected - restarting transcription to clear buffer")
            self.lastManualRestartTime = now
            if self.transcriptionService and self.transcriptionService.isTranscribing:
                self.transcriptionService.manualRestart()

    # Logic for checking what color the logo in the status bar should be, and setting appropriate logo.
    def updateStatusItemImage(self):
        appearance = self.status_item.button().effectiveAppearance()
        if appearance.bestMatchFromAppearancesWithNames_([NSAppearanceNameAqua, NSAppearanceNameDarkAqua]) == NSAppearanceNameDarkAqua:
            self.status_item.button().setImage_(self.logo_white)
        else:
            self.status_item.button().setImage_(self.logo_black)

    # Observer that is triggered whenever the color of the status bar logo might need to be updated.
    def observeValueForKeyPath_ofObject_change_context_(self, keyPath, object, change, context):
        if context == STATUS_ITEM_CONTEXT and keyPath == "effectiveAppearance":
            self.updateStatusItemImage()

    # System triggered appearance changes that might affect logo color.
    def appearanceDidChange_(self, notification):
        # Update the logo image when the system appearance changes
        self.updateStatusItemImage()
    # Handler to switch AI service based on dropdown selection
    def aiServiceChanged_(self, sender):
        self._fillProblemReported = None
        selected_service = sender.titleOfSelectedItem()
        url = NSURL.URLWithString_(AI_SERVICES[selected_service])
        request = NSURLRequest.requestWithURL_(url)
        self.webview.loadRequest_(request)
    # Increase overlay transparency
    def increaseTransparency_(self, sender):
        self._applyGlass(self.glassLevel + 0.1)
        self.glass_slider.setDoubleValue_(self.glassLevel)

    # Decrease overlay transparency
    def decreaseTransparency_(self, sender):
        self._applyGlass(self.glassLevel - 0.1)
        self.glass_slider.setDoubleValue_(self.glassLevel)

    # Automatically grant microphone permission requests from the webview
    def webView_requestMediaCapturePermissionForOrigin_initiatedByFrame_type_decisionListener_(self, webView, origin, frame, mediaType, listener):
        # Grant all media capture requests (e.g., microphone)
        listener.grant()
    
    # Meeting detection and transcription methods
    def checkMeetingStatus_(self, timer):
        """Called by timer to check meeting status periodically."""
        if self.meetingDetector:
            self.meetingDetector.check_and_notify()
    
    @objc.python_method
    def onMeetingStatusChanged(self, is_meeting_active):
        """Callback when meeting status changes."""
        print(f"Meeting status changed: {is_meeting_active}")
        if is_meeting_active:
            meeting_app = self.meetingDetector.get_active_meeting_app()
            if meeting_app:  # Only log if actually detected
                print(f"Meeting detected: {meeting_app}")
            # Auto-start transcription if enabled
            if self.isTranscriptionEnabled and self.transcriptionService:
                if not self.transcriptionService.isTranscribing:
                    print("Starting transcription for meeting...")
                    self.transcriptionService.startTranscription(self.onTranscriptionResult, self.onTranscriptionReset)
        else:
            # Stop transcription when meeting ends (unless the assistant is switched on,
            # in which case it keeps listening)
            if self.isTranscriptionEnabled:
                return
            if self.transcriptionService and self.transcriptionService.isTranscribing:
                print("Stopping transcription (meeting ended).")
                self.transcriptionService.stopTranscription()
    
    def toggleMute_(self, sender):
        """Toggle mute when user is speaking."""
        self.isTranscriptionMuted = not self.isTranscriptionMuted
        AppHelper.callAfter(self._updateStatusDot)
        # Stop feeding audio to the recognizer while muted
        if self.transcriptionService:
            self.transcriptionService.setMuted(self.isTranscriptionMuted)

        if self.isTranscriptionMuted:
            self.mute_toggle_item.setTitle_("✅ I'm Speaking (Transcription Muted)")
            self.mute_toggle_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("mic.slash.fill", None))
            print("🔇 [MUTE] Transcription muted - your voice won't be captured")
        else:
            self.mute_toggle_item.setTitle_("🎤 I'm Speaking (Mute Transcription)")
            self.mute_toggle_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("mic.slash", None))
            print("🔊 [UNMUTE] Transcription active - capturing interviewer")

    def toggleTranscription_(self, sender):
        """Toggle interview assistant transcription on/off."""
        self.isTranscriptionEnabled = not self.isTranscriptionEnabled
        AppHelper.callAfter(self._updateStatusDot)

        if self.isTranscriptionEnabled:
            self.transcription_toggle_item.setTitle_("Disable Interview Assistant")
            self.transcription_toggle_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("mic.slash.fill", None))
            self.mute_toggle_item.setEnabled_(True)  # Enable mute button
            print("🎯 Interview Assistant enabled - Ready to capture interviewer questions")
            print("💡 TIP: Press ⌘+M when YOU are speaking to mute transcription")
            # Start transcription immediately (don't wait for meeting detection)
            # This allows manual testing without needing a meeting app
            if self.transcriptionService:
                if not self.transcriptionService.isTranscribing:
                    print("Starting transcription...")
                    try:
                        self.transcriptionService.startTranscription(self.onTranscriptionResult, self.onTranscriptionReset)
                        # Only print success if actually transcribing
                        if self.transcriptionService and self.transcriptionService.isTranscribing:
                            print("✅ Transcription started successfully!")
                            print("   📢 Now speak or play audio - it should appear in the chat input field!")
                        else:
                            print("⚠️  Transcription may not have started properly. Check terminal for warnings.")
                    except Exception as e:
                        print(f"❌ Error starting transcription: {e}")
                        print("   Make sure:")
                        print("   - Microphone permission is granted")
                        print("   - Speech Recognition permission is granted")
                        import traceback
                        traceback.print_exc()
            else:
                print("❌ Transcription service not available. Cannot start transcription.")
                print("   Check terminal for initialization errors.")
        else:
            self.transcription_toggle_item.setTitle_("Enable Interview Assistant")
            self.transcription_toggle_item.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("mic.fill", None))
            self.mute_toggle_item.setEnabled_(False)  # Disable mute button
            self.isTranscriptionMuted = False  # Reset mute state
            if self.transcriptionService:
                self.transcriptionService.setMuted(False)
            # Clear accumulated text
            self.lastTranscribedText = ""
            self.accumulatedTranscribedText = ""
            print("Interview Assistant disabled.")
            # Stop transcription if running
            if self.transcriptionService and self.transcriptionService.isTranscribing:
                self.transcriptionService.stopTranscription()
    
    @objc.python_method
    def onTranscriptionResult(self, text):
        """Called with the whole transcript so far (live text + corrected sentences)."""
        if self.isTranscriptionMuted or text is None:
            return
        text = text.strip()
        if text == self.lastTranscribedText:
            return
        self.lastTranscribedText = text
        # Skipped for a moment while a screenshot is being pasted, so focus isn't stolen
        if getattr(self, "_pasteInProgressUntil", 0) > time.time():
            return
        if text:
            print(f"📝 [INTERVIEWER]: {text}")
            self.autoFillChatInput(text)

    @objc.python_method
    def onTranscriptionReset(self):
        """Callback when transcription is reset (user sent message)."""
        print(f"[APP] Transcription reset - clearing for new input")
        # Reset both last and accumulated text
        self.lastTranscribedText = ""
        self.accumulatedTranscribedText = ""

        # Clear the input field for fresh start
        self.clearChatInput()
    
    @objc.python_method
    def autoFillChatInput(self, text):
        """Fill the chat input field with the transcribed text."""
        if not self.webview:
            return

        # Escape JavaScript string properly
        escaped_text = text.replace('\\', '\\\\').replace("'", "\\'").replace('"', '\\"').replace('\n', ' ').replace('\r', ' ')

        # Inject JavaScript to fill the input field
        js_code = f"window.fillChatInput ? window.fillChatInput('{escaped_text}') : 'not-loaded';"
        self.webview.evaluateJavaScript_completionHandler_(js_code, self._onFillResult)

    @objc.python_method
    def _onFillResult(self, result, error):
        if result is True or result == 1:
            self._fillProblemReported = None
            return
        host = ""
        try:
            host = str(self.webview.URL().host() or "")
        except Exception:
            pass
        if getattr(self, "_fillProblemReported", None) == host:
            return
        self._fillProblemReported = host
        if result == "not-loaded":
            print(f"[CHAT INPUT] {host}: page still loading - will fill when ready")
            return
        print(f"[CHAT INPUT] ⚠️  No message box found on {host}. Click once inside the message box to choose it.")
        self.webview.evaluateJavaScript_completionHandler_(
            "window.__overaiDescribeCandidates ? window.__overaiDescribeCandidates() : ''",
            lambda r, e: print(f"[CHAT INPUT] Boxes on page: {r}") if r else None,
        )

    @objc.python_method
    def clearChatInput(self):
        """Clear the chat input field."""
        if not self.webview:
            return

        # Use the same fillChatInput function with empty string
        js_code = "window.fillChatInput('');"
        self.webview.evaluateJavaScript_completionHandler_(js_code, None)

    # ------------------------------------------------------------------
    # Silent screenshot to chat
    # ------------------------------------------------------------------

    # Button, menu item and Command+Shift+1 all land here.
    def takeScreenshot_(self, sender):
        if self.isCapturingScreenshot:
            return
        if not has_screen_capture_permission(prompt=True):
            print("📷 [SCREENSHOT] Screen Recording permission is needed.")
            print("   Allow it in System Settings → Privacy & Security → Screen & System Audio Recording")
            print("   (for this app, or Terminal if you launch it from there), then restart OverAI.")
            self._flashScreenshotButton("exclamationmark.triangle.fill")
            return
        self.isCapturingScreenshot = True
        print("📷 [SCREENSHOT] Capturing screen silently...")
        capture_screen_silently(self._onScreenshotCaptured)

    @objc.python_method
    def _onScreenshotCaptured(self, png_bytes, error):
        self.isCapturingScreenshot = False
        if not png_bytes:
            print(f"📷 [SCREENSHOT] Failed: {error}")
            self._flashScreenshotButton("exclamationmark.triangle.fill")
            return
        print(f"📷 [SCREENSHOT] Captured ({len(png_bytes) // 1024} KB) - attaching to chat")
        self._attachImageToChat(NSData.dataWithBytes_length_(png_bytes, len(png_bytes)))
        self._flashScreenshotButton("checkmark.circle.fill")

    @objc.python_method
    def _attachImageToChat(self, png_data):
        """Attach the image by pasting it into the chat box, like ⌘V would.

        The image goes through the clipboard, and whatever was on the
        clipboard before is put back afterwards.
        """
        pasteboard = NSPasteboard.generalPasteboard()
        saved_items = self._snapshotPasteboard(pasteboard)
        pasteboard.clearContents()
        pasteboard.setData_forType_(png_data, NSPasteboardTypePNG)
        our_change_count = pasteboard.changeCount()

        self._pasteInProgressUntil = time.time() + 1.5
        # The overlay must be key for the paste to reach the page.
        self.showWindow_(None)
        self.window.makeFirstResponder_(self.webview)
        self.webview.evaluateJavaScript_completionHandler_(
            "window.focusChatInput ? window.focusChatInput() : false;", None
        )
        AppHelper.callLater(0.25, self._pasteIntoWebView)
        AppHelper.callLater(2.0, self._restorePasteboard, saved_items, our_change_count)

    @objc.python_method
    def _pasteIntoWebView(self):
        if not NSApp.sendAction_to_from_("paste:", None, self):
            self.webview.paste_(None)

    @objc.python_method
    def _snapshotPasteboard(self, pasteboard):
        saved = []
        try:
            for item in (pasteboard.pasteboardItems() or []):
                copy = NSPasteboardItem.alloc().init()
                for data_type in item.types():
                    data = item.dataForType_(data_type)
                    if data is not None:
                        copy.setData_forType_(data, data_type)
                saved.append(copy)
        except Exception as e:
            print(f"[SCREENSHOT] Could not save clipboard contents: {e}")
        return saved

    @objc.python_method
    def _restorePasteboard(self, saved_items, our_change_count):
        pasteboard = NSPasteboard.generalPasteboard()
        # If you copied something else in the meantime, leave it alone.
        if pasteboard.changeCount() != our_change_count:
            return
        pasteboard.clearContents()
        if saved_items:
            pasteboard.writeObjects_(saved_items)

    @objc.python_method
    def _flashScreenshotButton(self, symbol_name):
        button = self.screenshot_button
        if button is None:
            return
        button.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol_name, None))
        AppHelper.callLater(1.2, lambda: button.setImage_(
            NSImage.imageWithSystemSymbolName_accessibilityDescription_("camera.fill", None)
        ))

    @objc.python_method
    def _autoEnableTranscription(self):
        """Switch the Interview Assistant on at launch (same as clicking the menu item)."""
        if not self.isTranscriptionEnabled:
            print("🎯 Interview Assistant starts automatically (AUTO_START_TRANSCRIPTION in constants.py)")
            self.toggleTranscription_(None)

    # ------------------------------------------------------------------
    # Window chrome: layout, glass, collapse, snapping, keyboard moving
    # ------------------------------------------------------------------

    @objc.python_method
    def _makeBarButton(self, symbol, action, tooltip):
        image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol, tooltip)
        button = NSButton.buttonWithImage_target_action_(image, self, action)
        button.setBezelStyle_(NSBezelStyleRecessed)
        button.setShowsBorderOnlyWhileMouseInside_(True)  # highlight on hover
        button.setImagePosition_(NSImageOnly)
        button.setContentTintColor_(NSColor.secondaryLabelColor())
        button.setToolTip_(tooltip)
        button.setFrame_(NSMakeRect(0, 0, 26, 24))
        return button

    @objc.python_method
    def _layoutChrome(self):
        bounds = self.window.contentView().bounds()
        w, h = bounds.size.width, bounds.size.height
        H = DRAG_AREA_HEIGHT
        self.drag_area.setFrame_(NSMakeRect(0, h - H, w, H))
        by = (H - 24) / 2
        self.close_button.setFrameOrigin_(NSMakePoint(6, by))
        self.collapse_button.setFrameOrigin_(NSMakePoint(w - 32, by))
        self.screenshot_button.setFrameOrigin_(NSMakePoint(w - 60, by))
        collapsed = self.isCollapsed
        for view in (self.ai_selector, self.glass_slider, self.grip_view, self.webview, self.resize_grip):
            view.setHidden_(collapsed)
        self.title_label.setHidden_(not collapsed)
        if collapsed:
            self.status_dot.setFrameOrigin_(NSMakePoint(38, (H - 9) / 2))
            self.title_label.sizeToFit()
            lh = self.title_label.frame().size.height
            self.title_label.setFrameOrigin_(NSMakePoint(54, (H - lh) / 2))
            self.collapse_button.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("chevron.down", "Expand"))
            self.collapse_button.setToolTip_("Expand (or double-click the bar)")
            return
        self.collapse_button.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_("chevron.up", "Collapse"))
        self.collapse_button.setToolTip_("Collapse (or double-click the bar)")
        self.ai_selector.setFrame_(NSMakeRect(34, (H - 22) / 2, 128, 22))
        self.status_dot.setFrameOrigin_(NSMakePoint(170, (H - 9) / 2))
        slider_w = 80
        self.glass_slider.setFrame_(NSMakeRect(w - 66 - slider_w, (H - 18) / 2, slider_w, 18))
        # Grip in the middle, only if there's room between the left and right controls
        left_end, right_start = 185, w - 66 - slider_w - 6
        self.grip_view.setFrame_(NSMakeRect((w - 40) / 2, (H - 20) / 2, 40, 20))
        self.grip_view.setHidden_(right_start - left_end < 50)
        self.webview.setFrame_(NSMakeRect(0, 0, w, h - H))
        self.resize_grip.setFrameOrigin_(NSMakePoint(w - 16, 0))

    def statusTimerFired_(self, timer):
        self._updateStatusDot()

    @objc.python_method
    def _updateStatusDot(self):
        if not getattr(self, "status_dot", None):
            return
        service = self.transcriptionService
        if not self.isTranscriptionEnabled:
            state = "off"
        elif self.isTranscriptionMuted:
            state = "muted"
        elif service is not None and service.isTranscribing and service.audioSource:
            state = "listening"
        elif service is not None and getattr(service, "systemAudioError", None):
            state = "error"
        else:
            state = "starting"
        self.status_dot.setState_(state)

    # Transparency slider
    def glassChanged_(self, sender):
        self._applyGlass(float(sender.doubleValue()))

    @objc.python_method
    def _applyGlass(self, level, save=True):
        level = min(1.0, max(0.3, level))
        self.glassLevel = level
        self.tint_view.level = level
        self.tint_view.setNeedsDisplay_(True)
        see_through = level < 0.98
        self.webview.evaluateJavaScript_completionHandler_(
            f"window.__overaiSetGlass ? window.__overaiSetGlass({'true' if see_through else 'false'}) : null", None
        )
        if save:
            try:
                NSUserDefaults.standardUserDefaults().setDouble_forKey_(level, GLASS_DEFAULTS_KEY)
            except Exception:
                pass

    # Collapse to a small pill / expand back
    def toggleCollapsed_(self, sender):
        f = self.window.frame()
        top = f.origin.y + f.size.height
        if not self.isCollapsed:
            self._expandedFrame = f
            self.isCollapsed = True
            self.window.setMinSize_(NSMakeSize(COLLAPSED_WIDTH, DRAG_AREA_HEIGHT))
            self.window.setMaxSize_(NSMakeSize(COLLAPSED_WIDTH, DRAG_AREA_HEIGHT))
            self._layoutChrome()
            self.window.setFrame_display_animate_(
                NSMakeRect(f.origin.x, top - DRAG_AREA_HEIGHT, COLLAPSED_WIDTH, DRAG_AREA_HEIGHT), True, True)
        else:
            ef = self._expandedFrame
            w = ef.size.width if ef else DEFAULT_WINDOW_SIZE[0]
            h = ef.size.height if ef else DEFAULT_WINDOW_SIZE[1]
            self.isCollapsed = False
            self.window.setMaxSize_(NSMakeSize(100000, 100000))
            self.window.setMinSize_(NSMakeSize(320, 240))
            self.window.setFrame_display_animate_(NSMakeRect(f.origin.x, top - h, w, h), True, True)
            self._ensureOnScreen()
            self._layoutChrome()

    # Magnetic edges and corners while dragging (called by the top bar)
    @objc.python_method
    def snapOrigin(self, x, y, size, mouse):
        screen = None
        for s in NSScreen.screens():
            if NSPointInRect(mouse, s.frame()):
                screen = s
                break
        screen = screen or self.window.screen() or NSScreen.mainScreen()
        if screen is None:
            return x, y
        vf = screen.visibleFrame()
        left = vf.origin.x + SCREEN_MARGIN
        right = vf.origin.x + vf.size.width - size.width - SCREEN_MARGIN
        bottom = vf.origin.y + SCREEN_MARGIN
        top = vf.origin.y + vf.size.height - size.height - SCREEN_MARGIN
        center_x = vf.origin.x + (vf.size.width - size.width) / 2
        if abs(x - left) < SNAP_DISTANCE:
            x = left
        elif abs(x - right) < SNAP_DISTANCE:
            x = right
        elif abs(x - center_x) < SNAP_DISTANCE / 2:
            x = center_x
        if abs(y - top) < SNAP_DISTANCE:
            y = top
        elif abs(y - bottom) < SNAP_DISTANCE:
            y = bottom
        return x, y

    # Control+Option+arrows: jump to that edge; +Shift: nudge; Control+Option+C: center
    @objc.python_method
    def moveWindowWithKey(self, keycode, nudge):
        if not self.window.isVisible() or NSApp.isHidden():
            return False
        f = self.window.frame()
        screen = self.window.screen() or NSScreen.mainScreen()
        vf = screen.visibleFrame()
        x, y = f.origin.x, f.origin.y
        step = 40
        left = vf.origin.x + SCREEN_MARGIN
        right = vf.origin.x + vf.size.width - f.size.width - SCREEN_MARGIN
        bottom = vf.origin.y + SCREEN_MARGIN
        top = vf.origin.y + vf.size.height - f.size.height - SCREEN_MARGIN
        if keycode == 123:      # left
            x = max(left, x - step) if nudge else left
        elif keycode == 124:    # right
            x = min(right, x + step) if nudge else right
        elif keycode == 126:    # up
            y = min(top, y + step) if nudge else top
        elif keycode == 125:    # down
            y = max(bottom, y - step) if nudge else bottom
        elif keycode == 8:      # c
            x = vf.origin.x + (vf.size.width - f.size.width) / 2
            y = vf.origin.y + (vf.size.height - f.size.height) / 2
        else:
            return False
        self.window.setFrame_display_animate_(NSMakeRect(x, y, f.size.width, f.size.height), True, True)
        return True

    @objc.python_method
    def _ensureOnScreen(self):
        f = self.window.frame()
        for s in NSScreen.screens():
            if NSIntersectsRect(f, s.visibleFrame()):
                inter = NSIntersectionRect(f, s.visibleFrame())
                if inter.size.width > 80 and inter.size.height > 30:
                    return
        self.resetWindowPosition_(None)

    def resetWindowPosition_(self, sender):
        if getattr(self, "isCollapsed", False):
            self.toggleCollapsed_(None)
        screen = NSScreen.mainScreen()
        vf = screen.visibleFrame()
        w, h = DEFAULT_WINDOW_SIZE
        self.window.setFrame_display_animate_(
            NSMakeRect(vf.origin.x + (vf.size.width - w) / 2, vf.origin.y + (vf.size.height - h) / 2, w, h),
            True, sender is not None)

    @objc.python_method
    def _fadeWindow(self, to_alpha, completion=None):
        def changes(context):
            context.setDuration_(0.15)
            self.window.animator().setAlphaValue_(to_alpha)
        NSAnimationContext.runAnimationGroup_completionHandler_(changes, completion)

    # Page finished loading (also after switching AI service): re-apply glass and
    # put the current transcript into the new page's message box.
    def webView_didFinishNavigation_(self, webView, navigation):
        AppHelper.callLater(0.8, self._afterPageLoad)

    @objc.python_method
    def _afterPageLoad(self):
        self._fillProblemReported = None
        self._applyGlass(self.glassLevel, save=False)
        if self.isTranscriptionEnabled and self.lastTranscribedText:
            self.autoFillChatInput(self.lastTranscribedText)
