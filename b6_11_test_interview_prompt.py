"""Test system prompt của interview_generator với 5 case (3 hợp lệ + 2 edge case).

Chạy:  .venv/bin/python b6_11_test_interview_prompt.py          (in kết quả kiểm tra)
       .venv/bin/python b6_11_test_interview_prompt.py -v       (in cả nội dung câu trả lời)
"""
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from b6_10_writer_assistant import client, model
from b6_11_interview_generator import SYSTEM_PROMPT, build_request

VALID = [
    ("SWE Junior",   "Software Engineer", "Junior", ["Python", "React"]),
    ("PM Senior",    "Product Manager",   "Senior", ["B2B", "analytics"]),
    ("Sales Staff",  "Sales",             "Staff",  ["Enterprise", "new market"]),
]
EDGE = [
    ("Role không tồn tại", "Ninja",             "Senior", ["Stealth"]),
    ("Level không rõ",     "Software Engineer", "Medium", ["Python"]),
]


def generate(role, level, focus):
    resp = client.messages.create(
        model=model, system=SYSTEM_PROMPT, max_tokens=4500, temperature=0.7,
        messages=[{"role": "user", "content": build_request(role, level, focus)}],
    )
    return resp.content[0].text, resp.stop_reason, resp.usage.output_tokens


def section(text, title):
    """Lấy nội dung của một nhóm '## <title>...' đến nhóm kế tiếp."""
    m = re.search(rf"^## {title}.*?$(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


def count_q(block):
    return len(re.findall(r"^\d+\.\s+\*\*", block, re.M))


def check_valid(text, stop, focus):
    cjk = re.search(r"[\u3040-\u30ff\u3400-\u9fff]", text)
    beh, tech, cult = section(text, "Behavioral"), section(text, r"Technical"), section(text, "Culture")
    follow = len(re.findall(r"^\s*- Follow-up:", text, re.M))
    tech_focus = " ".join(re.findall(r"^\s*- Focus:\s*(.+)$", tech, re.M)).lower()
    return [
        ("không bị cắt cụt", stop == "end_turn"),
        ("không có ký tự Hán/Nhật lạ", cjk is None),
        ("không hỏi lại (không có [NEEDS_CLARIFICATION])", "[NEEDS_CLARIFICATION]" not in text),
        (f"5 Behavioral (có {count_q(beh)})", count_q(beh) == 5),
        (f"3 Technical (có {count_q(tech)})", count_q(tech) == 3),
        (f"2 Culture fit (có {count_q(cult)})", count_q(cult) == 2),
        (f"10 Follow-up (có {follow})", follow == 10),
        ("Technical phủ mọi focus area", all(f.lower() in tech_focus for f in focus)),
    ]


def which_ok(text, which):
    """Edge case chỉ sai Role (hoặc Level): câu trả lời không được kêu Focus areas là sai."""
    return not re.search(r"focus areas?\W+(không hợp lệ|chưa hợp lệ|không được hỗ trợ)", text, re.I)


def check_edge(text, which):
    first = next((l.strip() for l in text.splitlines() if l.strip()), "")
    valid_values = ["Software Engineer", "Product Manager", "Sales"] if which == "Role" else ["Junior", "Senior", "Staff"]
    return [
        ("dòng đầu là [NEEDS_CLARIFICATION]", first == "[NEEDS_CLARIFICATION]"),
        ("không chê focus area (chỉ nói về giá trị sai)", which_ok(text, which)),
        ("KHÔNG tạo câu hỏi (không có ## Behavioral)", "## Behavioral" not in text),
        ("liệt kê giá trị hợp lệ", all(v in text for v in valid_values)),
    ]


def main():
    verbose = "-v" in sys.argv
    repeat = int(sys.argv[sys.argv.index("-n") + 1]) if "-n" in sys.argv else 1   # chạy mỗi case n lần
    base = [(n, r, l, f, "valid") for n, r, l, f in VALID] + \
           [(n, r, l, f, "Role" if "Role" in n else "Level") for n, r, l, f in EDGE]
    jobs = [(f"{n} #{i + 1}", r, l, f, k) for (n, r, l, f, k) in base for i in range(repeat)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        outs = list(pool.map(lambda j: generate(j[1], j[2], j[3]), jobs))

    failed = 0
    for (name, role, level, focus, kind), (text, stop, out_tok) in zip(jobs, outs):
        checks = check_valid(text, stop, focus) if kind == "valid" else check_edge(text, kind)
        print(f"\n=== {name}: Role={role!r}, Level={level!r}, Focus={focus}  [{out_tok} output tokens]")
        for label, ok in checks:
            print(f"  [{'OK' if ok else 'FAIL'}] {label}")
            failed += not ok
        if verbose or (not all(ok for _, ok in checks) and "-q" not in sys.argv):
            print("  --- output ---\n" + "\n".join("  " + l for l in text.splitlines()))
    print(f"\nTổng: {failed} kiểm tra FAIL")
    return failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
