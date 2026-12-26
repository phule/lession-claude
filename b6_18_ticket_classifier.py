"""Phân loại support ticket thành category + priority (few-shot prompt, trả về JSON).

Chạy:  .venv/bin/python b6_18_ticket_classifier.py                       (chạy bộ test có sẵn)
       .venv/bin/python b6_18_ticket_classifier.py "App crashes on login"  (phân loại một ticket)
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"

CATEGORIES = {"Bug", "Feature_Request", "Billing", "Other"}
PRIORITIES = {"High", "Medium", "Low"}

# Lưu ý: KHÔNG dùng .format() hay f-string cho prompt này. Các ví dụ JSON chứa dấu { }
# nên .format() sẽ báo KeyError. Ta chỉ thay đúng chỗ {ticket_text} bằng .replace().
PROMPT = """Classify support ticket into category and priority.

<categories>
- Bug: technical error, crash, broken feature
- Feature_Request: suggestion, wish list
- Billing: invoice, payment, refund
- Other: misc
</categories>

<priorities>
- High: system down, data loss, major billing error
- Medium: feature broken but workaround exists
- Low: minor issue, feature request, questions
</priorities>

<examples>
<example>
<ticket>App crashes when I click Save</ticket>
<output>{"category": "Bug", "priority": "High"}</output>
</example>
<example>
<ticket>Would be nice to have dark mode</ticket>
<output>{"category": "Feature_Request", "priority": "Low"}</output>
</example>
<example>
<ticket>Invoice total is wrong</ticket>
<output>{"category": "Billing", "priority": "High"}</output>
</example>
</examples>

<guidelines>
- Return JSON with exactly 2 fields: category, priority
- Base priority on impact (not urgency in language)
- If ambiguous category, prefer more specific
</guidelines>

Now classify:
<ticket>{ticket_text}</ticket>"""

PREFILL = "```json"      # KHÔNG kết thúc bằng "\n" (API trả 400)
STOP = ["```"]


def validate(result) -> None:
    """Raise ValueError nếu kết quả không đúng định dạng yêu cầu."""
    if not isinstance(result, dict) or set(result) != {"category", "priority"}:
        raise ValueError(f"Cần đúng 2 trường category và priority, nhận được: {result!r}")
    if result["category"] not in CATEGORIES:
        raise ValueError(f"category không hợp lệ: {result['category']!r}")
    if result["priority"] not in PRIORITIES:
        raise ValueError(f"priority không hợp lệ: {result['priority']!r}")


def classify_ticket(ticket_text: str, retries: int = 2) -> dict:
    """Trả về {"category": ..., "priority": ...}. Thử lại nếu Claude trả JSON sai."""
    if not ticket_text.strip():
        raise ValueError("Ticket rỗng")

    prompt = PROMPT.replace("{ticket_text}", ticket_text.strip())
    last_error = None
    for _ in range(retries + 1):
        response = client.messages.create(
            model=model,
            max_tokens=100,
            temperature=0,
            messages=[
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": PREFILL},
            ],
            stop_sequences=STOP,
        )
        try:
            result = json.loads(response.content[0].text.strip())
            validate(result)
            return result
        except (json.JSONDecodeError, ValueError) as e:
            last_error = e
    raise last_error


# ---------------------------------------------------------------------------
# Dữ liệu thử. "expected" = đáp án mong đợi (chỉ ghi cho ca rõ ràng).
# expected = None: ca mơ hồ, chỉ để xem Claude chọn gì, không tính đúng/sai.
# ---------------------------------------------------------------------------
TEST_CASES = [
    # Ca rõ ràng
    {"ticket": "The whole system is down, nobody on my team can log in since this morning.",
     "expected": ("Bug", "High")},
    {"ticket": "App crashes when I click Save and my last hour of work is gone.",
     "expected": ("Bug", "High")},
    {"ticket": "Export to CSV button does nothing, but I can copy the table into Excel instead.",
     "expected": ("Bug", "Medium")},
    {"ticket": "The tooltip on the settings page has a typo.",
     "expected": ("Bug", "Low")},
    {"ticket": "It would be great to have a calendar view for tasks.",
     "expected": ("Feature_Request", "Low")},
    {"ticket": "I was charged twice for my December subscription, the invoice total is double.",
     "expected": ("Billing", "High")},
    {"ticket": "Can you send me a copy of last month's invoice?",
     "expected": ("Billing", "Low")},
    {"ticket": "Do you have an office in Hanoi?",
     "expected": ("Other", "Low")},
    # Kiểm tra quy tắc "ưu tiên theo tác động, không theo giọng điệu"
    {"ticket": "URGENT!!! ASAP!!! PLEASE add dark mode RIGHT NOW!!!",
     "expected": ("Feature_Request", "Low")},
    {"ticket": "hi, small thing, the whole database seems to be wiping customer records when we import. no rush",
     "expected": ("Bug", "High")},
    # Ngôn ngữ khác
    {"ticket": "Ứng dụng bị treo mỗi khi mình bấm Lưu, mất hết dữ liệu vừa nhập.",
     "expected": ("Bug", "High")},
    # Ca mơ hồ: không tính đúng/sai
    {"ticket": "I was charged but the app also crashed at checkout, so I'm not sure the order went through.",
     "expected": None},
    {"ticket": "Refund still not received after 2 weeks.",
     "expected": None},
    {"ticket": "Search is slow sometimes.",
     "expected": None},
]


def main():
    def run(case):
        try:
            return classify_ticket(case["ticket"]), None
        except Exception as e:
            return None, e

    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(run, TEST_CASES))

    dung = tong = 0
    for case, (result, error) in zip(TEST_CASES, results):
        exp = case["expected"]
        if error:
            mark, got = "💥", f"LỖI: {error}"
        else:
            got = (result["category"], result["priority"])
            if exp is None:
                mark = "❔"
            else:
                tong += 1
                ok = got == exp
                dung += ok
                mark = "✅" if ok else "❌"
        extra = f"   (mong đợi {exp})" if exp and mark == "❌" else ""
        print(f"{mark} {str(got):<32} {case['ticket'][:70]}{extra}")

    print(f"\nĐúng {dung}/{tong} ca có đáp án. (❔ = ca mơ hồ, xem bằng mắt)")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(classify_ticket(" ".join(sys.argv[1:])), ensure_ascii=False))
    else:
        main()
