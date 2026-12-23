# Project Instructions

You are working on the Automated Documentation Sync
project.

## Technology

- Python 3.12+
- Pytest
- Ruff
- PyYAML

## Coding Standards

1. Follow PEP 8.
2. Use type hints.
3. Write modular and reusable functions.
4. Avoid duplicated code.
5. Handle exceptions explicitly.
6. Do not hardcode credentials.
7. Never log access tokens or secrets.
8. Use pathlib for filesystem operations.
9. Keep business logic separate from I/O.
10. Add meaningful docstrings.

## Testing Standards

1. Use pytest.
2. Cover positive and negative scenarios.
3. Test missing files.
4. Test empty repositories.
5. Test invalid configurations.
6. Test API and filesystem failures.
7. Use fixtures and temporary directories.

## Documentation Standards

1. Use Markdown.
2. Do not invent technical details.
3. Keep documentation consistent with implementation.
4. Validate generated documentation.
5. Never publish generated changes without approval.

## Engineering Rules

- Read requirements.md before implementation.
- Follow architecture.md.
- Follow impl-plan.md.
- Do not implement out-of-scope functionality.
- Request human approval for significant design changes.
- Run relevant tests after modifications.