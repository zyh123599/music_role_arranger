#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.gpt_teacher.build_context import build_context, load_json
from src.gpt_teacher.prompts import MOCK_RESPONSE, SYSTEM_PROMPT, build_user_prompt


def main() -> int:
    parser = argparse.ArgumentParser(description="Build structured GPT teacher context and prompt. Does not call an API.")
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--features", required=True)
    parser.add_argument("--segment-id", default=None)
    parser.add_argument("--output", required=True)
    parser.add_argument("--include-prompt", action="store_true")
    args = parser.parse_args()
    context = build_context(load_json(args.analysis), load_json(args.features), segment_id=args.segment_id)
    payload = {"context": context, "mock_response": MOCK_RESPONSE}
    if args.include_prompt:
        payload["system_prompt"] = SYSTEM_PROMPT
        payload["user_prompt"] = build_user_prompt(context)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

