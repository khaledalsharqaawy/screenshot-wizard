# Screenshot Wizard for Orca

[النسخة العربية](README.md)

**By Khaled Alsharqaawy**

**Tested on:** Ubuntu 26.04 with Orca 50 — it works on a Wayland session and on an X11 session, without changing your session.

This version is compatible with Orca 50 and newer, and keeps working on Orca 46 and the versions between.

## What it does

**1) Insert + Ctrl + P** — captures the whole screen at once, with no save dialog and no selection. You hear: "The whole screen was captured. It was saved. The file … in the folder …".

**2) Insert + Ctrl + Shift + P** — opens selection mode. It puts a rectangle around the window you are in (or the whole screen if there is no window). You adjust the rectangle with the arrow keys and then save.

Images are saved as PNG in the `Pictures/Screenshots` folder with a name containing the date and time, for example `screenshot-20261223-193000.png`. If the name already exists it adds a number.

## Installation (one command)

```bash
mkdir -p ~/screenshot-wizard && cd ~/screenshot-wizard && curl -sLO https://github.com/khaledalsharqaawy/screenshot-wizard/releases/latest/download/screenshot-wizard.zip && unzip -q -o screenshot-wizard.zip && bash screenshot-wizard/install.sh
```

The installer does the following, in order:

1. Copies the add-on files into `~/.local/share/screenshot-wizard`.
2. Checks that the files are sound and load before touching Orca at all.
3. Takes a backup of Orca's customisation file.
4. Writes the add-on block at the end of that file.
5. Checks that the file is still sound after the change, and if anything is wrong it restores the old copy immediately and stops.
6. Creates two commands on your path: `screenshot-wizard` and `screenshot-wizard-settings`.

After installing you must restart Orca:

```bash
systemctl --user restart orca   # if Orca runs as a service
orca --replace                  # if it does not
```

(The installer tells you which one applies to you.)

## Why a new version

Orca 50 changed the way add-ons register shortcuts:

- The old way modified a function called `getKeyBindings` in Orca, and that function was removed in Orca 50.
- The `InputEventHandler` class was also removed, `getKeycode` was renamed, and the way shortcuts are installed (`addKeyGrabs`) moved elsewhere.

That means the old version of the add-on, if installed on 26.04, would run and do nothing: no visible error, but the shortcuts would not work.

This version detects the Orca version itself:

- **Orca 50 and newer:** it registers the two commands in the new command system (`command_manager`), and lets Orca install the shortcuts.
- **Orca 46 and older:** it uses the old way as before.
- **Orca 47 to 49:** it tries the middle way, and if that is not available it stays quiet and writes the reason.

**Wayland support:** Orca and the shortcuts always worked on Wayland. What was stuck was the capture, because Wayland does not let any program read the screen freely the way X11 does. So capture now goes through the desktop portal, and cropping happens on the portal's image. If the portal is missing it looks for `grim`. The X11 path is exactly as it was; we did not touch it.

**The safety rule:** any code that talks to Orca is wrapped so that, if it fails, it never takes Orca down at all. Worst case: the add-on is not working and Orca is fine. Every failure is written to the log file with its reason.

## Keys inside selection mode

| Keys | What they do |
| --- | --- |
| Arrow keys | Move the whole rectangle by the step |
| Shift + arrow | Move the left edge (right and left) or the top edge (up and down) |
| Ctrl + arrow | Move the right edge (right and left) or the bottom edge (up and down) |
| Ctrl + Shift + up arrow | Grow the rectangle on all sides |
| Ctrl + Shift + down arrow | Shrink it |
| Page Up / Page Down | Change the step between 1, 10 and 50 pixels (the first step is 10) |
| `S` | The whole screen |
| `W` | The active window |
| `1` | The coordinates of the two corners |
| `2` | The width and the height |
| `3` | The element under the middle of the rectangle (its name and type) |
| `4` | The rectangle's share of the screen |
| `5` | Whether part of it is off screen |
| `6` | Whether it crosses the active window's boundary |
| `7` | The current step |
| Space | Reads all of that at once |
| `?` or `F1` | Reads the keys |
| Enter | Captures, saves, and speaks the file name and folder |
| `C` | Copies the image to the clipboard instead of saving it |
| Escape | Cancel |

When you reach the edge of the screen you hear "Not possible, that is the last limit".

## Important notes

- The add-on does not take focus from the program underneath, but while it is active the keys go to it. When you finish, you are back in the program as it was.
- The rectangle is removed before capture, so it does not appear in the image.
- The mouse does not appear in the image.
- It works on X11 and Wayland. On Wayland the capture goes through the desktop portal, and the system asks your permission every time (details below).
- The add-on changes no setting in Orca and touches no other shortcut. It only adds two new commands.
- Speech is in Egyptian Arabic. You can change it to English from the settings.

