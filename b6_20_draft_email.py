"""Soạn email chuyên nghiệp từ thông tin người nhận, chủ đề, giọng văn và bối cảnh.

Chạy:  .venv/bin/python b6_20_draft_email.py            (chạy hết các case và kiểm tra)
       .venv/bin/python b6_20_draft_email.py 2          (chỉ chạy case số 2)
"""
import re
import sys

from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"

MIN_WORDS, MAX_WORDS = 100, 150


def call_claude(prompt: str, max_tokens: int = 600, temperature: float = 0.7) -> str:
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Email bị cắt vì hết max_tokens")
    return response.content[0].text.strip()


def draft_email(recipient: dict, topic: str, tone: str, context: str,
                previous_interactions_summary: str = "", sender: dict | None = None) -> str:
    # Không có lịch sử thì nói rõ, để Claude không bịa ra một cuộc trao đổi trước đó
    previous = previous_interactions_summary.strip() or "None (this is the first contact)"
    # Cho Claude biết ai ký tên, nếu không nó sẽ để placeholder kiểu [Your Name]
    sender_info = f"{sender['name']}, {sender['role']} at {sender['company']}" if sender else "unknown"

    prompt = f"""Draft professional email based on below info.

<recipient>
Name: {recipient['name']}
Role: {recipient['role']}
Company: {recipient['company']}
Relationship: {recipient['relationship']}
</recipient>

<topic>{topic}</topic>

<tone>{tone}</tone>

<context>
{context}
</context>

<previous_interactions>
{previous}
</previous_interactions>

<sender>{sender_info}</sender>

Guidelines:
- Length: {MIN_WORDS}-{MAX_WORDS} words (aim for about {(MIN_WORDS + MAX_WORDS) // 2}), counting the greeting and sign-off
- Open with relevant reference to previous interaction (if there is none, open with a brief introduction instead)
- 1 CTA at end: a single clear request in the last paragraph before the sign-off
- Sign off appropriate to tone, followed by the sender's name
- Use only facts given above. Do not invent dates, numbers, names, or actions that are not stated (e.g. do not claim feedback was already applied)
- No placeholders such as [Your Name] or [Link]; if a detail is missing, leave it out

Output only the email body, no subject line."""

    return call_claude(prompt)


# ---------------------------------------------------------------------------
# Dữ liệu thử: mỗi case là một tình huống khác nhau
# ---------------------------------------------------------------------------
TEST_CASES = [
    {
        "name": "Đối tác cũ, theo dõi sau họp (formal)",
        "recipient": {"name": "Linda Tran", "role": "Head of Procurement",
                      "company": "BlueRiver Logistics", "relationship": "existing client"},
        "topic": "Follow up on the pricing proposal for the 2027 contract",
        "tone": "formal",
        "context": "We sent a pricing proposal on 3 December. The new contract would start on 1 February. "
                   "Our sales manager, Minh Pham, can present the details in a 30-minute call.",
        "previous": "Met at the Logistics Summit in November. Linda asked for a volume discount for orders above 500 units.",
    },
    {
        "name": "Khách hàng tiềm năng, lần đầu liên hệ (không có lịch sử)",
        "recipient": {"name": "David Nguyen", "role": "CTO",
                      "company": "Sunrise Retail", "relationship": "prospect"},
        "topic": "Introduce our inventory forecasting tool and propose a demo",
        "tone": "professional but warm",
        "context": "Our tool predicts stock levels per store 4 weeks ahead. "
                   "Sunrise Retail recently opened 12 new stores, so inventory planning is likely a priority.",
        "previous": "",
    },
    {
        "name": "Đồng nghiệp thân, giọng thoải mái (friendly)",
        "recipient": {"name": "Mai", "role": "Product Designer",
                      "company": "our company", "relationship": "close colleague"},
        "topic": "Ask for design feedback on the new onboarding screens before Friday",
        "tone": "friendly and casual",
        "context": "The onboarding flow has 5 screens and the Figma link is ready. "
                   "Engineering starts building on Monday, so feedback is needed by Friday afternoon.",
        "previous": "Mai reviewed the first wireframes last week and suggested shortening the sign-up form.",
    },
    {
        "name": "Xin lỗi vì giao trễ (apologetic)",
        "recipient": {"name": "Robert Kim", "role": "Operations Manager",
                      "company": "Greenfield Foods", "relationship": "long-term client"},
        "topic": "Apologize for the delayed shipment and offer a solution",
        "tone": "apologetic but confident",
        "context": "Order #4821 was due on 10 December and will arrive on 14 December due to a port delay. "
                   "We offer free express shipping on the next order.",
        "previous": "Robert emailed on 11 December asking where the order was.",
    },
]


SENDER = {"name": "Alex Johnson", "role": "Account Executive", "company": "Nimbus Analytics"}


def check(email: str) -> list[str]:
    """Kiểm tra những gì máy kiểm tra được. Trả về danh sách lỗi (rỗng = đạt)."""
    loi = []
    words = len(email.split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        loi.append(f"{words} từ (cần {MIN_WORDS}-{MAX_WORDS})")
    if email.lower().lstrip().startswith("subject"):
        loi.append("có dòng Subject (đã yêu cầu không có)")
    if re.search(r"\[[^\]]+\]", email):
        loi.append(f"còn placeholder: {re.findall(r'\[[^\]]+\]', email)}")
    if SENDER["name"].split()[0] not in email.split("\n")[-1] and SENDER["name"] not in email[-80:]:
        loi.append("chữ ký không có tên người gửi")
    if "```" in email or email.startswith("#"):
        loi.append("có định dạng markdown thừa")
    return loi


def main(only: int | None = None):
    so_loi = 0
    for i, case in enumerate(TEST_CASES, 1):
        if only and i != only:
            continue
        email = draft_email(case["recipient"], case["topic"], case["tone"], case["context"], case["previous"], SENDER)
        loi = check(email)
        so_loi += bool(loi)
        print(f"\n{'=' * 70}\nCase {i}: {case['name']}   [{len(email.split())} từ]  "
              f"{'✅' if not loi else '❌ ' + '; '.join(loi)}\n{'-' * 70}\n{email}")
    print(f"\nKết quả: {so_loi} case lỗi")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
