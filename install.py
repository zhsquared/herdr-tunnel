#!/usr/bin/env python3
"""Installs herdr-tunnel: a Tunnel button in the Herdr app's tab strip.

  python3 install.py --connection <NetworkManager connection> --machine <hc machine>

Links herdr-tunnel into ~/.local/bin, writes its settings, and adds the button to the app's copy of
its tab strip (my-sheet-tabs, which the Tasks tab's install made). Running it again adds only
what's missing; settings already written stay unless given again.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
BIN = HOME / ".local" / "bin" / "herdr-tunnel"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "herdr-tunnel" / "config.json"
APP = Path(os.environ.get("HERDR_APP_HOME") or HOME / ".config" / "herdr-app")
TABS = APP / "mods" / "my-sheet-tabs"

# Edits to the tab strip copy: [old, new], each old found exactly once. They anchor on the Tasks
# tab's base copy, so they go in with or without other tools' edits.
TUNNEL_EDITS = [
    ['from "./sidebar.js";\n',
     'from "./sidebar.js";\n'
     'import { exec as tunnelExec, home as tunnelHome } from "herdr";\n\n'
     '// herdr-tunnel: how long the tunnel stays up after the shown space leaves its machine.\n'
     'const TUNNEL_IDLE_MS = 5 * 60 * 1000;\n'],
    ['  choosePanel(space, value, cx) {\n',
     '  // The tunnel follows the shown space: up on its machine, down 5 minutes after leaving it,\n'
     '  // unless the button turned it on. Only a space switch or a click runs anything.\n'
     '  runTunnel(command, cx) {\n'
     '    if (checking()) return;\n'
     '    this.tunnelBusy = true;\n'
     '    tunnelExec(`${tunnelHome()}/.local/bin/herdr-tunnel`, [command], { timeout: 90000 })\n'
     '      .then(r => { this.tunnelState = JSON.parse(r.stdout); this.tunnelFailed = false; })\n'
     '      .catch(() => { if (this.tunnelState === undefined) this.tunnelState = { error: true }; else this.tunnelFailed = true; })\n'
     '      .finally(() => { this.tunnelBusy = false; cx.notify(); });\n'
     '  }\n\n'
     '  syncTunnel(space, cx) {\n'
     '    if (checking()) return;\n'
     '    const state = this.tunnelState;\n'
     '    if (state === undefined) {\n'
     '      if (!this.tunnelAsked) { this.tunnelAsked = true; this.runTunnel("status", cx); }\n'
     '      return;\n'
     '    }\n'
     '    if (state.error) return;\n'
     '    const onMachine = space?.machine === state.machine;\n'
     '    if (onMachine === this.tunnelOnMachine) return;\n'
     '    this.tunnelOnMachine = onMachine;\n'
     '    this.tunnelTimer = null;\n'
     '    if (onMachine) {\n'
     '      if (!state.up) this.runTunnel("up", cx);\n'
     '    } else if (state.up && !shared("tunnel.manual")) {\n'
     '      const timer = {};\n'
     '      this.tunnelTimer = timer;\n'
     '      cx.timer.after(TUNNEL_IDLE_MS, cx => {\n'
     '        if (this.tunnelTimer === timer && !this.tunnelOnMachine && !shared("tunnel.manual")) this.runTunnel("down", cx);\n'
     '      });\n'
     '    }\n'
     '  }\n\n'
     '  toggleTunnel(cx) {\n'
     '    if (this.tunnelBusy || !this.tunnelState || this.tunnelState.error) return;\n'
     '    const on = !this.tunnelState.up;\n'
     '    setShared("tunnel.manual", on);\n'
     '    this.tunnelTimer = null;\n'
     '    this.runTunnel(on ? "up" : "down", cx);\n'
     '  }\n\n'
     '  choosePanel(space, value, cx) {\n'],
    ['    const panelLabels = tabRoom >= 110 + panelWidths;\n'
     '    const panelIcons = panelLabels || tabRoom >= 110 + iconWidths;\n'
     '    const tabWidth = tabRoom - (panelLabels ? panelWidths : panelIcons ? iconWidths : 0);\n',
     '    const tunnelShown = this.tunnelState !== undefined && !this.tunnelState.error;\n'
     '    const tunnelLabelWidth = tunnelShown ? 76 : 0, tunnelIconWidth = tunnelShown ? 32 : 0;\n'
     '    const panelLabels = tabRoom >= 110 + panelWidths + tunnelLabelWidth;\n'
     '    const panelIcons = panelLabels || tabRoom >= 110 + iconWidths + tunnelIconWidth;\n'
     '    const tabWidth = tabRoom - (panelLabels ? panelWidths + tunnelLabelWidth : panelIcons ? iconWidths + tunnelIconWidth : 0);\n'],
    ['    this.syncPanel(space, panel, body, enabled, cx);\n',
     '    this.syncPanel(space, panel, body, enabled, cx);\n'
     '    this.syncTunnel(space, cx);\n'],
    ['    const windowIcon = name =>',
     '    const tunnelButton = () => {\n'
     '      const state = this.tunnelState, on = !!state.up;\n'
     '      const label = `Tunnel to ${state.machine}: ${this.tunnelBusy ? "working" : on ? "on" : "off"}${this.tunnelFailed ? " (the last change failed)" : ""}`;\n'
     '      return h_flex().id("tunnel").h(28).px(9).gap(6).flex_none().items_center().rounded(7)\n'
     '        .accessibility_label(label).tooltip(label)\n'
     '        .text_size(12.5).when(on, el => el.bg(t.selected)).text_color(on && !this.tunnelBusy ? t.foreground : t.muted)\n'
     '        .hover(s => s.bg(t.hover)).on_mouse_down("left", stop)\n'
     '        .on_click((_e, cx) => this.toggleTunnel(cx)).child(svg("mods/my-sheet-tabs/tunnel.svg").size(14)).when(panelLabels, el => el.child("Tunnel"));\n'
     '    };\n'
     '    const windowIcon = name =>'],
    ['        .when(w?.buttons, el => el.child(h_flex().ml(',
     '        .when(panelIcons && tunnelShown, el => el.child(tunnelButton()))\n'
     '        .when(w?.buttons, el => el.child(h_flex().ml('],
]

# Each group goes in once and in order, edited onto what the groups before it left; its marker
# shows it's in.
TAB_GROUPS = [
    ("TUNNEL_IDLE_MS", "the Tunnel button", TUNNEL_EDITS),
]


def link():
    if BIN.is_symlink() or not BIN.exists():
        BIN.parent.mkdir(parents=True, exist_ok=True)
        BIN.unlink(missing_ok=True)
        BIN.symlink_to(HERE / "herdr-tunnel")
        return f"linked {BIN}"
    sys.exit(f"{BIN} exists and isn't a link; move it away first")


def write_settings(connection, machine):
    current = {}
    if CONFIG.exists():
        current = json.loads(CONFIG.read_text(encoding="utf-8"))
    wanted = {"connection": connection or current.get("connection"), "machine": machine or current.get("machine")}
    if not wanted["connection"] or not wanted["machine"]:
        sys.exit("give --connection and --machine the first time (README)")
    kind = subprocess.run(["nmcli", "-g", "connection.type", "connection", "show", wanted["connection"]],
                          capture_output=True, text=True).stdout.strip()
    if kind != "wireguard":
        sys.exit(f'NetworkManager has no WireGuard connection "{wanted["connection"]}"')
    listed = json.loads(subprocess.run(["hc", "machine", "ls", "--json"], check=True, capture_output=True, text=True).stdout)
    if wanted["machine"] not in [m.get("name") for m in listed.get("machines", [])]:
        sys.exit(f'herdr-core has no machine "{wanted["machine"]}" (hc machine ls)')
    if wanted == current:
        return f"kept {CONFIG}"
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(wanted, indent=2) + "\n", encoding="utf-8")
    return f"wrote {CONFIG}"


def tab_strip():
    main = TABS / "main.js"
    if not main.exists():
        sys.exit(f"no {main}: install the Tasks tab first (todo-app: npm run install-herdr)")
    shutil.copyfile(HERE / "tunnel.svg", TABS / "tunnel.svg")
    original = code = main.read_text(encoding="utf-8")
    added = []
    for marker, what, edits in TAB_GROUPS:
        if marker in code:
            continue
        for old, new in edits:
            if code.count(old) != 1:
                sys.exit(f"{main} changed: it doesn't have exactly one\n  {old.strip()}")
            code = code.replace(old, new)
        added.append(what)
    if not added:
        return "the tab strip already has the Tunnel button"
    main.write_text(code, encoding="utf-8")
    # Herdr reloads the tab strip as soon as it's saved, so a copy that doesn't load goes back.
    check = subprocess.run(["herdr-app", "check", str(TABS)], capture_output=True, text=True)
    if check.returncode != 0:
        main.write_text(original, encoding="utf-8")
        sys.exit(f"the edited tab strip didn't load, so it's back as it was:\n{check.stdout}{check.stderr}")
    return f"added to the tab strip: {', '.join(added)}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--connection", help="the NetworkManager WireGuard connection")
    parser.add_argument("--machine", help="the hc machine whose spaces need the tunnel")
    args = parser.parse_args()
    for step in (link, lambda: write_settings(args.connection, args.machine), tab_strip):
        print(step())


if __name__ == "__main__":
    main()