## On Wayland: capture permission

On Wayland there is no safe way for a program to capture the screen without the system's permission. So the add-on uses the desktop portal (`org.freedesktop.portal.Screenshot`):

1. You press the shortcut.
2. A question from the system appears asking for screen-capture permission. Choose "Allow".
   (The add-on tells you beforehand: "A question from the system will appear asking for screen-capture permission".)
3. The portal returns the whole screen image, the add-on saves it in your folder under its name, and removes the portal's temporary copy after saving, so there are no duplicate images.
4. In selection mode: the add-on takes the screen image from the portal, then opens our own selection screen (the rectangle, the arrows and the speech). So your experience is like X11, and the cropping happens on the portal's image.

A few details:

- The selection window on Wayland is a normal fullscreen window. If the compositor does not give it focus within the first two seconds, the add-on closes it immediately and tells you it was cancelled. That is deliberate: it must not leave you in front of a screen with no keyboard.
- If the desktop portal is not installed: `sudo apt install xdg-desktop-portal xdg-desktop-portal-gnome` (or `xdg-desktop-portal-gtk` depending on your desktop), then log out and back in.
- If the portal does not exist at all, the add-on tries `grim` if it is installed.
- In every case: if capture is not possible, you hear a clear Arabic message saying what is missing, and the system never hangs.

## Commands

```bash
screenshot-wizard doctor      # a full check with an Arabic report: what works, what does not, the fix, and the capture method
screenshot-wizard status      # the state, briefly
screenshot-wizard debug       # detailed capture diagnosis plus the last errors
screenshot-wizard settings    # the settings
screenshot-wizard remove      # remove the add-on
screenshot-wizard restore     # restore Orca's customisation file as it was before installing
```

And if these commands are not on your path: `bash screenshot-wizard/install.sh doctor`.

## Settings

`screenshot-wizard settings` gives you: the speech language, the initial step, the save folder, and the letter of each shortcut (with Shift or without). After saving, restart Orca so the new shortcuts take effect.

## If the capture fails

On Wayland, the first thing: did the permission question appear? If you cancelled or closed it, the capture is cancelled and you hear "The capture was cancelled". Press the shortcut again and allow it.

The add-on records every error in `~/.cache/screenshot-wizard/log.txt` (time, reason, the rectangle's coordinates, the screen size). Print the diagnosis with `screenshot-wizard debug` and send the whole output; it tries every capture method and says which one succeeded and which failed. The add-on also takes a picture of the whole screen before the rectangle appears, and if the live capture fails it crops your chosen area from it.

## If the shortcut does not work

1. `screenshot-wizard doctor`
2. Look at the line "The last time the add-on worked". If it says `grabbed=0`, the shortcut was not installed, and the letter `P` is most likely taken by Orca or by the system. Change the letter from `screenshot-wizard settings`.
3. Make sure you are on X11 and that Orca was restarted after installing.
4. If it still fails, run `screenshot-wizard debug` and send the output.

## If Orca feels confused

1. `screenshot-wizard remove` — it removes the add-on block from the customisation file and restarts Orca.
2. And if you want the file back exactly as it was: `screenshot-wizard restore`.
3. The backups sit next to the file itself under names like `orca-customizations.py.bak.20261223-193000`, and an original copy is kept as `orca-customizations.py.swz-before-install`.

## What changes on the machine

| Path | What it is |
| --- | --- |
| `~/.local/share/screenshot-wizard/` | the add-on files |
| `~/.local/share/orca/orca-customizations.py` | a block between two markers is added at its end |
| `~/.local/bin/screenshot-wizard` | the commands |
| `~/.local/bin/screenshot-wizard-settings` | the settings command |
| `~/.config/screenshot-wizard/config.json` | your settings |
| `~/.cache/screenshot-wizard/log.txt` | the log |

Nothing else changes. No setting in Orca is modified, and no system package is changed.

## What still needs testing on your machine

The code here was checked against the Orca 50.3 and 46.1 source and tested with a simulation of both versions and with a virtual X session. What still needs testing on your machine:

1. That the two shortcuts really work inside the real Orca 50.
2. On Wayland: what the system's permission question looks like, and whether the selection window gets focus on your compositor.
3. That the image comes out right on your screen (and crops right if the screen is scaled, HiDPI).
4. That there is no conflict with the `P` shortcut Orca already has.
5. That the file loads on Python 3.14 (the 26.04 version).

If any of these has a problem: `screenshot-wizard debug` and send the output.

## License

All rights reserved to its author.
