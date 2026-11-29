# Lutris on Fedora Copr

This recipe builds the customized Lutris package from the GitHub fork. Keep
the packaging commits on `fedora-packaging` and the application changes on
`my-custom-changes`. The repository's cross-distro RPM spec is
`packaging/lutris.spec`. The Copr spec follows the
[Fedora Lutris package](https://src.fedoraproject.org/rpms/lutris/blob/rawhide/f/lutris.spec)
for its build, dependencies, and installed files.

## Configure the Copr package

Create a Copr project in your Fedora account with both
`fedora-44-x86_64` and `fedora-45-x86_64` enabled. Push `fedora-packaging`
to GitHub after review. Under **Packages**, add an SCM package with these
settings.

| Setting | Value |
| --- | --- |
| Package name | `lutris` |
| Source type | SCM |
| SCM type | Git |
| Clone URL | `https://github.com/WittyNameHere/lutris.git` |
| Committish | `fedora-packaging` |
| Subdirectory | Leave blank |
| Spec file | `packaging/fedora/lutris.spec` |
| SRPM build method | `make srpm` |
| Package chroots, if prompted | Enable both project chroots |
| Additional repositories | Leave blank |
| Auto-rebuild | Off for manual Copr triggers. Enable it and configure a GitHub webhook only if you want push-triggered builds. |

Trigger the package build from Copr or run the following with an authenticated
Copr CLI. Replace `OWNER/PROJECT` with your actual Copr project slug.

```sh
copr-cli build-package OWNER/PROJECT --name lutris
```

The [Copr SCM build method](https://docs.copr.fedorainfracloud.org/user_documentation.html#scm)
runs `.copr/Makefile` in the cloned repository. The recipe installs any missing
source-build tools and downloads the archive for the full commit ID pinned
in the spec. Copr creates one SRPM containing that archive and builds it in
both chroots. Each target supplies its own RPM distribution suffix and
Python packaging macros. There is no local RPM build or upload step for
publishing. Advancing either branch alone leaves the source pin in existing
packaging commits intact.

## Publish an update

1. Push the intended application commit to `my-custom-changes`.
2. On `fedora-packaging`, update `source_commit` in the Fedora spec to that
   full commit ID. Set `upstream_version` to the corresponding Lutris version
   in the source tree. Increment `custom_build` for each published update on
   that upstream version, including packaging-only updates. Reset it to 1
   when moving to a newer upstream version. Add a spec changelog entry.
3. Validate the SRPM and binary RPM, then push the packaging commit and trigger
   the Copr build.

The current package has version `0.5.23^custom.2` with release `1.fc44` on
Fedora 44 and `1.fc45` on Fedora 45. Within a Fedora release, RPM sorts
`0.5.23-9` below `0.5.23^custom.1-1`, then `0.5.23^custom.2-1`, then
`0.5.24-1`. While Copr is enabled,
a newer Fedora upstream version can replace the Copr build until a custom
build based on that version is published. Review upstream security and bug
fixes before republishing the custom snapshot.

The Fedora recipe removes the unused `python-magic` entry from the wheel's
dependency metadata during RPM preparation. Lutris's bundled wrapper calls
the native library from `file-libs`, which the RPM requires explicitly. This
allows the same Fedora 44 RPM to install on Nobara 44 alongside its existing
`python3-file-magic` package.

## Validate locally

Run from the repository root in Fedora, such as a Fedora Distrobox. Use a
disposable environment for dependency installation. This builds the same SRPM
as the Copr recipe and compares the source inside it with the pinned commit.

```sh
sudo dnf install make rpm-build rpmdevtools cpio git
work=$(mktemp -d)
make -f .copr/Makefile srpm outdir="$work"
srpm=$(find "$work" -maxdepth 1 -name 'lutris-*.src.rpm' -print -quit)
mkdir "$work/payload" "$work/expected" "$work/actual"
(cd "$work/payload" && rpm2cpio "$srpm" | cpio -id --quiet)
archive=$(find "$work/payload" -name 'lutris-*.tar.gz' -print -quit)
commit=$(basename "$archive" .tar.gz)
commit=${commit#lutris-}
git archive "$commit" | tar -xf - -C "$work/expected"
tar -xf "$archive" --strip-components=1 -C "$work/actual"
diff -r "$work/expected" "$work/actual"
```

After setting up Mock, rebuild the same SRPM in both target chroots.

```sh
mock -r fedora-44-x86_64 --rebuild "$srpm"
mock -r fedora-45-x86_64 --rebuild "$srpm"
```

Check each binary RPM's file list with `rpm -qpl` and dependencies with
`rpm -qpR`. Verify the launcher, both desktop entries, MIME association,
icons, man page, and license are present.

## Install and return to Fedora's package

Enable the Copr and install Lutris. If Lutris is already installed, use the
upgrade command to pick up the higher version.

```sh
sudo dnf copr enable OWNER/PROJECT
sudo dnf install lutris
sudo dnf upgrade lutris
```

To return to Fedora's package, close Lutris, disable the Copr, and sync only
the installed `lutris` package to the official repositories.

```sh
sudo dnf copr disable OWNER/PROJECT
sudo dnf distro-sync --from-repo=fedora,updates lutris
rpm -q lutris
```

If DNF reports that the same exact version is already installed and you want
to replace its files with Fedora's copy, use
`sudo dnf reinstall --from-repo=fedora,updates lutris`. You can then remove the
disabled Copr with `sudo dnf copr remove OWNER/PROJECT`.

The RPM transaction changes system package files. Lutris continues to use
its existing XDG configuration and data paths, typically
`~/.config/lutris` and `~/.local/share/lutris`, as well as the existing
paths for game installs and Wine prefixes. Back up your Lutris data and any
custom database location before going back to an older Lutris version, since
application database migrations can affect downgrade compatibility.
