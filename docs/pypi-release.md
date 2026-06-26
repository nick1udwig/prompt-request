# PyPI Release Checklist (`prr-gg`)

## 0) Confirm licensing metadata

Before first public release, add a `LICENSE` file and set matching metadata in
`pyproject.toml` (license field and classifier) if you want an explicit OSS license.

## 1) Bump version

Edit `prr_gg/_version.py`:

```python
__version__ = "X.Y.Z"
```

Version in `pyproject.toml` is dynamic and reads from this file.

## 2) Local sanity checks

```bash
uvx -n --from . python -m compileall prr_gg
uvx -n --from . python -m prr_gg --help
uvx -n --from . python -m prr_gg publish --help
```

## 3) Build distribution artifacts

If `python -m build` is available:

```bash
python -m build
```

Or with uvx:

```bash
uvx --from build python -m build
```

Expected outputs:

- `dist/prr_gg-X.Y.Z.tar.gz`
- `dist/prr_gg-X.Y.Z-py3-none-any.whl`

## 4) Validate metadata before upload

```bash
uvx --from twine twine check dist/*
```

## 5) Publish

TestPyPI:

```bash
uvx --from twine twine upload --repository testpypi dist/*
```

PyPI:

```bash
uvx --from twine twine upload dist/*
```

## 6) Post-release verification

```bash
uvx --from prr-gg prr-gg --version
uvx --from prr-gg prr-gg --help
```

Confirm CLI entrypoint is `prr-gg`.
