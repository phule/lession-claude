"""Bài 6.38: stream tham số công cụ (eager_input_streaming).

Chạy: .venv/bin/python b6_38_fine_grained_streaming.py

Chạy hai lần cùng một yêu cầu (tắt rồi bật) để so sánh các mảnh JSON đến lúc nào.
"""
import time

from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()
client = Anthropic()
model = "claude-haiku-4-5"


def run(eager):
    tool = {
        "name": "save_article",
        "description": "Saves an article.",
        "eager_input_streaming": eager,
        "input_schema": {
            "type": "object",
            "properties": {"title": {"type": "string"}, "content": {"type": "string"}},
            "required": ["title", "content"],
            "additionalProperties": False,
        },
    }

    print(f"\n\n========== eager_input_streaming={eager} ==========")
    start = time.time()
    times = []  # thời điểm mỗi mảnh đến

    with client.messages.stream(
        model=model,
        max_tokens=4000,
        tools=[tool],
        messages=[{"role": "user", "content":
                   "Write a 400-word article about coffee and save it with the save_article tool."}],
    ) as stream:
        for event in stream:
            if event.type == "input_json" and event.partial_json:
                times.append(time.time() - start)
                print(event.partial_json, end="", flush=True)
        final = stream.get_final_message()

    # Chỉ chạy công cụ khi Claude viết xong trọn vẹn và tham số đủ trường.
    call = next((b for b in final.content if b.type == "tool_use"), None)
    ok = (final.stop_reason == "tool_use" and call is not None
          and all(isinstance(call.input.get(k), str) for k in ("title", "content")))

    print(f"\n\nstop_reason: {final.stop_reason} | tham số hợp lệ: {ok}")
    if times:
        print(f"Số mảnh: {len(times)} | mảnh đầu: {times[0]:.2f}s | mảnh cuối: {times[-1]:.2f}s")
        gap = max((b - a for a, b in zip(times, times[1:])), default=0)
        print(f"Khoảng ngừng dài nhất giữa hai mảnh: {gap:.2f}s")


if __name__ == "__main__":
    for eager in (False, True):
        run(eager)
