from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic
from anthropic.types import MessageParam

client = Anthropic()
model = "claude-sonnet-5-6"
messages: list[MessageParam] = []

for question in ("Một lớp 30 em, 60% thích toán. Bao nhiêu em?",
                 "Trong số đó một nửa là nữ. Vậy bao nhiêu em nữ thích toán?"):
    messages.append({"role": "user", "content": question})
    response = client.messages.create(
        model=model, max_tokens=16000,
        output_config={"effort": "medium"}, messages=messages,
    )
    messages.append({"role": "assistant", "content": response.content})
    print("".join(b.text for b in response.content if b.type == "text"))
    details = response.usage.output_tokens_details
    print("token suy nghĩ:", details.thinking_tokens if details else 0)
