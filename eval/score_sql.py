from __future__ import annotations

import re

TOL = 0.005


def numbers_in(text: str) -> list[float]:
    out = []
    for m in re.findall(r"-?\$?\d[\d,]*\.?\d*", text or ""):
        try:
            out.append(float(m.replace("$", "").replace(",", "")))
        except ValueError:
            pass
    return out


def close(a: float, b: float) -> bool:
    if b == 0:
        return abs(a) < 1e-9
    return abs(a - b) / abs(b) <= TOL


def score(expected: list[float], answer: str, rows: list[dict]) -> dict:
    found = numbers_in(answer)
    for r in rows or []:
        found += [float(v) for v in r.values() if isinstance(v, (int, float))]
    found += [f / 100 for f in numbers_in(answer)]
    hits = [e for e in expected if any(close(f, e) for f in found)]
    in_answer = [e for e in expected if any(close(f, e) or close(f / 100, e) for f in numbers_in(answer))]
    return {"expected": expected, "matched_in_rows_or_text": len(hits), "total": len(expected),
            "in_answer_text": len(in_answer), "pass": len(in_answer) == len(expected)}


if __name__ == "__main__":
    print(score([60811.68], "EMEA Q2 2023 revenue was $60,811.68 [5].", []))
