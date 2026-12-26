"""Extended thinking với ngân sách suy nghĩ (budget_tokens).

Chạy: .venv/bin/python b6_41_thinking_budget.py

Lưu ý: budget_tokens chỉ dùng cho model cũ như claude-haiku-4-5.
Model mới (Sonnet 5.6, Opus 5.6...) báo lỗi 400, phải dùng thinking={"type": "adaptive"}.
"""
from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()
client = Anthropic()
model = "claude-haiku-4-5"


def chat(messages, thinking=False, thinking_budget=1024):
    params = {
        "model": model,
        "max_tokens": 8000,  # MUST > thinking_budget
        "messages": messages,
    }

    if thinking:
        params["thinking"] = {
            "type": "enabled",
            "budget_tokens": thinking_budget  # tối thiểu 1024
        }

    return client.messages.create(**params)


def show(response):
    # Khi bật thinking, content[0] là khối "thinking", không phải chữ trả lời,
    # nên phải xét block.type thay vì lấy response.content[0].text.
    for block in response.content:
        if block.type == "thinking":
            print("[suy nghĩ]", block.thinking, "\n")
        elif block.type == "text":
            print(block.text)
    print(f"\n(stop_reason: {response.stop_reason}, output: {response.usage.output_tokens} token)")


if __name__ == "__main__":
    messages = [{"role": "user", "content": (
        "Bể có 2 vòi: vòi A đầy bể trong 3 giờ, vòi B trong 6 giờ. "
        "Mở cả hai, sau 1 giờ khoá A. Còn bao lâu nữa bể đầy?")}]

    for thinking in (False, True):
        print(f"\n========== thinking={thinking} ==========")
        show(chat(messages, thinking=thinking, thinking_budget=2000))
