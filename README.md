# Studio 5

Foundation for a modular AI platform. This repository starts from scratch. It contains governance, architecture contracts and a tested static gate; it is **not yet a runnable application**.

## Working with ChatGPT

Say what you want in ordinary language. The agent reads `AGENTS.md`, `docs/STATE.md`, `docs/BACKLOG.md` and the relevant module contract. It chooses the scope and acceptance criteria, implements on a branch, runs appropriate checks, and presents a pull request. Only the owner approves merging and production releases.

Examples: “Dodaj galerię zdjęć”, “Napraw opóźnienie czatu”, “Sprawdź wydajność GPU”. No special prompt syntax is required.

## Local checks (Python 3.11+, no external dependencies)

```sh
python -B tools/architecture_gate.py
python -B -m unittest discover -s tests/architecture -v
```

For checks of a proposed commit against trusted main:

```sh
python -B tools/architecture_gate.py --base main --head HEAD
```

Read [owner setup](docs/OWNER_SETUP.md) before allowing changes. Architecture and gate changes require a separate owner-approved process. No production runner is connected to this public repository.
