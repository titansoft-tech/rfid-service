# Contributing

Thanks for your interest in contributing! This guide explains how to set up your environment, run the project, and open pull requests.

## Getting Started

1. Fork the repo and clone your fork
2. Create a virtual environment and install deps

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# bash/zsh: source .venv/bin/activate
python -m pip install -U pip
pip install -r requirements.txt
```

3. Copy the example config

```bash
# Windows
copy src\config.example.yaml src\config.yaml
# macOS/Linux
# cp src/config.example.yaml src/config.yaml
```

4. Run the API locally

```bash
uvicorn src.main:app --reload --port 8003
```

5. Run tests

```bash
pytest -q
```

## Coding Standards
- Python 3.11
- Prefer explicit, readable code
- Timestamps are UTC ISO-8601
- Keep public APIs typed; avoid broad `except Exception` without logging

## Commit & PR Process
- Create a feature branch from `main`
- Use clear commit messages (Conventional Commits preferred)
- Include tests for new features/bugfixes
- Ensure `pytest -q` passes locally
- Open a Pull Request and fill the template

## Issues & Discussion
- Use GitHub Issues for bugs and feature requests
- Include environment details and reproduction steps

## Security
- Do not file security issues publicly. See SECURITY.md for private disclosure instructions.
