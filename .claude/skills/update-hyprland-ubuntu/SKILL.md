---
name: update-hyprland-ubuntu
description: Update or roll back Hyprland and Dux Shell on an Ubuntu machine where they come from pinned, held PPAs. Reads the release notes, upgrades on approval, checks the config, holds the new versions and saves a rollback copy. Use when the user asks to update, upgrade or roll back Hyprland, Dux Shell or dms on Ubuntu.
---

# update-hyprland-ubuntu

Hyprland, Dux Shell and their libraries come from `ppa:cppiber/hyprland`,
`ppa:duxlabs/dux-repo` and `ppa:duxlabs/dms`.
`/etc/apt/preferences.d/hyprland-ppas.pref` limits each PPA to an allowlist,
and every package from them is held, so they change only through this skill.
`~/.local/bin/hypr-pkgs` prints those packages.

## Rules

- Run only on Ubuntu with `hypr-pkgs` on PATH. Otherwise stop and say so.
- Upgrade only after the user approves the release-notes report.
- Hold the packages again before finishing, even when a step fails.
- Never start Hyprland, log out or restart GDM. Check the config with
  `Hyprland --verify-config` only.
- If `sudo -n true` fails, get the password through the environment's
  secret prompt, never in chat.

## Steps

### 1. Check for updates

```sh
sudo apt update
for p in $(hypr-pkgs); do
  apt-cache policy "$p" | awk -v p="$p" \
    '/Installed:/{i=$2} /Candidate:/{c=$2} END{if (i != c) print p, i, "->", c}'
done
```

If it prints nothing, report that everything is up to date and stop.

### 2. Report the release notes and ask

Read every release between the installed and candidate versions:

- Hyprland: `gh release view v<version> -R hyprwm/Hyprland`
- Dux Shell (`dms`): `gh release view v<version> -R duxlabs-dev/dux-shell`

Search the config for anything the notes say changed or was removed:
`~/.config/hypr/hyprland.lua`, `~/.config/hypr/user/*.lua` and
`~/.config/hypr/dms/*.lua`.

Report the version changes, the breaking changes that touch the config
(with `file:line`), and other notable changes. The Arch desktop shares this
config through yadm, so ask whether it already runs the new version, then
ask whether to upgrade. Stop until the user answers.

### 3. Check the rollback copy

```sh
dir=~/.local/share/hypr-debs/$(dpkg-query -W -f '${Version}' hyprland)
mkdir -p "$dir"
for p in $(hypr-pkgs); do
  ls "$dir"/"$p"_*.deb >/dev/null 2>&1 \
    || cp /var/cache/apt/archives/"$p"_*.deb "$dir"/ \
    || echo "no rollback copy: $p"
done
```

Launchpad deletes old builds a day or two after a new one lands. If any
package has no copy, tell the user it can't be rolled back and ask whether
to go on.

### 4. Upgrade

```sh
sudo apt-mark unhold $(hypr-pkgs)
sudo apt-get install -y --only-upgrade $(hypr-pkgs)
Hyprland --verify-config
```

Use `apt-get`, not `apt`: it keeps the downloaded `.deb` files that step 5
saves. `--verify-config` must end with `config ok`. Outside a Hyprland
session it also logs that it couldn't bind socket 2 and writes to
`/hyprland.log`; both are expected. If the config fails, report the errors
and offer a rollback.

### 5. Hold and save

```sh
sudo apt-mark hold $(hypr-pkgs)
dir=~/.local/share/hypr-debs/$(dpkg-query -W -f '${Version}' hyprland)
mkdir -p "$dir"
for p in $(hypr-pkgs); do cp /var/cache/apt/archives/"$p"_*.deb "$dir"/; done
hypr-pkgs | sort | comm -23 - <(apt-mark showhold | sort)
systemctl --user cat hyprland-session.target >/dev/null
```

The `comm` line must print nothing: every package is held. The last line
fails if the PPA moved `hyprland-session.target`, which breaks the link in
`/etc/systemd/user`. Report that instead of fixing it.

### 6. Report

List each package's old and new version, the `--verify-config` result and
the rollback folder. Tell the user to log out and back into Hyprland to use
the new version.

## Rollback

```sh
ls ~/.local/share/hypr-debs
sudo apt-get install -y --allow-downgrades --allow-change-held-packages \
  ~/.local/share/hypr-debs/<version>/*.deb
sudo apt-mark hold $(hypr-pkgs)
Hyprland --verify-config
```

Pick `<version>` with the user. Library packages that only the newer version
needed stay installed and held; they do no harm.
