"""Response box / game controller for the ratings (two buttons: "left" and "right").

Same mechanism as the neuromod video-game task (tasks/videogame.py): the controller is a
pyglet joystick (`pyglet.input.get_joysticks()`, `open()`, `joystick.buttons[i]`), its events
are pumped with `pyglet.app.platform_event_loop.step(0)`. If no joystick is found, a big
warning (with the list of detected devices) is printed and the keyboard is used instead, so the
same code runs on a laptop (default keys: c = left, a = right). `require_joystick=True` raises
an error instead (use it for real acquisitions).

    box = ResponseBox(buttons={"left": 4, "right": 5}, keys={"left": "i", "right": "o"})
    box.open(exp_win)             # in Task._setup
    held = box.poll()             # {"left": False, "right": True}: buttons held down NOW
    box.close()                   # in Task.unload

MULTIPLE CONTROLLERS: only ONE is used, the one at `joystick_index` (default 0 = the first
that pyglet lists; the order is decided by the OS, not by the USB port). The others are
ignored; a message names the one in use. If it is the wrong one, unplug the extra controller
or set `joystick_index=1`.

KEYBOARD KEYS of the practice gamepad (UNF pad), which acts as a keyboard:

    d-pad top = space   d-pad right = a   d-pad bottom = b   d-pad left = c
    right cluster: top = up arrow, left = left arrow, right = right arrow, bottom = down arrow

Default rating keys follow the physical layout of the d-pad (left = c, right = a). Any
of these can be given to `keys=`, using the pyglet names: "space", "a", "b", "c", "up",
"down", "left", "right". When you switch to the 4-button box, only edit `keys=` (or
`buttons=`) in the session file, e.g. keys={"left": "b", "right": "a"}.

Which button index is which button of YOUR box? Run the self-test and press each button:

    python src/shared/response_box.py

(With a controller it prints the button indices; without one it tests the keyboard keys.)

(`buttons` indices are those printed by the self-test; the neuromod gamepad uses
4 = left shoulder button and 5 = right shoulder button.)

The keyboard fallback does not replace PsychoPy's own key handling (it adds a
pyglet KeyStateHandler next to it), so Ctrl+C / Ctrl+N / Ctrl+Q keep working.
"""
import glob
import grp
import os
import sys
import time

import pyglet

DEFAULT_BUTTONS = {"left": 4, "right": 5}  # neuromod gamepad: 4 = "l", 5 = "r" in JOY_BUTTON_MAP
DEFAULT_KEYS = {"left": "c", "right": "a"}  # keyboard fallback: left/right of the gamepad d-pad


def _key_symbol(name):
    """'i' -> pyglet.window.key.I, 'left' -> LEFT, '1' -> _1."""
    from pyglet.window import key as pkey

    for candidate in (name.upper(), "_" + name):
        if hasattr(pkey, candidate):
            return getattr(pkey, candidate)
    raise ValueError(f"Unknown keyboard key {name!r} (use pyglet names such as 'i', 'left', '1')")


def _list_input_devices():
    """Lines describing what the computer currently sees (to spot a box plugged in somewhere
    unexpected). Linux only for the /dev part; every step is optional and never raises."""
    lines = []
    try:
        names = [d.name for d in pyglet.input.get_devices()]
        lines.append("pyglet sees: " + (", ".join(names) if names else "no input device"))
    except Exception:
        pass
    try:
        block = {}
        for raw in open("/proc/bus/input/devices").read().splitlines() + [""]:
            if not raw.strip():
                if block.get("name"):
                    lines.append(f"  {block['name']}  ->  {block.get('handlers', '')}")
                block = {}
            elif raw.startswith("N: Name="):
                block["name"] = raw.split("=", 1)[1].strip('"')
            elif raw.startswith("H: Handlers="):
                block["handlers"] = raw.split("=", 1)[1].strip()
        lines.insert(1, "Linux input devices (name -> handlers; a controller shows a 'jsN'):")
    except Exception:
        pass
    try:
        js = sorted(glob.glob("/dev/input/js*"))
        lines.append("/dev/input/js*: " + (", ".join(js) if js else "NONE (no controller node)"))
        groups = {grp.getgrgid(g).gr_name for g in os.getgroups()}
        lines.append(f"your user is {'' if 'input' in groups else 'NOT '}in the 'input' group")
    except Exception:
        pass
    return lines


def _warn_no_joystick(keys):
    bar = "!" * 70
    print(f"\n{bar}\n!! NO RESPONSE BOX / CONTROLLER FOUND -> USING THE KEYBOARD INSTEAD\n"
          f"!! Ratings: hold '{keys['left']}' (left) or '{keys['right']}' (right).\n{bar}")
    print("To diagnose:\n"
          "  1. Is the box plugged in (USB cable / hub)? Unplug and replug it.\n"
          "  2. Is a 'jsN' handler listed below? If not, the OS does not see it as a controller.\n"
          "  3. Permission: the user must be in the 'input' group.\n"
          "  4. Test alone:  python src/shared/response_box.py")
    for line in _list_input_devices():
        print("  " + line)
    print(bar + "\n")


