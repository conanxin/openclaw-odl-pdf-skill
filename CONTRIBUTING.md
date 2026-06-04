# Contributing to openclaw-odl-pdf-skill

Thank you for your interest in contributing!

## Getting Started

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/<your-username>/openclaw-odl-pdf-skill.git
   cd openclaw-odl-pdf-skill
   ```
3. Install test dependencies (optional, for local testing):
   ```bash
   python3 -m pip install -r requirements-test.txt  # if present
   ```
4. Create a branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```

## How to Run Tests

### Static Checks Only (No PDF Parsing)

```bash
# Syntax check all shell scripts
for f in tests/*.sh; do bash -n "$f" || echo "FAIL: $f"; done

# Compile check all Python scripts
for f in scripts/*.py; do python3 -m py_compile "$f" || echo "FAIL: $f"; done

# Validate JSON examples
for f in examples/*.json; do python3 -m json.tool "$f" > /dev/null || echo "FAIL: $f"; done

# Check for hardcoded secrets (must be zero findings)
python3 - <<'PYEOF'
import re
from pathlib import Path
secrets = re.compile(r'(api\.minimaxi\.com|(?<![A-Za-z0-9])API_KEY|'
                     r'(?<![A-Za-z0-9])SECRET|<USER>|<HOSTNAME>|'
                     r'sk-cp-|<YOUR_|DESKTOP-)', re.IGNORECASE)
for f in Path('scripts').glob('*.py'):
    content = f.read_text()
    found = secrets.findall(content)
    if found:
        print(f'SECRET IN {f.name}: {found}')
PYEOF
```

### Full Regression Suite (Requires OpenClaw + Model Config)

```bash
python3 scripts/run_release_regression.py --verbose
```

## PR Checklist

Before opening a pull request, verify:

- [ ] No hardcoded API keys, secrets, or tokens in source
- [ ] No hardcoded local paths (use CLI arguments or environment variables)
- [ ] No PDF files in the commit
- [ ] No SQLite/`.db` files in the commit
- [ ] No real output data in `examples/` — use synthetic data
- [ ] Shell scripts pass `bash -n`
- [ ] Python scripts pass `python3 -m py_compile`
- [ ] JSON examples are valid
- [ ] `CHANGELOG.md` updated if applicable
- [ ] `docs/` updated if you added new scripts or changed behavior
- [ ] `examples/` updated if you changed a schema or output format

## What to Contribute

### Welcome
- Bug fixes (with tests)
- Documentation improvements
- New CLI arguments (backward compatible)
- Performance improvements
- Additional example manifests
- Safety boundary clarifications

### Not Accepted
- New runtime dependencies (Python stdlib only)
- Vector DB / embedding model integrations
- Private PDF auto-read features
- Claims of official OpenDataLoader endorsement
- Hardcoded model endpoints (use environment variables)
- Changes that break backward compatibility in patch releases

## Reporting Issues

- Use GitHub Issues for bugs and feature requests
- Include: skill version, OpenClaw version, Python version, OS
- Include minimal reproduction steps (without private PDFs)
- Redact any sensitive paths/data in issue descriptions

## License

By contributing, you agree your contributions will be licensed under the MIT License.
