Name:           grab
Version:        1.2.0
Release:        1%{?dist}
Summary:        Download videos with a small desktop front-end for yt-dlp
License:        MIT
URL:            https://vanguardarts.vip/
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch
# On RHEL / Rocky / Alma, python3-pyside6 lives in EPEL.
Requires:       python3, python3-pyside6, yt-dlp, ffmpeg

%description
Grab is a small desktop front-end for yt-dlp. Paste one or more links, pick
a quality preset, and download video and audio from YouTube, Facebook,
Instagram, TikTok and ~1,800 other sites, with live progress and optional
browser-login support for private and age-restricted content.

%prep
%setup -q

%install
mkdir -p %{buildroot}%{_bindir} %{buildroot}%{_datadir}/grab \
         %{buildroot}%{_datadir}/applications %{buildroot}%{_datadir}/icons/hicolor
install -m 644 app.py %{buildroot}%{_datadir}/grab/app.py
cat > %{buildroot}%{_bindir}/grab <<'EOF'
#!/usr/bin/env bash
exec python3 /usr/share/grab/app.py "$@"
EOF
chmod 755 %{buildroot}%{_bindir}/grab
install -m 644 grab.desktop %{buildroot}%{_datadir}/applications/grab.desktop
cp -r hicolor/* %{buildroot}%{_datadir}/icons/hicolor/

%files
%{_bindir}/grab
%{_datadir}/grab/app.py
%{_datadir}/applications/grab.desktop
%{_datadir}/icons/hicolor/scalable/apps/grab.svg
%{_datadir}/icons/hicolor/*/apps/grab.png

%changelog
* Sun Dec 20 2026 Vanguard Arts SRL <https://vanguardarts.vip/> - 1.2.0-1
- Add "Check for updates" for both Grab and yt-dlp
- Fix YouTube 403 by keeping yt-dlp up to date

* Sun Dec 06 2026 Vanguard Arts SRL <https://vanguardarts.vip/> - 1.1.0-1
- In-app yt-dlp dependency check with one-click auto-install
- Cross-platform support for Windows and macOS

* Sun Dec 06 2026 Vanguard Arts SRL <https://vanguardarts.vip/> - 1.0.0-1
- Initial release
