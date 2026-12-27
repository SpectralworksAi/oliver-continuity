Oliver Bridge Tailscale v3.1 - 2026-12-26

ONE STEP: close the old bridge window, unzip this in a plain path
with no exclamation mark, double-click START-OLIVER-BRIDGE.bat,
Allow Private if Windows asks, leave the window open, tell Muse
it says v3.1 ON.

New in v3.1 - hands and eyes:
- screenshot: one picture of the screen, scaled, BMP base64.
- click / move_mouse / scroll: real mouse, screen pixels.
- type_text / key_press: real typing, Enter, Tab, Ctrl+A and more.
- window_list / focus_window: see open windows, bring one front.
  Example: focus Trinity, screenshot, click the composer, type
  hello, press Enter.
- ask_user: Yes or No box pops up on this PC, answer comes back.

Safe rule: normal click, type and screenshot run at once.
Delete, send, spend, publish, install, pay, buy: Muse must pass
risk with that word, and a Yes or No box pops up here first.
No Yes means nothing happens. Every hands action prints in the
bridge window and logs to work/hands-log.txt.
Alt+F4 and similar need confirm true.

Kept from v2.0: inventory all C drive with system folders skipped,
organize_plan, organize_apply to _Archive only, nothing deleted,
undo, list_dir, read_text, Ollama, process check.

Safety: no shell, fixed command list, system folders skipped,
secret-named files never read, token stays in app/token.txt.
Never paste the token in chat. Ctrl+C in the window stops it.
