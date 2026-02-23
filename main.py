#!/usr/bin/env python3
# reads json input, runs planner, prints or saves result
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spica_engine.engine import run


def main() -> None:
    default_input = Path(__file__).parent / "sample_input.json"
    input_path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_input
    output_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None

    if not input_path.exists():
        print(f"Error: input file not found: {input_path}", file=sys.stderr)
        print("Run with no args to use sample_input.json:  python main.py", file=sys.stderr)
        sys.exit(1)

    with open(input_path, encoding="utf-8") as f:
        data = json.load(f)

    result = run(data)

    out = json.dumps(result, indent=2)
    if output_path:
        Path(output_path).write_text(out, encoding="utf-8")
        print(f"Wrote result to {output_path}")
    else:
        print(out)


if __name__ == "__main__":
    main()
