"""Review code theo style guide của công ty, chỉ ra từng dòng vi phạm (Data Analyst, report generation).

Chạy:  .venv/bin/python b6_20_code_reviewer.py            (review code mẫu có lỗi + code sạch, rồi đối chiếu đáp án)
       .venv/bin/python b6_20_code_reviewer.py file.py    (review file của bạn bằng style guide bên dưới)
"""
import json
import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"

SEVERITIES = {"high", "medium", "low"}
MAX_LINE_LENGTH = 100          # phải khớp với quy tắc S8 trong style guide

PREFILL = "```json"      # KHÔNG kết thúc bằng "\n" (API trả 400)
STOP = ["```"]

# ---------------------------------------------------------------------------
# Dữ liệu đầu vào mẫu: style guide, tests, code có lỗi, code sạch
# ---------------------------------------------------------------------------
COMPANY_STYLE_GUIDE = """S1. Function and variable names use snake_case.
S2. Every function has type hints for all parameters and for the return value.
S3. Never use a bare `except:`. Catch specific exceptions and do not silence them with `pass`.
S4. No magic numbers: put numeric constants with a business meaning in a named UPPER_CASE constant.
S5. Every function has a docstring that says what it returns.
S6. Do not use print() in report code. Use the logging module.
S7. Build file paths with pathlib.Path, not os.path.
S8. Maximum line length is 100 characters.
S9. pandas: no iterrows() for calculations (use vectorised operations) and no inplace=True."""

EXISTING_TESTS = '''import pandas as pd
from report import generate_report


def test_total_for_region(tmp_path):
    pd.DataFrame({"region": ["north", "south"], "amount": [100.0, 50.0]}).to_csv(tmp_path / "sales.csv", index=False)
    result = generate_report(tmp_path, "north")
    assert result["region"] == "north"
    assert result["rows"] == 1
    assert round(result["total"], 2) == 110.0       # 100 * 1.1 (tax)


def test_report_file_is_written(tmp_path):
    pd.DataFrame({"region": ["north"], "amount": [10.0]}).to_csv(tmp_path / "sales.csv", index=False)
    generate_report(tmp_path, "north")
    assert (tmp_path / "north_report.csv").exists()
'''

BAD_CODE = '''import os
import pandas as pd


def GenerateReport(path, region):
    df = pd.read_csv(os.path.join(path, "sales.csv"))
    df = df[df["region"] == region]
    total = 0
    for _, row in df.iterrows():
        total += row["amount"] * 1.1
    print("Total for", region, total)
    try:
        df.to_csv(os.path.join(path, region + "_report.csv"), index=False)
    except:
        pass
    df.dropna(inplace=True)
    return {"region": region, "total": total, "rows": len(df), "note": "This line is far too long and keeps going well past the one hundred character limit"}
'''

CLEAN_CODE = '''import logging
from pathlib import Path

import pandas as pd

TAX_RATE = 1.1
logger = logging.getLogger(__name__)


def generate_report(folder: Path, region: str) -> dict:
    """Return the region, the total amount including tax, and the row count."""
    df = pd.read_csv(folder / "sales.csv")
    df = df[df["region"] == region].dropna()
    total = float((df["amount"] * TAX_RATE).sum())
    logger.info("Total for %s: %s", region, total)
    try:
        df.to_csv(folder / f"{region}_report.csv", index=False)
    except OSError:
        logger.exception("Cannot write report for %s", region)
        raise
    return {"region": region, "total": total, "rows": len(df)}
'''


# ---------------------------------------------------------------------------
# Review
# ---------------------------------------------------------------------------
def number_lines(code: str) -> str:
    """Thêm số dòng và độ dài (ký tự) ở đầu mỗi dòng. Claude không tự đếm dòng hay ký tự chính xác."""
    return "\n".join(f"{i:>3}|{len(line):>4}| {line}" for i, line in enumerate(code.splitlines(), 1))


def build_prompt(user_code: str, company_style_guide: str, existing_tests: str) -> str:
    return f"""Data Analyst — Report generation

<code>
{number_lines(user_code)}
</code>

<style_guide>
{company_style_guide}
</style_guide>

<tests>
{existing_tests}
</tests>

Review code against style guide. Point to specific lines.

Rules for the review:
- Each line of <code> starts with "line number|length in characters|". Use these numbers (never count yourself). They are not part of the code.
- For a rule about a whole function (missing docstring, missing type hints, function naming), cite the line of its `def`.
- For any other rule, cite the line that contains the offending code itself: the `except:` line (not the `try:` line), the line where a magic number appears (not where its variable is initialised). Never mention a different line number inside "issue".
- 0 and 1 used as starting values are not magic numbers.
- "code" must be the exact text of that line, copied word for word without the line number and length prefix.
- Report only violations of the rules in <style_guide>, and cite the rule id (for example "S3"). Do not report anything else.
- One finding per (rule, line). If the same rule is broken on several lines, report each line.
- The suggestion must keep the existing <tests> passing. Do not change behaviour that the tests check.
- If nothing is wrong, return an empty findings list. Do not invent problems.

Return JSON only:
{{"findings": [{{"line": 5, "rule": "S1", "severity": "low", "code": "def MyFunc(x):", "issue": "...", "suggestion": "..."}}],
  "summary": "one sentence"}}
severity is one of: high, medium, low."""


