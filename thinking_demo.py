from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic
from anthropic.types import Message, MessageParam

client = Anthropic()
model = "claude-sonnet-5-6"


def chat(messages: list[MessageParam], effort: str = "high") -> Message:
    return client.messages.create(
        model=model,
        max_tokens=16000,  # chỗ cho cả suy nghĩ lẫn câu trả lời
        thinking={"type": "adaptive", "display": "summarized"},
        output_config={"effort": effort},
        messages=messages,
    )


def show(response: Message) -> None:
    for block in response.content:
        if block.type == "thinking":
            print("[tóm tắt suy nghĩ]", block.thinking, "\n")
        elif block.type == "text":
            print(block.text)


show(chat([{"role": "user", "content": (
    "Bể có 2 vòi: vòi A đầy bể trong 3 giờ, vòi B trong 6 giờ. "
    "Mở cả hai, sau 1 giờ khoá A. Còn bao lâu nữa bể đầy?")}]))
