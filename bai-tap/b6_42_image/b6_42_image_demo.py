"""Gửi ảnh cho Claude (base64).

Chạy:  .venv/bin/python bai-tap/b6_42_image/b6_42_image_demo.py                (ảnh mẫu image.png)
       .venv/bin/python bai-tap/b6_42_image/b6_42_image_demo.py duong/dan.jpg  (ảnh của bạn)
"""
import base64
import sys
from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()
client = Anthropic()
MODEL = "claude-sonnet-5"

# media_type phải đúng với định dạng thật của file.
MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".gif": "image/gif", ".webp": "image/webp"}

# Mặc định lấy image.png nằm cạnh file code, dù chạy từ thư mục nào.
path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("image.png")
media_type = MEDIA_TYPES.get(path.suffix.lower())
if media_type is None:
    sys.exit(f"Chỉ hỗ trợ: {', '.join(MEDIA_TYPES)}")

image_data = base64.standard_b64encode(path.read_bytes()).decode("utf-8")

messages = [{
    "role": "user",
    "content": [
        # Ảnh đặt trước câu hỏi.
        {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": image_data}},
        {"type": "text", "text": "What do you see in this image?"},
    ],
}]

response = client.messages.create(model=MODEL, max_tokens=4000, messages=messages)

# Không dùng response.content[0].text: model này mặc định có suy nghĩ,
# nên khối đầu tiên có thể là "thinking".
for block in response.content:
    if block.type == "text":
        print(block.text)

print(f"\n(các khối: {[b.type for b in response.content]}, input: {response.usage.input_tokens} token)")
