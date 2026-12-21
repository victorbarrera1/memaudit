# memaudit

**See what ChatGPT, Claude and Gemini remember about you, and what to delete. memaudit finds sensitive data, contradictions between assistants, stale facts and duplicates in their saved memories.**

![memaudit reads the saved memories of three assistants and lists what to delete now, what is sensitive, what is out of date and where the assistants disagree](docs/demo.gif)

[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![offline](https://img.shields.io/badge/runs-offline-brightgreen)

Every big assistant now keeps a memory of you, and each one shows it on its own settings page. If you use
more than one, nobody tells you that ChatGPT thinks you live in Santiago while Claude thinks you moved, that
Gemini kept your ID number from a form you once pasted, or that half of what they "know" stopped being true
months ago. memaudit puts the lists side by side and answers four questions:

- **What should I delete right now?** Passwords, API keys, ID and card numbers.
- **What is sensitive?** Health, money, your exact address, your kids, other people's private lives.
- **What is out of date?** "Currently", "next month", "is preparing for…", dates that have passed.
- **Where do the assistants disagree about me?** Home, job, employer, diet, language and more.

It also lists facts that more than one assistant keeps, and can write a clean profile you can paste into
any of them. Everything runs on your machine. No dependencies, no network, no account.

## Install

```bash
pipx install git+https://github.com/victorbarrera1/memaudit
```

`uv tool install git+https://github.com/victorbarrera1/memaudit` works too. Python 3.10 or newer.

## Use it

1. Copy each assistant's memory into a text file. `memaudit how` prints where to find it in each app and a
   prompt you can paste into a new chat to get the full list:

   ```text
   List every memory and saved fact you have stored about me, word for word, one per line, starting
   each line with '- '. ...
   ```

2. Run memaudit on the files. It guesses the assistant from the file name; you can also write
   `assistant:path`.

```bash
memaudit chatgpt-memories.txt claude-memory.md gemini-saved-info.json
memaudit work:copilot.txt chatgpt:mine.txt
```

3. Delete or fix what it lists. `--checklist` prints one Markdown checklist per assistant, so you can tick
   items off while you go through each settings page:

```text
## gemini: 3 to delete or fix
- [ ] "My RUT is 12.345.678-5" (mentions identity or card number)
- [ ] "Personal email is sam.rivera@example.com and phone +56 9 8765 4321" (mentions phone or e-mail)
- [ ] "Lives in Santiago, Chile" (different answers for your home)
```

memaudit never changes anything in your accounts. It tells you what to delete and where.

## What it reads

- Plain text or Markdown: one memory per bullet, or one per sentence.
- JSON: a list of strings, or of objects with a `content`, `text`, `memory`, `fact` or `value` field, or an
  object with a `memories`, `items` or `saved_info` list.
- CSV with a `content` or `text` column.

## Options

```text
memaudit [check] FILE... [--today YYYY-MM-DD] [--checklist] [--profile FILE] [--keep-sensitive] [--json]
memaudit how
```

- `--today`: the date to judge staleness against. Defaults to today.
- `--checklist`: per-assistant Markdown checklist instead of the report.
- `--profile FILE`: write one merged profile ("About me", "How I like answers") without duplicates, stale
  facts or sensitive items, to paste into the assistant you keep.
- `--keep-sensitive`: keep sensitive items in that profile.
- `--json`: everything as data.

memaudit exits with status 1 when it finds something to delete right now, so you can use it in a script.

## How it decides

The checks are patterns, in English, Spanish and Portuguese, not a model. That keeps it offline and
predictable, and it also means it can miss things or flag a harmless line. Treat the report as a list to
review, not a verdict.

- **Delete now**: key and token formats (OpenAI, Anthropic, GitHub, AWS, Stripe and generic secrets),
  passwords, card numbers that pass the Luhn check, national ID and passport numbers.
- **Sensitive**: health, money, exact location, contact details, beliefs, children and other people's
  private lives.
- **Out of date**: words that only stay true for a while, and years or months that have passed.
- **Disagreements**: the same kind of fact with different values across assistants.
- **Duplicates**: near-identical memories inside one assistant, and facts shared across assistants.

## Similar tools

| | memaudit | The assistants' own memory pages | Online privacy checkers |
| --- | --- | --- | --- |
| Several assistants at once | yes | no, one each | usually one |
| Finds contradictions between them | yes | no | no |
| Flags keys, IDs, health, money | yes | no | some |
| Flags stale facts | yes | no | no |
| Your memories leave your machine | no | no | yes |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). New patterns are welcome, each with a test that it fires and one that
it does not fire on ordinary text. Please never paste your real memories in an issue.

## License

[MIT](LICENSE)
