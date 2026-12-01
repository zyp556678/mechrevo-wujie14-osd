%global debug_package %{nil}
%global ext_uuid mifs-osd@local
%global pkg_version %{?_version}%{!?_version:1.2.2}

Name:           mechrevo-wujie14-osd
Version:        %{pkg_version}
Release:        1%{?dist}
Summary:        MIFS Fn-key OSD daemon for MECHREVO WUJIE14 Pro

# Code is MIT; vendor-derived icons under /usr/share/mifs-osd/icons are proprietary
License:        MIT
URL:            https://github.com/zyp556678/mechrevo-wujie14-osd
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  glib2
BuildRequires:  systemd-rpm-macros

Requires:       python3
Requires:       python3-gobject
Requires:       dbus
Recommends:     acpi-call-dkms
Requires(post): systemd
Requires(preun): systemd
Requires(postun): systemd

%description
Replaces the vendor's Windows tool T140_OSD_V06 on Linux: shows an on-screen
display when Fn+F1 (performance mode), Fn+F4 (touchpad), Fn+F7 (keyboard
backlight), or Fn+Esc (Fn lock) is pressed.

This base package provides the root D-Bus daemon (mifs-osdd), D-Bus policy,
systemd service unit, and shared OSD icons. Install either
%{name}-gnome (for GNOME Shell) or %{name}-kde (for KDE Plasma).

Note: The daemon requires the acpi_call kernel module (/proc/acpi/call).

%package gnome
Summary:        GNOME Shell extension for MECHREVO WUJIE14 Pro Fn-key OSD
Requires:       %{name} = %{version}-%{release}
Requires:       gnome-shell >= 50

%description gnome
GNOME Shell extension (mifs-osd@local) that subscribes to org.mechrevo.Mifs
signals from mifs-osdd and renders the Fn-key OSD on Main.uiGroup.

After installation, enable it with:
  gnome-extensions enable %{ext_uuid}

%package kde
Summary:        KDE Plasma frontend for MECHREVO WUJIE14 Pro Fn-key OSD
Requires:       %{name} = %{version}-%{release}
Requires:       python3-pyqt6
Requires:       qt6-qtdeclarative
Requires:       layer-shell-qt

%description kde
KDE Plasma Wayland frontend (mifs-osd-kde) and settings UI (mifs-osd-settings)
for the MECHREVO WUJIE14 Pro Fn-key OSD, using zwlr_layer_shell_v1.

%prep
%autosetup -n %{name}-%{version}

%build
glib-compile-schemas src/extension/%{ext_uuid}/schemas

%install
# --- Daemon ----------------------------------------------------------------
install -d -m 0755 %{buildroot}%{_libexecdir}/mifs-osd/mifs_osd
find src/daemon/mifs_osd -maxdepth 1 -type f -name '*.py' \
    -exec install -m 0644 {} %{buildroot}%{_libexecdir}/mifs-osd/mifs_osd/ \;

cat > %{buildroot}%{_libexecdir}/mifs-osd/mifs-osdd <<'EOF'
#!/usr/bin/python3 -I
import sys
sys.path.insert(0, '%{_libexecdir}/mifs-osd')
from mifs_osd.__main__ import main
sys.exit(main())
EOF
chmod 0755 %{buildroot}%{_libexecdir}/mifs-osd/mifs-osdd

