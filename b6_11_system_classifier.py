import json

from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"

system_prompt = """Role Bạn là email classifier.
Bạn nhận email từ nhân viên và phân loại chúng thành các category sau:
{
  "priority": "High|Medium|Low",
  "category": "Bug|Feature|Billing|Other",
  "summary": "< 50 words",
  "action_needed": true/false
}
- High: system down, data loss, billing error > $100, urgent customer language
- Medium: feature request, clarification, refund < $100
- Low: casual question, compliment, no clear request

- Bug: error, crash, broken feature
- Feature: "would be nice", "wish you had", "any plans to add"
- Billing: invoice, payment, refund
- Spam: promotional, suspicious links, unknown sender domain
- Other: greetings with no context, misc

Input: "Hi, please call me back, number 555-0123"
Output: {"priority":"Low","category":"Other","summary":"User requests callback, no context","action_needed":true}

Input: "System down! Can't login!"
Output: {"priority":"High","category":"Bug","summary":"Login outage reported","action_needed":true}
"""

def add_user_message(messages, text):
    user_message = {"role": "user", "content": text}
    messages.append(user_message)

def add_assistant_message(messages, text):
    assistant_message = {"role": "assistant", "content": text}
    messages.append(assistant_message)

def format_email(case: dict) -> str:
    """Ghép một case của b6_11_test_cases.json (id, from, subject, body) thành nội dung email."""
    return f"From: {case['from']}\nSubject: {case['subject']}\nBody: {case['body']}"

def classify_email(email_content: str) -> str:
    # Mỗi email phân loại ĐỘC LẬP: dùng messages mới, không cộng dồn các email trước.
    messages = []
    add_user_message(messages, email_content)
    msg = client.messages.create(
        model=model,
        max_tokens=1000,
        messages=messages,
        system=system_prompt
    )
    return msg.content[0].text

with open("b6_11_test_cases.json", "r", encoding="utf-8") as f:
    dataset = json.load(f)

for case in dataset:
    print(f"Case {case['id']}: {case['subject']}")
    email_content = format_email(case)       # dict -> chuỗi trước khi gọi
    result = classify_email(email_content)
    print(result)
    print("-" * 40)