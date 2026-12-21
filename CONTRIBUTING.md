# Contributing to memaudit

Thanks for helping. The most useful contribution is **a memory that memaudit flags wrongly, or misses**: the apps
change how they show memories without notice. Open an issue with a made-up memory written the same way
Please never paste your real memories in an issue.

## Set up

```bash
git clone https://github.com/victorbarrera1/memaudit
cd memaudit
python -m venv .venv && . .venv/bin/activate
pip install -e . pytest ruff
python -m pytest -q
```

`python scripts/demo_memories.py ./demo-memories` writes synthetic memory lists for three assistants,
so you can try changes without touching your own data.

## Branches

The project uses git flow:

- `main` holds released versions only, each with a tag (`v0.1.0`).
- `develop` is where work comes together.
- Start new work on `feature/<short-name>` from `develop`, and open the pull request against `develop`.
- Bug fixes for a release go on `fix/<short-name>`.
- Releases are cut on `release/<version>`, merged into `main` and tagged, then merged back into `develop`.

Merges use `git merge --no-ff` so each feature stays visible in the history.

## Commits

Small commits, one topic each, in the form `type(scope): description`, for example
`fix(claude): read conversations that use "messages" instead of "chat_messages"`.
Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`. Keep each commit green.

## Rules for the code

- No runtime dependencies. Standard library only, Python 3.10+.
- Nothing leaves the machine: no network calls, no telemetry.
- Every check works offline with patterns, in English, Spanish and Portuguese. A new pattern needs a test that it fires and a test that it does not fire on ordinary text.
- memaudit never deletes anything: it tells you what to delete and where.
- Tests use synthetic data only. Fake secrets are assembled at run time so the repository never holds
  a string that looks like a real key.

## Before you open a pull request

```bash
ruff format src tests scripts
ruff check src tests scripts
python -m pytest -q
```

If you change the output, regenerate the demo with `pip install pillow && python scripts/demo_gif.py`.