class ResponseBox:
    def __init__(self, buttons=None, keys=None, joystick_index=0, require_joystick=False):
        self.buttons = dict(buttons or DEFAULT_BUTTONS)
        self.keys = dict(keys or DEFAULT_KEYS)
        for mapping in (self.buttons, self.keys):
            if set(mapping) != {"left", "right"}:
                raise ValueError(f"ResponseBox needs exactly 'left' and 'right', got {sorted(mapping)}")
        self.joystick_index = joystick_index
        self.require_joystick = require_joystick  # True = raise instead of using the keyboard
        self.device = None  # "joystick" or "keyboard", set by open()
        self._joystick = None
        self._keystate = None
        self._symbols = {}
        self._win = None

    def open(self, exp_win):
        if self.device is not None:  # already open
            return
        self._win = exp_win
        joysticks = pyglet.input.get_joysticks()
        if len(joysticks) > self.joystick_index:
            joystick = joysticks[self.joystick_index]
            joystick.open()
            if len(joysticks) > 1:
                names = [getattr(getattr(j, "device", None), "name", "unknown") for j in joysticks]
                print(f"[ResponseBox] WARNING: {len(joysticks)} controllers found {names}; "
                      f"using #{self.joystick_index} only (set joystick_index to change).")
            n_buttons = len(joystick.buttons)
            too_high = {r: i for r, i in self.buttons.items() if not 0 <= i < n_buttons}
            if too_high:
                joystick.close()
                raise ValueError(
                    f"This controller has {n_buttons} buttons (0-{n_buttons - 1}) but the "
                    f"mapping asks for {too_high}. Run 'python src/shared/response_box.py' "
                    "to see the index of each button."
                )
            self._joystick = joystick
            self.device = "joystick"
            name = getattr(getattr(joystick, "device", None), "name", "unknown")
            print(f"[ResponseBox] joystick '{name}': left = button {self.buttons['left']}, "
                  f"right = button {self.buttons['right']}")
        else:
            from pyglet.window import key as pkey

            if self.require_joystick:
                raise RuntimeError("No joystick/controller found and require_joystick=True. "
                                   + " | ".join(_list_input_devices()))
            _warn_no_joystick(self.keys)
            self._symbols = {role: _key_symbol(k) for role, k in self.keys.items()}
            self._keystate = pkey.KeyStateHandler()
            exp_win.winHandle.push_handlers(self._keystate)
            self.device = "keyboard"
            print(f"[ResponseBox] no joystick found, using the keyboard: "
                  f"left = '{self.keys['left']}', right = '{self.keys['right']}'")

    def poll(self):
        """Return {"left": bool, "right": bool}: the buttons held down at this moment."""
        if self._joystick is not None:
            pyglet.app.platform_event_loop.step(0)  # same pump as neuromod's _poll_joystick
            return {role: bool(self._joystick.buttons[i]) for role, i in self.buttons.items()}
        self._win.winHandle.dispatch_events()  # same as neuromod's _handle_controller_presses
        return {role: bool(self._keystate[sym]) for role, sym in self._symbols.items()}

    def close(self):
        if self._joystick is not None:
            self._joystick.close()
            self._joystick = None
        if self._keystate is not None:
            self._win.winHandle.remove_handlers(self._keystate)
            self._keystate = None
        self.device = None


def _test_joystick(joysticks):
    for n, js in enumerate(joysticks):
        name = getattr(getattr(js, "device", None), "name", "unknown")
        js.open()
        print(f"joystick {n}: {name}, {len(js.buttons)} buttons")
    js = joysticks[0]
    print("Press the buttons of joystick 0 (Ctrl+C to stop). Printing the index of each button.")
    previous = [False] * len(js.buttons)
    try:
        while True:
            pyglet.app.platform_event_loop.step(0)
            for i, pressed in enumerate(js.buttons):
                if pressed != previous[i]:
                    print(f"  button {i}: {'PRESSED' if pressed else 'released'}")
                    previous[i] = pressed
            time.sleep(0.002)
    except KeyboardInterrupt:
        pass


def _test_keyboard(duration=None):
    """No joystick: open a small window and check the keyboard keys (default i / o)."""
    from psychopy import event, visual

    win = visual.Window(size=(700, 250), fullscr=False, units="height")
    box = ResponseBox()
    box.open(win)
    text = visual.TextStim(win, text=f"Hold '{box.keys['left']}' (left) or '{box.keys['right']}' (right).\n"
                                     "Escape or Ctrl+C to quit.", height=0.07)
    print("Click the window, then press the keys. Printing every change.")
    previous = {"left": False, "right": False}
    t_end = None if duration is None else time.time() + duration
    try:
        while not event.getKeys(["escape"]) and (t_end is None or time.time() < t_end):
            held = box.poll()
            for role in held:
                if held[role] != previous[role]:
                    print(f"  {role}: {'PRESSED' if held[role] else 'released'}")
            previous = held
            text.draw()
            win.flip()
    except KeyboardInterrupt:
        pass
    finally:
        box.close()
        win.close()


if __name__ == "__main__":
    # Self-test:  python src/shared/response_box.py
    #   controller found -> prints the index of each button you press (to fill `buttons`)
    #   no controller    -> checks the keyboard fallback in a small window (to fill `keys`)
    found = pyglet.input.get_joysticks()
    if found:
        _test_joystick(found)
    else:
        _warn_no_joystick(DEFAULT_KEYS)
        _test_keyboard()
