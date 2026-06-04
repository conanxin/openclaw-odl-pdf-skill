# Release Checklist

This checklist is used before each stable release.

## Pre-Release Checklist

### Code Quality
- [ ] All Python scripts pass `python3 -m py_compile`
- [ ] All shell scripts pass syntax check (`bash -n`)
- [ ] All JSON examples are valid (`json.tool`)
- [ ] No hardcoded API keys, tokens, or secrets in source
- [ ] No hardcoded local paths (use environment variables or CLI arguments)
- [ ] No real PDF files copied into the repo
- [ ] No SQLite `.db` or `.sqlite` files in the repo
- [ ] No真实 output data in the repo

### Documentation
- [ ] `README.md` is complete and executable
- [ ] `docs/ARCHITECTURE.md` is up to date
- [ ] `docs/QUICKSTART.md` is up to date
- [ ] `docs/CLI_REFERENCE.md` covers all scripts
- [ ] `docs/ANSWER_PACKAGE_SCHEMA.md` is up to date
- [ ] `docs/SESSION_WORKFLOW.md` is up to date
- [ ] `docs/SAFETY_BOUNDARIES.md` is up to date
- [ ] `docs/LIMITATIONS.md` is up to date
- [ ] `docs/TROUBLESHOOTING.md` is up to date
- [ ] `docs/RELEASE_CHECKLIST.md` is this file

### Examples
- [ ] `examples/sample_batch_manifest.json` is valid JSON
- [ ] `examples/sample_queries.json` is valid JSON
- [ ] `examples/answer_package_example.md` is present
- [ ] `examples/answer_package_schema.md` is present
- [ ] `examples/session_usage.md` is present
- [ ] `examples/public_pdf_sources.md` contains URLs only, no PDF files

### Safety & Security
- [ ] `SECURITY.md` is present and explains how to report vulnerabilities
- [ ] `CONTRIBUTING.md` explains how to avoid committing secrets
- [ ] `.gitignore` excludes: `*.pdf`, `*.sqlite`, `*.db`, `outputs/`, `logs/`, `.env`, `__pycache__/`
- [ ] No `Authorization` or `Bearer` tokens in source
- [ ] No `<OPENCLAW_CONFIGURED_MODEL_ENDPOINT>` in source (use `<OPENCLAW_CONFIGURED_MODEL_ENDPOINT>`)
- [ ] No `<USER>`, `<HOSTNAME>`, or home directory paths in source

### Testing
- [ ] `tests/smoke_test.sh` syntax check passes
- [ ] `tests/release_hardening_test.sh` syntax check passes
- [ ] `tests/session_export_test.sh` syntax check passes (if present)
- [ ] No real PDF parsing during test (static checks only)

### Git
- [ ] `git init` successful in export directory
- [ ] `git add .` successful
- [ ] `git commit -m "..."` successful
- [ ] No remote configured (`git remote -v` returns empty)
- [ ] `git log --oneline` shows correct commit message

### Legal
- [ ] `LICENSE` is MIT (or appropriate for dependencies)
- [ ] `CHANGELOG.md` lists v0.5.0 initial open-source preparation
- [ ] No third-party code copied without appropriate attribution

## Post-Release Checklist

- [ ] Create GitHub release with tag `v0.5.0`
- [ ] Upload `RELEASE_SUMMARY.md` as release notes
- [ ] Verify all scripts are executable
- [ ] Verify documentation links work (local file existence check)

## Version Bump Checklist (for future releases)

- [ ] Bump version in `SKILL.md`
- [ ] Update `CHANGELOG.md` with new version entry
- [ ] Update `RELEASE_SUMMARY.md` in `reports/`
- [ ] Run full regression suite
- [ ] Update this checklist if needed
