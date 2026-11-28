%global source_commit c30c36eecd7a5efdc2ff739bb77ba8d6eaef53ef
%global upstream_version 0.5.23
%global custom_build 1
%global debug_package %{nil}

Name:           lutris
Version:        %{upstream_version}^custom.%{custom_build}
Release:        1%{?dist}
Summary:        Install and play any video game easily

License:        GPL-3.0-or-later
URL:            https://github.com/WittyNameHere/lutris
Source0:        %{url}/archive/%{source_commit}/%{name}-%{source_commit}.tar.gz

BuildRequires:  desktop-file-utils
BuildRequires:  python3-devel
Requires:       cabextract
Requires:       gtk3, psmisc
Requires:       hicolor-icon-theme
# According to the INSTALL.rst upstream docs, lutris requires either (xorg-x11-server-Xephyr, xrandr)
# or gnome-desktop3. Considering we are mainly using Wayland now, gnome-desktop3 should be sufficient.
Requires:       gnome-desktop3
Requires:       python3-distro
Requires:       python3-cairo

BuildRequires:  pyproject-rpm-macros

%ifarch x86_64
Recommends:     mesa-dri-drivers(x86-32)
Recommends:     mesa-vulkan-drivers(x86-32)
Recommends:     vulkan-loader(x86-32)
Recommends:     mesa-libGL(x86-32)
Recommends:     libXScrnSaver(x86-32)
Recommends:     pipewire(x86-32)
Recommends:     libFAudio(x86-32)
Recommends:     wine-pulseaudio(x86-32)
Recommends:     wine-core(x86-32)
%endif

Requires:       libXScrnSaver
Requires:       mesa-vulkan-drivers
Requires:       mesa-dri-drivers
Requires:       vulkan-loader
Requires:       mesa-libGL
Requires:       glx-utils
Requires:       gvfs
Requires:       webkit2gtk4.1
Requires:       protobuf
Recommends:     p7zip, curl
Recommends:     fluid-soundfont-gs
Recommends:     wine-core
Recommends:     p7zip-plugins
Recommends:     gamemode
Recommends:     libFAudio
Recommends:     gamescope
BuildRequires:  fdupes
BuildRequires:  libappstream-glib
BuildRequires:  meson, gettext

%description
Lutris is a gaming platform for GNU/Linux. Its goal is to make
gaming on Linux as easy as possible by taking care of installing
and setting up the game for the user. The only thing you have to
do is play the game. It aims to support every game that is playable
on Linux.

%prep
%autosetup -n %{name}-%{source_commit} -p1

%generate_buildrequires
%pyproject_buildrequires

%build
%pyproject_wheel
%meson
%meson_build

%install
%pyproject_install
%pyproject_save_files -l lutris
%meson_install
%fdupes %{buildroot}%{python3_sitelib}
%find_lang %{name}

%check
%meson_test

%files -f %{pyproject_files} -f %{name}.lang
%{_bindir}/%{name}
%{_datadir}/%{name}/
%{_datadir}/applications/net.%{name}.Lutris.desktop
%{_datadir}/applications/net.%{name}.Lutris1.desktop
%{_datadir}/icons/hicolor/scalable/apps/net.lutris.Lutris.svg
%{_datadir}/icons/hicolor/16x16/apps/net.lutris.Lutris.png
%{_datadir}/icons/hicolor/22x22/apps/net.lutris.Lutris.png
%{_datadir}/icons/hicolor/24x24/apps/net.lutris.Lutris.png
%{_datadir}/icons/hicolor/32x32/apps/net.lutris.Lutris.png
%{_datadir}/icons/hicolor/48x48/apps/net.lutris.Lutris.png
%{_datadir}/icons/hicolor/64x64/apps/net.lutris.Lutris.png
%{_datadir}/icons/hicolor/128x128/apps/net.lutris.Lutris.png
%{_datadir}/icons/hicolor/128x128/mimetypes/application-x-lutris.png
%{_datadir}/icons/hicolor/16x16/mimetypes/application-x-lutris.png
%{_datadir}/icons/hicolor/22x22/mimetypes/application-x-lutris.png
%{_datadir}/icons/hicolor/24x24/mimetypes/application-x-lutris.png
%{_datadir}/icons/hicolor/32x32/mimetypes/application-x-lutris.png
%{_datadir}/icons/hicolor/48x48/mimetypes/application-x-lutris.png
%{_datadir}/icons/hicolor/64x64/mimetypes/application-x-lutris.png
%{_datadir}/icons/hicolor/scalable/mimetypes/application-x-lutris.svg
%{_datadir}/mime/packages/application-x-lutris.xml
%{_datadir}/man/man1/%{name}.1.gz
%{_metainfodir}/net.lutris.Lutris.metainfo.xml
%pycached %{python3_sitelib}/%{name}/optional_settings.py

%changelog
* Fri Nov 27 2026 WittyNameHere <45863172+WittyNameHere@users.noreply.github.com> - 0.5.23^custom.1-1
- Package the custom Lutris source for Fedora Copr.
