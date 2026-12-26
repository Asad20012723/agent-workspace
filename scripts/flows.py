"""Export or import Langflow flows: python3 scripts/flows.py export|import"""
import json
import sys

import lf

FLOWS = lf.ROOT / "flows"


def scrub(flow):
    """Blank every secret field so exports never contain keys."""
    for node in flow["data"]["nodes"]:
        for field in node["data"].get("node", {}).get("template", {}).values():
            if isinstance(field, dict) and (field.get("password") or field.get("_input_type") == "SecretStrInput"):
                if field.get("load_from_db") and field.get("value") == "ANTHROPIC_API_KEY":
                    continue  # the name of a Langflow global variable, not a key
                field["value"] = ""
                field["load_from_db"] = False
    return flow


def main():
    if sys.argv[1:] == ["export"]:
        FLOWS.mkdir(exist_ok=True)
        for name, flow in lf.flows().items():
            keep = {k: flow.get(k) for k in ("name", "description", "endpoint_name", "data", "last_tested_version")}
            (FLOWS / f"{name}.json").write_text(json.dumps(scrub(keep), indent=1, ensure_ascii=False) + "\n")
            print("exported", name)
    elif sys.argv[1:] == ["import"]:
        for path in sorted(FLOWS.glob("*.json")):
            print(lf.save(json.loads(path.read_text())), path.stem)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