def validate(result: dict, code: str, rule_ids: set[str]) -> None:
    """Raise ValueError nếu sai định dạng, dòng không tồn tại hoặc rule không có trong style guide."""
    if not isinstance(result, dict) or not isinstance(result.get("findings"), list) or not isinstance(result.get("summary"), str):
        raise ValueError(f"Cần có 'findings' (list) và 'summary' (str), nhận được: {result!r}")
    n_lines = len(code.splitlines())
    for f in result["findings"]:
        if not isinstance(f, dict) or not {"line", "rule", "severity", "code", "issue", "suggestion"} <= set(f):
            raise ValueError(f"finding thiếu trường: {f!r}")
        if not isinstance(f["line"], int) or not 1 <= f["line"] <= n_lines:
            raise ValueError(f"dòng {f['line']!r} không tồn tại (code có {n_lines} dòng)")
        actual = code.splitlines()[f["line"] - 1]
        if f["code"].strip() != actual.strip():                 # chặn finding gắn sai dòng hoặc bịa ra
            raise ValueError(f"dòng {f['line']} thật là {actual.strip()!r}, nhưng finding ghi {f['code'].strip()!r}")
        if f["rule"] == "S8" and len(actual) <= MAX_LINE_LENGTH:
            raise ValueError(f"S8 ở dòng {f['line']} nhưng dòng chỉ dài {len(actual)} ký tự")
        if f["rule"] not in rule_ids:
            raise ValueError(f"rule {f['rule']!r} không có trong style guide")
        if f["severity"] not in SEVERITIES:
            raise ValueError(f"severity không hợp lệ: {f['severity']!r}")


def review_code(user_code: str, company_style_guide: str = COMPANY_STYLE_GUIDE,
                existing_tests: str = EXISTING_TESTS, retries: int = 2) -> dict:
    prompt = build_prompt(user_code, company_style_guide, existing_tests)
    rule_ids = {line.split(".")[0].strip() for line in company_style_guide.splitlines() if line.strip()}
    messages = [{"role": "user", "content": prompt}]
    last_error = None
    for _ in range(retries + 1):
        response = client.messages.create(
            model=model,
            max_tokens=3000,
            temperature=0,
            messages=messages + [{"role": "assistant", "content": PREFILL}],
            stop_sequences=STOP,
        )
        if response.stop_reason == "max_tokens":
            last_error = ValueError("Kết quả bị cắt vì hết max_tokens")
            continue
        text = response.content[0].text.strip()
        try:
            result = json.loads(text)
            validate(result, user_code, rule_ids)
            return result
        except (json.JSONDecodeError, ValueError) as e:
            last_error = e
            # temperature=0 nên gửi lại y nguyên sẽ ra y nguyên: phải báo lý do bị từ chối để Claude sửa
            messages += [
                {"role": "assistant", "content": text},
                {"role": "user", "content": f"Your answer was rejected: {e}\n"
                                            "Return the corrected JSON only. Remove or fix any finding that is wrong."},
            ]
    raise last_error


def show(result: dict, code: str) -> None:
    lines = code.splitlines()
    for f in sorted(result["findings"], key=lambda f: f["line"]):
        print(f"  dòng {f['line']:>2} [{f['rule']}] ({f['severity']}) {f['issue']}")
        print(f"          code      : {lines[f['line'] - 1].strip()[:90]}")
        print(f"          gợi ý sửa : {f['suggestion']}")
    print(f"  Tóm tắt: {result['summary']}")


# ---------------------------------------------------------------------------
# Kiểm tra: code mẫu có lỗi cài sẵn -> phải bắt đúng (rule, dòng)
# ---------------------------------------------------------------------------
def line_of(code: str, snippet: str) -> list[int]:
    return [i for i, line in enumerate(code.splitlines(), 1) if snippet in line]


def self_test() -> None:
    # (rule, đoạn code nơi lỗi nằm). Chỉ cần báo đúng một trong các dòng chứa đoạn đó.
    planted = [
        ("S1", "def GenerateReport"),
        ("S2", "def GenerateReport"),
        ("S5", "def GenerateReport"),
        ("S7", "os.path.join"),
        ("S9", "iterrows"),
        ("S4", "1.1"),
        ("S6", "print("),
        ("S3", "except:"),
        ("S9", "inplace=True"),
        ("S8", "This line is far too long"),
    ]

    print("===== 1. Code có lỗi cài sẵn =====")
    result = review_code(BAD_CODE)
    show(result, BAD_CODE)
    found = {(f["rule"], f["line"]) for f in result["findings"]}
    print("\nĐối chiếu với lỗi đã cài:")
    thieu = 0
    for rule, snippet in planted:
        lines = line_of(BAD_CODE, snippet)
        ok = any((rule, n) in found for n in lines)
        thieu += not ok
        print(f"  {'✅' if ok else '❌'} {rule} tại dòng {lines}  ({snippet!r})")
    planted_rules_lines = {(r, n) for r, s in planted for n in line_of(BAD_CODE, s)}
    extra = sorted(found - planted_rules_lines)
    print(f"  Bỏ sót {thieu}/{len(planted)} lỗi. Báo thêm ngoài danh sách đã cài (cần xem bằng mắt): {extra or 'không'}")

    print("\n===== 2. Code đã đúng style guide: không được báo lỗi =====")
    try:
        clean = review_code(CLEAN_CODE)
    except ValueError as e:
        print(f"  ❌ Claude liên tục báo lỗi sai và bộ kiểm tra từ chối: {e}")
        return
    if clean["findings"]:
        print("  ❌ Báo lỗi trên code sạch (false positive):")
        show(clean, CLEAN_CODE)
    else:
        print("  ✅ Không có finding nào.", f"Tóm tắt: {clean['summary']}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        code = Path(sys.argv[1]).read_text(encoding="utf-8")
        show(review_code(code), code)
    else:
        self_test()
