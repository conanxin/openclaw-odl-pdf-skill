# Security Policy

## What to Report

Please **do not** file public GitHub issues for security vulnerabilities. Instead, follow the process below.

Examples of issues that should be reported privately:
- Authentication/authorization bypass
- Path traversal in file operations
- Unintended file deletion or overwriting
- Exposure of API keys or tokens through output files
- Unintended PDF content leakage

## How to Report

1. **Do not** open a public GitHub issue
2. Email the maintainer directly or use your organization's private security reporting channel
3. Include as much detail as possible:
   - Affected version
   - Steps to reproduce
   - Expected vs actual behavior
   - Any relevant logs (with sensitive data redacted)

## What We Promise

- We will acknowledge reports within 48 hours
- We will provide a timeline for fix disclosure
- We will credit reporters (unless opted out)
- We will release a fix in the next patch version

## What NOT to Submit

Please do not submit reports about:
- Missing API keys — use environment variable configuration (see `docs/QUICKSTART.md`)
- Local path exposure — use CLI arguments instead of hardcoded paths
- Missing authentication on third-party services
- Issues caused by private PDFs that should not have been processed

## Secure Usage Guidelines

### Do
- Use environment variables for API keys: `export OPENAI_API_KEY=...`
- Use CLI arguments for file paths: `--input /path/to/file.pdf`
- Review `session_events.jsonl` before sharing exports
- Use `--retrieval-store` with a path inside your project directory
- Verify PDF sources before processing

### Never Do
- Do not commit `.env` files
- Do not hardcode absolute paths in scripts
- Do not process private PDFs without explicit authorization
- Do not share `session_export.tar.gz` without reviewing contents
- Do not include real PDF files in git commits
- Do not use `Authorization: Bearer <token>` in code — use environment variables

## Secure File Handling

The skill never:
- Deletes files automatically (cleanup is dry-run by default)
- Overwrites `session_metadata.json` without creating a backup
- Executes shell commands from PDF content
- Reads PDFs outside the explicitly specified input path
