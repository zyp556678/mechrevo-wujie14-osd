%global debug_package %{nil}
%global modname acpi_call

Name:           acpi-call-dkms
Version:        1.2.2
Release:        1%{?dist}
Summary:        Linux kernel module enabling ACPI method calls via /proc/acpi/call (DKMS)

License:        GPL-3.0-or-later
URL:            https://github.com/nix-community/acpi_call
Source0:        %{modname}-%{version}.tar.gz

BuildArch:      noarch
Requires:       dkms
Requires:       gcc
Requires:       make
Requires(post): systemd
Requires(post): kmod

%description
A Linux kernel module that enables calls to ACPI methods through
/proc/acpi/call, packaged with DKMS so it rebuilds automatically across
kernel updates.

%prep
%autosetup -n %{modname}-%{version}

%build
sed "s/@@VERSION@@/%{version}/" dkms.conf.in > dkms.conf

%install
install -d -m 0755 %{buildroot}%{_usrsrc}/%{modname}-%{version}
install -m 0644 acpi_call.c Makefile VERSION dkms.conf \
    %{buildroot}%{_usrsrc}/%{modname}-%{version}/

%post
dkms add -m %{modname} -v %{version} >/dev/null 2>&1 || :
dkms autoinstall -m %{modname} -v %{version} || :
modprobe %{modname} >/dev/null 2>&1 || :
systemctl try-restart mifs-osdd.service >/dev/null 2>&1 || :

%preun
if [ "$1" -eq 0 ]; then
    dkms remove -m %{modname} -v %{version} --all >/dev/null 2>&1 || :
fi

%files
%license LICENSE
%doc README.md
%{_usrsrc}/%{modname}-%{version}/

%changelog
* Tue Dec 01 2026 zyp556678 <taitanyunluo2@126.com> - 1.2.2-1
- Package nix-community/acpi_call 1.2.2 with DKMS for Fedora OSD support
