spec ?= packaging/fedora/lutris.spec
outdir ?= .

.PHONY: srpm
srpm:
	@if ! command -v rpmbuild >/dev/null || ! command -v spectool >/dev/null; then \
		dnf -y install rpm-build rpmdevtools; \
	fi
	@set -eu; \
	sources=$$(mktemp -d); \
	trap 'rm -rf "$$sources"' EXIT; \
	mkdir -p "$(outdir)"; \
	spectool -g -S -C "$$sources" "$(spec)"; \
	rpmbuild -bs --define "_sourcedir $$sources" \
		--define "_srcrpmdir $$(realpath "$(outdir)")" "$(spec)"
