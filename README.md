# herdr-tunnel

A **Tunnel** button for the [Herdr](https://herdr.dev) app's tab strip. It keeps a WireGuard connection (NetworkManager) up while you work in a space on another machine, and takes it down when you're done, so a laptop on battery doesn't keep a tunnel open for nothing.

## What it does

- **The button** shows whether the connection is up. A click turns it on or off; a tunnel you turned on with it stays on until you turn it off with it.
- **It follows the shown space:**
  - when the space you're looking at is on the machine (`hc machine`), the connection comes up;
  - 5 minutes after you leave that machine's spaces, it goes down.
- **Herdr reconnects at once** after the connection comes up, instead of at its next retry (up to 10 minutes).
- **Nothing polls.** It runs only when the shown space changes or you click.

## Needs

- Linux with NetworkManager and a WireGuard connection in it, with `autoconnect` off.
- The machine added to herdr-core: `hc machine add <ssh target> --name <name>`.
- The Herdr app's copy of its tab strip, `my-sheet-tabs`, which the Tasks tab's install makes ([herdr-todo](https://github.com/zhsquared/herdr-todo), `npm run install-herdr`).
- `script`, from util-linux.

## Install

With Herdr running:

```sh
python3 install.py --connection <NetworkManager connection> --machine <hc machine>
```

It does what's there to do; run again, it adds only what's missing:

- links `herdr-tunnel` into `~/.local/bin`;
- writes the two names to `~/.config/herdr-tunnel/config.json`, after checking the connection is WireGuard and the machine is known to `hc`;
- adds the button to `~/.config/herdr-app/mods/my-sheet-tabs/`, after the side panel's buttons. `herdr-app check` must pass on the edited tab strip, or it goes back as it was.

## Use

| To | Do | Terminal |
|---|---|---|
| Work on the machine | Open one of its spaces: the tunnel comes up by itself | `herdr-tunnel up` |
| Keep it up regardless | Click **Tunnel** | `herdr-tunnel up` |
| Turn it off | Click **Tunnel** again | `herdr-tunnel down` |
| See its state | Hover over **Tunnel** | `herdr-tunnel status` |

- **Away from home:** the machine's spaces appear in Herdr only once the tunnel is up, so click **Tunnel** first.
- **SSH at home:** with the tunnel up at home, Herdr would reach the machine through it, the long way round. Point the machine's SSH name at its tunnel address only away from home, with a rule before its `Host` block in `~/.ssh/config`:

  ```
  Match originalhost <ssh name> exec "nmcli -t -f NAME connection show --active | grep -qx <connection> && ! nmcli -t -f NAME connection show --active | grep -qx '<home Wi-Fi>'"
    HostName <the machine's tunnel address>
  ```

## How it works

- The tab strip reads the shown space and its machine (`spaces()`); Herdr re-renders it when they change. Only a change of "on the machine or not" calls `herdr-tunnel`, through the app's `exec`.
- `herdr-tunnel up` runs `nmcli connection up`, then `hc machine login <machine>` under `script`, since `hc` logs in only in a terminal.
- A click-on is remembered in the app's shared state (`tunnel.manual`), so a timer never takes down a tunnel you turned on.

## Uninstall

```sh
rm ~/.local/bin/herdr-tunnel
rm -r ~/.config/herdr-tunnel
```

Then remove the tab strip's edits, or re-make it: `rm -r ~/.config/herdr-app/mods/my-sheet-tabs`, then herdr-todo's `npm run install-herdr`.

## License

MIT
