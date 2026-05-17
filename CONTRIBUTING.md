# Contributing to Smart File & Photo Cleaner

Thank you for considering a contribution! Please follow these guidelines to keep the codebase clean and easy to review.

---

## Getting Started

1. **Fork** the repository and clone your fork locally.
2. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate   # Windows
   pip install -r requirements.txt
   ```

3. Create a **feature branch** from `main`:

   ```bash
   git checkout -b feature/my-improvement
   ```

---

## Code Style

- Follow **PEP 8** for all Python code.
- Keep functions focused and small; prefer explicit over implicit.
- Add type hints to all public function signatures.
- Write docstrings for every public class and method.

---

## Commit Messages

Use the [Conventional Commits](https://www.conventionalcommits.org/) format:

```
<type>(<scope>): <short summary>

[optional body]
[optional footer]
```

| Type | When to use |
|---|---|
| `feat` | New feature |
| `fix` | Bug fix |
| `refactor` | Code restructure (no behaviour change) |
| `perf` | Performance improvement |
| `docs` | Documentation only |
| `chore` | Build/tooling changes |
| `test` | Adding or fixing tests |

**Example:**

```
feat(engine): add strict-pHash 16-bit algorithm for screenshot matching
```

---

## Pull Requests

- Keep PRs **small and focused** — one feature or fix per PR.
- Update `CHANGELOG.md` under `[Unreleased]` with a concise entry.
- Ensure the app launches and core modes (Compare, Single-Folder, Empty Sweep) still work before submitting.
- Link any related issues in the PR description.

---

## Reporting Bugs

Please open a GitHub Issue with:

1. Steps to reproduce
2. Expected behaviour
3. Actual behaviour
4. OS version and Python version
5. Relevant lines from `app.log` (if available)

---

## What NOT to Commit

The following are in `.gitignore` and must **never** be committed:

| File / Pattern | Reason |
|---|---|
| `config.json` | Contains personal folder paths |
| `cache.sqlite` | Large binary; rebuilt automatically |
| `app.log` | Runtime log; not part of source |
| `__pycache__/` | Compiled bytecode |
| `.venv/` | Local virtual environment |
