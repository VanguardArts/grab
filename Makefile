PREFIX  ?= $(HOME)/.local
NAME     = grab
VERSION  = 1.1.0

.PHONY: install uninstall autostart no-autostart icons screenshots \
	deb rpm flatpak appimage clean

install:
	./install.sh

uninstall:
	./uninstall.sh

autostart:
	./scripts/enable-autostart.sh

no-autostart:
	./scripts/disable-autostart.sh

icons:
	python3 scripts/make_icons.py

screenshots:
	python3 scripts/make_screenshots.py

deb:
	./scripts/build-deb.sh

rpm:
	./scripts/build-rpm.sh

flatpak:
	flatpak-builder --repo=build/flatpak-repo --force-clean build/flatpak \
		packaging/flatpak/com.vanguardarts.grab.yml

appimage:
	./scripts/build-appimage.sh

clean:
	rm -rf build
