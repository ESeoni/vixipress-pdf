# Contributing

Thanks for helping make local PDF compression easier and safer.

VixiPress PDF is currently one focused tool. Ideas for sibling local document tools are welcome in issues; please discuss larger additions before building them so the project can decide whether they belong here, in a separate VixiPress repository, or in a fork.

## Before you start

- Search existing issues before opening a new one.
- Do not upload private, signed, medical, financial, school, or legal documents to an issue or pull request.
- If a bug depends on a particular PDF structure, create a small synthetic PDF that reproduces it.
- Keep the privacy promise intact: VixiPress PDF must not upload documents, add telemetry, or require an account.

## Development setup

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## Pull requests

- Keep changes focused.
- Add or update tests for behavior changes.
- Explain any change to compression settings with before-and-after file sizes and a note about readability.
- Do not commit generated PDFs, virtual environments, or local configuration.

By contributing, you agree that your contribution will be licensed under the GNU Affero General Public License v3.0 only, the same license as the project.
