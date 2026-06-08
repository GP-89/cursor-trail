#!/usr/bin/env python3
"""
cursor_trail.py — a colorful, shape-aware glow trail for the macOS cursor.

The trail mirrors the live system cursor (arrow, I-beam, pointing hand, resize
arrows, …), cycles through rainbow colors, and works across every display.

Run:   python3 cursor_trail.py            (Ctrl-C to quit)
       python3 cursor_trail.py --help     (all options)
"""

import argparse
import signal
import colorsys
from Foundation import (
    NSObject, NSTimer, NSMakeRect, NSMakeSize, NSZeroRect,
    NSNotificationCenter,
)
from AppKit import (
    NSApplication, NSWindow, NSView, NSColor, NSBezierPath, NSCursor,
    NSScreen, NSEvent, NSFloatingWindowLevel,
    NSBorderlessWindowMask, NSBackingStoreBuffered,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorStationary,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSApplicationActivationPolicyAccessory,
    NSShadow, NSGraphicsContext, NSCompositingOperationSourceOver,
)

DEFAULT_LENGTH = 30      # number of cursor copies in the trail
DEFAULT_SPEED  = 0.004   # rainbow hue advance per frame
DEFAULT_FPS    = 60      # redraw rate


def screens_union():
    """Bounding rect covering every attached display, in global coords."""
    frames = [s.frame() for s in NSScreen.screens()]
    min_x = min(f.origin.x for f in frames)
    min_y = min(f.origin.y for f in frames)
    max_x = max(f.origin.x + f.size.width  for f in frames)
    max_y = max(f.origin.y + f.size.height for f in frames)
    return NSMakeRect(min_x, min_y, max_x - min_x, max_y - min_y)


def current_cursor():
    """The cursor the system is currently showing (arrow, I-beam, hand, …).

    Returns (image, hotspot_x, hotspot_y), or None if it can't be read.
    """
    cur = NSCursor.currentSystemCursor() or NSCursor.arrowCursor()
    img = cur.image()
    if img is None:
        return None
    hot = cur.hotSpot()
    return img, hot.x, hot.y


class TrailView(NSView):
    # State (_trail) is assigned by the delegate after alloc/init.

    def isOpaque(self):
        return False

    def drawRect_(self, dirty):
        NSColor.clearColor().set()
        NSBezierPath.fillRect_(self.bounds())

        trail = getattr(self, '_trail', [])
        n = len(trail)
        if not n:
            return

        # This window covers one display, whose global origin may be negative
        # (displays left of / below the primary). Trail points are global, so
        # shift them into this view's local coordinates.
        win_origin = self.window().frame().origin
        ox, oy = win_origin.x, win_origin.y

        for i, (x, y, h, img, hx, hy) in enumerate(trail):
            x, y  = x - ox, y - oy
            t     = (i + 1) / n                 # 0 = oldest, 1 = newest
            scale = 0.4 + 0.6 * t               # shrink toward the tail
            w, ih = img.size().width, img.size().height
            sw, sh = w * scale, ih * scale

            # Anchor the image so its hotspot sits on the mouse point.
            # hotSpot is top-left/y-down; the view is bottom-left/y-up.
            px = x - hx * scale
            py = y - (ih - hy) * scale
            rect = NSMakeRect(px, py, sw, sh)

            rr, g, b = colorsys.hsv_to_rgb(h % 1.0, 0.7, 1.0)

            ctx = NSGraphicsContext.currentContext()
            ctx.saveGraphicsState()
            glow = NSShadow.alloc().init()
            glow.setShadowColor_(
                NSColor.colorWithRed_green_blue_alpha_(rr, g, b, t)
            )
            glow.setShadowBlurRadius_(16.0 * t)
            glow.setShadowOffset_(NSMakeSize(0, 0))
            glow.set()
            img.drawInRect_fromRect_operation_fraction_(
                rect, NSZeroRect, NSCompositingOperationSourceOver, t
            )
            ctx.restoreGraphicsState()


class AppDelegate(NSObject):
    def applicationDidFinishLaunching_(self, _):
        self._hue     = 0.0
        self._trail   = []        # shared by every per-display view
        self._windows = []
        self._views   = []
        self.buildWindows()

        # Rebuild when displays are added/removed/rearranged.
        NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
            self, 'screensChanged:',
            'NSApplicationDidChangeScreenParametersNotification', None
        )

        fps = getattr(self, '_cfg_fps', DEFAULT_FPS)
        self._timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0 / fps, self, 'tick:', None, True
        )
        print("Glow trail active across all displays — Ctrl-C to quit.", flush=True)

    def buildWindows(self):
        # One borderless overlay window per display — a single window can't
        # span monitors when "Displays have separate Spaces" is enabled.
        for w in self._windows:
            w.orderOut_(None)
        self._windows = []
        self._views   = []

        for screen in NSScreen.screens():
            win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                screen.frame(), NSBorderlessWindowMask, NSBackingStoreBuffered, False
            )
            win.setLevel_(NSFloatingWindowLevel + 1)
            win.setOpaque_(False)
            win.setBackgroundColor_(NSColor.clearColor())
            win.setIgnoresMouseEvents_(True)
            win.setCollectionBehavior_(
                NSWindowCollectionBehaviorCanJoinAllSpaces  |
                NSWindowCollectionBehaviorStationary        |
                NSWindowCollectionBehaviorIgnoresCycle
            )

            view = TrailView.alloc().initWithFrame_(win.contentView().bounds())
            view._trail = self._trail        # all views share one trail list
            win.setContentView_(view)
            win.makeKeyAndOrderFront_(None)

            self._windows.append(win)
            self._views.append(view)

    def screensChanged_(self, _):
        self.buildWindows()

    def tick_(self, _):
        cur = current_cursor()
        if cur is None:
            return
        img, hx, hy = cur
        loc = NSEvent.mouseLocation()
        self._trail.append((loc.x, loc.y, self._hue, img, hx, hy))
        if len(self._trail) > getattr(self, '_cfg_length', DEFAULT_LENGTH):
            self._trail.pop(0)
        self._hue = (self._hue + getattr(self, '_cfg_speed', DEFAULT_SPEED)) % 1.0
        for view in self._views:
            view.setNeedsDisplay_(True)


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        prog='cursor_trail.py',
        description='A colorful, shape-aware glow trail for the macOS cursor.',
    )
    p.add_argument('--length', type=int, default=DEFAULT_LENGTH, metavar='N',
                   help=f'number of cursor copies in the trail (default: {DEFAULT_LENGTH})')
    p.add_argument('--speed', type=float, default=DEFAULT_SPEED, metavar='F',
                   help=f'rainbow hue advance per frame (default: {DEFAULT_SPEED})')
    p.add_argument('--fps', type=int, default=DEFAULT_FPS, metavar='N',
                   help=f'redraw rate in frames per second (default: {DEFAULT_FPS})')
    args = p.parse_args(argv)
    if args.length < 1:
        p.error('--length must be at least 1')
    if args.fps < 1:
        p.error('--fps must be at least 1')
    return args


def main(argv=None):
    args = parse_args(argv)

    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)

    delegate = AppDelegate.alloc().init()
    delegate._cfg_length = args.length
    delegate._cfg_speed  = args.speed
    delegate._cfg_fps    = args.fps
    app.setDelegate_(delegate)

    signal.signal(signal.SIGINT, lambda *_: app.terminate_(None))
    app.run()


if __name__ == '__main__':
    main()
