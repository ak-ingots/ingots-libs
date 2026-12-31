# Commands over every repository of the ecosystem (see repos.txt).
SHELL := /bin/bash
OWNER := ak-ingots
REPOS := $(shell grep -v '^\#' repos.txt)
DEPENDENTS := uv run --quiet --python 3.14 --no-project --with packaging python .github/scripts/dependents.py

.PHONY: help clone hooks pull status check buf prs ci dep-tree dep-behind dep-next dep-try check-prototypes check-prototype

help:
	@echo "clone   clone missing repositories (gh, uses gh auth), then hooks"
	@echo "hooks   the git hooks of hooks/ in every repository"
	@echo "pull    fast-forward every repository"
	@echo "status  branch, local changes and divergence of every repository"
	@echo "check   make check (lint, test) everywhere, dependencies first"
	@echo "buf     the Buf CLI the ecosystem pins, into .cache/ (BUF is its path)"
	@echo "prs     open pull requests across the ecosystem (gh)"
	@echo "ci      last workflow run of every repository (gh)"
	@echo "dep-tree    who depends on whom in the ecosystem"
	@echo "dep-behind  who does not take the latest releases, of OF alone if given; fails then"
	@echo "dep-next    what can move or be released right now"
	@echo "dep-try     the tests of what depends on OF on WITH, its checkout by default"
	@echo "check-prototypes  run the design prototypes, compare mypy with their marks"
	@echo "check-prototype   the same for one, P=docs/design/<topic>/<concept>"

clone:
	@for r in $(REPOS); do [ -d $$r ] || gh repo clone $(OWNER)/$$r; done
	@$(MAKE) -s hooks

# pre-commit (lint and tests) and commit-msg (72 columns); git commit -n
# skips them for a draft
hooks:
	@for r in . $(REPOS); do git -C $$r config core.hooksPath $(CURDIR)/hooks; done

pull:
	@git pull --ff-only
	@for r in $(REPOS); do echo "== $$r"; git -C $$r pull --ff-only || exit 1; done

status:
	@echo "== (meta)"; git status -sb | head -5
	@for r in $(REPOS); do echo "== $$r"; git -C $$r status -sb | head -5; done

# The Buf CLI of the ecosystem, one for every addon linting a gRPC contract
# (ADR 0013): its version is that of the action setup-buf, its CI twin.
BUF_VERSION := $(shell cat .github/actions/setup-buf/version)
BUF := $(CURDIR)/.cache/buf/$(BUF_VERSION)/buf

check: buf
	@for r in $(REPOS); do $(MAKE) -C $$r check BUF=$(BUF) || exit 1; done

buf: $(BUF)

$(BUF):
	@.github/scripts/install-buf.sh $(dir $(BUF))

prs:
	@for r in $(REPOS); do echo "== $$r"; gh pr list -R $(OWNER)/$$r; done

ci:
	@for r in $(REPOS); do echo "== $$r"; gh run list -R $(OWNER)/$$r -L 1; done

# From the last fetch of main of each repository: `git fetch` refreshes it. See
# ADR 0008. OF=ingot-grpcio asks about one package, WITH='ingots==0.32.2' tries
# a published version.
OF ?=
WITH ?= $(CURDIR)/$(OF)

dep-tree:
	@$(DEPENDENTS) tree

dep-behind:
	@$(DEPENDENTS) behind $(OF)

dep-next:
	@$(DEPENDENTS) next

# the tests of a dependent run as its own `make test` does: with the
# PYTHONPATH its Makefile exports (the demo of ingot-starlette)
# A directory is built first: uv keeps its build of one while pyproject.toml
# does not change, and would test the old code.
dep-try:
	@test -n "$(OF)" || { echo "OF=<package> is required"; exit 1; }
	@with="$(WITH)"; if [ -d "$$with" ]; then \
		dist=$$(mktemp -d) && uv build -q --wheel -o "$$dist" "$$with" || exit 1; \
		with=$$(ls "$$dist"/*.whl); \
	fi; \
	failed=""; for r in $$($(DEPENDENTS) list $(OF)); do \
		echo "== $$r ($$(git -C $$r branch --show-current))"; \
		(cd $$r && PYTHONPATH="$$(sed -n 's/^export PYTHONPATH := *//p' Makefile)" \
			uv run --quiet --with "$$with" python -m unittest discover -s tests -t .) \
			|| failed="$$failed $$r"; \
	done; \
	if [ -n "$$failed" ]; then echo "failed:$$failed"; exit 1; fi

# The design prototypes are frozen: each runs, and mypy reports exactly the
# lines marked "# error:", no more, no fewer. This is what CI checks here.
PROTOTYPES := $(wildcard docs/design/*/*/check_types.py)
MYPY := uvx --python 3.14 mypy==2.4.0

check-prototypes:
	@for f in $(PROTOTYPES); do \
		$(MAKE) --no-print-directory check-prototype P=$$(dirname $$f) || exit 1; \
	done

# One prototype, P its directory or its check_types.py.
check-prototype:
	@if [ -z "$(P)" ]; then \
		echo "usage: make check-prototype P=docs/design/<topic>/<concept>"; exit 1; \
	fi
	@d=$(P); d=$${d%/}; d=$${d%/check_types.py}; echo "== $$d"; \
	[ -f $$d/check_types.py ] || { echo "no $$d/check_types.py"; exit 1; }; \
	(cd $$d && uv run --python 3.14 --no-project python check_types.py >/dev/null) || exit 1; \
	expected=$$(cd $$d && grep -Hn '# error:' *.py | cut -d: -f1,2 | sort); \
	actual=$$(cd $$d && $(MYPY) --strict . | grep ': error:' | cut -d: -f1,2 | sort); \
	if [ "$$expected" != "$$actual" ]; then \
		echo "mypy errors differ from the marks:"; \
		diff <(echo "$$expected") <(echo "$$actual"); exit 1; \
	fi
