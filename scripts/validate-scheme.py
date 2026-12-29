"""Validates scheme JSON files against schemas/scheme.schema.json (draft 2020-12).
Usage: python scripts/validate-scheme.py [file.json ...]   (default: samples/InvoiceApproval/scheme.json; exit 1 on error)
Needs: pip install jsonschema
"""
import json, sys, pathlib
from jsonschema import Draft202012Validator, FormatChecker

root = pathlib.Path(__file__).resolve().parents[1]
schema = json.loads((root / "schemas" / "scheme.schema.json").read_text(encoding="utf-8"))
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema, format_checker=FormatChecker())
failed = 0
for arg in sys.argv[1:] or [str(root / "samples" / "InvoiceApproval" / "scheme.json")]:
    doc = json.loads(pathlib.Path(arg).read_text(encoding="utf-8"))
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path))
    print(f"{arg}: {'OK' if not errors else str(len(errors)) + ' error(s)'}")
    for e in errors:
        path = "/".join(str(p) for p in e.absolute_path) or "<root>"
        print(f"  - {path}: {e.message[:200]}")
    failed += bool(errors)
sys.exit(1 if failed else 0)