# --- Shared icons ----------------------------------------------------------
install -d -m 0755 %{buildroot}%{_datadir}/mifs-osd/icons
install -m 0644 src/extension/%{ext_uuid}/icons/*.png \
    %{buildroot}%{_datadir}/mifs-osd/icons/

# --- D-Bus, systemd, modules-load -----------------------------------------
install -d -m 0755 %{buildroot}%{_datadir}/dbus-1/system.d
install -m 0644 dbus/org.mechrevo.Mifs.conf \
    %{buildroot}%{_datadir}/dbus-1/system.d/org.mechrevo.Mifs.conf

install -d -m 0755 %{buildroot}%{_unitdir}
install -m 0644 systemd/mifs-osdd.service \
    %{buildroot}%{_unitdir}/mifs-osdd.service

install -d -m 0755 %{buildroot}%{_sysconfdir}/modules-load.d
echo acpi_call > %{buildroot}%{_sysconfdir}/modules-load.d/mifs-osd.conf
chmod 0644 %{buildroot}%{_sysconfdir}/modules-load.d/mifs-osd.conf

# --- GNOME Shell extension -------------------------------------------------
EXT_DST=%{buildroot}%{_datadir}/gnome-shell/extensions/%{ext_uuid}
install -d -m 0755 "$EXT_DST/icons" "$EXT_DST/schemas"
install -m 0644 src/extension/%{ext_uuid}/metadata.json "$EXT_DST/"
install -m 0644 src/extension/%{ext_uuid}/extension.js "$EXT_DST/"
install -m 0644 src/extension/%{ext_uuid}/prefs.js "$EXT_DST/"
install -m 0644 src/extension/%{ext_uuid}/icons/*.png "$EXT_DST/icons/"
install -m 0644 src/extension/%{ext_uuid}/schemas/*.xml "$EXT_DST/schemas/"
install -m 0644 src/extension/%{ext_uuid}/schemas/gschemas.compiled "$EXT_DST/schemas/"

# --- KDE Plasma frontend ---------------------------------------------------
install -d -m 0755 %{buildroot}%{_libexecdir}/mifs-osd/mifs_osd_kde
find src/kde/mifs_osd_kde -maxdepth 1 -type f \( -name '*.py' -o -name '*.qml' \) \
    -exec install -m 0644 {} %{buildroot}%{_libexecdir}/mifs-osd/mifs_osd_kde/ \;

install -d -m 0755 %{buildroot}%{_libexecdir}/mifs-osd/mifs_osd_settings
find src/kde/mifs_osd_settings -maxdepth 1 -type f -name '*.py' \
    -exec install -m 0644 {} %{buildroot}%{_libexecdir}/mifs-osd/mifs_osd_settings/ \;

cat > %{buildroot}%{_libexecdir}/mifs-osd/mifs-osd-kde <<'EOF'
#!/usr/bin/python3 -I
import sys
sys.path.insert(0, '%{_libexecdir}/mifs-osd')
from mifs_osd_kde.__main__ import main
sys.exit(main())
EOF
chmod 0755 %{buildroot}%{_libexecdir}/mifs-osd/mifs-osd-kde

cat > %{buildroot}%{_libexecdir}/mifs-osd/mifs-osd-settings <<'EOF'
#!/usr/bin/python3 -I
import sys
sys.path.insert(0, '%{_libexecdir}/mifs-osd')
from mifs_osd_settings.main import main
sys.exit(main())
EOF
chmod 0755 %{buildroot}%{_libexecdir}/mifs-osd/mifs-osd-settings

install -d -m 0755 %{buildroot}%{_bindir}
ln -s ../libexec/mifs-osd/mifs-osd-kde %{buildroot}%{_bindir}/mifs-osd-kde
ln -s ../libexec/mifs-osd/mifs-osd-settings %{buildroot}%{_bindir}/mifs-osd-settings

install -d -m 0755 %{buildroot}%{_datadir}/applications
install -m 0644 desktop/mifs-osd-settings.desktop \
    %{buildroot}%{_datadir}/applications/mifs-osd-settings.desktop

install -d -m 0755 %{buildroot}%{_sysconfdir}/xdg/autostart
install -m 0644 desktop/mifs-osd-kde.desktop \
    %{buildroot}%{_sysconfdir}/xdg/autostart/mifs-osd-kde.desktop

%post
if [ "$1" -eq 1 ]; then
    if ! modprobe acpi_call 2>/dev/null; then
        echo "mifs-osd: acpi_call module is not loaded yet; ensure acpi_call is installed and loaded." >&2
    fi
fi
systemctl daemon-reload >/dev/null 2>&1 || :
systemctl reload dbus.service >/dev/null 2>&1 || :
if [ "$1" -eq 1 ]; then
    systemctl enable --now mifs-osdd.service >/dev/null 2>&1 || :
else
    systemctl try-restart mifs-osdd.service >/dev/null 2>&1 || :
fi

%preun
%systemd_preun mifs-osdd.service

%postun
%systemd_postun_with_restart mifs-osdd.service
systemctl reload dbus.service >/dev/null 2>&1 || :

%files
%license LICENSE
%doc README.md
%dir %{_libexecdir}/mifs-osd
%{_libexecdir}/mifs-osd/mifs_osd/
%{_libexecdir}/mifs-osd/mifs-osdd
%{_datadir}/mifs-osd/
%{_datadir}/dbus-1/system.d/org.mechrevo.Mifs.conf
%{_unitdir}/mifs-osdd.service
%config(noreplace) %{_sysconfdir}/modules-load.d/mifs-osd.conf

%files gnome
%{_datadir}/gnome-shell/extensions/%{ext_uuid}/

%files kde
%{_libexecdir}/mifs-osd/mifs_osd_kde/
%{_libexecdir}/mifs-osd/mifs_osd_settings/
%{_libexecdir}/mifs-osd/mifs-osd-kde
%{_libexecdir}/mifs-osd/mifs-osd-settings
%{_bindir}/mifs-osd-kde
%{_bindir}/mifs-osd-settings
%{_datadir}/applications/mifs-osd-settings.desktop
%config(noreplace) %{_sysconfdir}/xdg/autostart/mifs-osd-kde.desktop

%changelog
* Tue Dec 01 2026 zyp556678 <taitanyunluo2@126.com> - 1.2.2-1
- Ignore external keyboard backlight changes from UPower (e.g. idle dim/wake)

* Tue Dec 01 2026 zyp556678 <taitanyunluo2@126.com> - 1.2.1-1
- Recommend acpi-call-dkms and ship one-click Fedora installer

* Tue Dec 01 2026 zyp556678 <taitanyunluo2@126.com> - 1.2.0-1
- Add Fedora/RPM packaging with daemon, -gnome, and -kde subpackages
- Add GNOME Shell 51 compatibility in metadata.json
