Name:       harbour-paniccall
Summary:    One-button voice link between two paired Sailfish devices
Version:    0.1.0
Release:    1
License:    MIT
URL:        https://github.com/MykelSIlver/PanicCall
Source0:    %{name}-%{version}.tar.bz2
Requires:   sailfishsilica-qt5 >= 0.10.9
Requires:   nemo-qml-plugin-configuration-qt5
Requires:   qt5-qtwebsockets
BuildRequires:  pkgconfig(sailfishapp) >= 1.0.2
BuildRequires:  pkgconfig(Qt5Core)
BuildRequires:  pkgconfig(Qt5Qml)
BuildRequires:  pkgconfig(Qt5Quick)
BuildRequires:  pkgconfig(Qt5WebSockets)
BuildRequires:  pkgconfig(Qt5DBus)
BuildRequires:  pkgconfig(mlite5)
BuildRequires:  pkgconfig(gstreamer-1.0)
BuildRequires:  pkgconfig(gstreamer-app-1.0)
BuildRequires:  desktop-file-utils
BuildRequires:  qt5-qttools-linguist
# A genuine BuildRequires, not left soft/optional as originally planned:
# `sfdk build` resets the target snapshot to match this file's
# BuildRequires on every single build, so anything installed by hand via
# `sfdk tools package-install` without also being listed here gets
# silently discarded again at the next build -- that's exactly what
# happened here (confirmed: qt5-qtwebsockets-devel, a real BuildRequires
# below, gets auto-reinstalled every build; nemo-qml-plugin-
# notifications-qt5-devel, installed by hand without a matching entry
# here, did not survive one). The RPM package name differs from the
# pkgconfig name (nemo-qml-plugin-notifications-qt5-devel vs.
# pkgconfig(nemonotifications-qt5)) -- both were confirmed via
# `sfdk tools exec <target> zypper se notification` /
# `rpm -ql nemo-qml-plugin-notifications-qt5-devel`, not guessed.
BuildRequires:  pkgconfig(nemonotifications-qt5)
# Suspend wakeups on real devices. daemon.pro only compiles them in when the
# package is present in the target, so without this entry a device build
# silently loses them (same target-reset behaviour as described above).
BuildRequires:  pkgconfig(keepalive)

%description
Walkie-talkie style panic call between two paired SailfishOS devices,
relayed through a self-hosted server (no WebRTC, no STUN/TURN).

%prep
%setup -q -n %{name}-%{version}

%build
%qmake5
%make_build
pushd daemon
%qmake5
%make_build
popd

%install
%qmake5_install
pushd daemon
%qmake5_install
popd

%files
%defattr(-,root,root,-)
%{_bindir}/%{name}
%{_bindir}/%{name}-daemon
/usr/lib/systemd/user/%{name}-daemon.service
%{_datadir}/%{name}
%{_datadir}/applications/%{name}.desktop
%{_datadir}/icons/hicolor/*/apps/%{name}.png
