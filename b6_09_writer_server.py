"""Server WebSocket cho Writer Assistant: stream câu trả lời của Claude về trình duyệt.

Chạy:   .venv/bin/uvicorn b6_09_writer_server:app --reload
Mở:     http://127.0.0.1:8000   (trang thử có sẵn)

Giao thức (mọi gói đều là JSON):
  trình duyệt -> server : {"message": "nội dung người dùng gõ"}
  server -> trình duyệt : {"type": "text",  "text": "một đoạn chữ"}   (nhiều gói)
                          {"type": "done",  "truncated": false}        (hết một câu trả lời)
                          {"type": "error", "message": "..."}          (có lỗi, kết nối vẫn mở)

Khác với bản ví dụ gốc:
  - Dùng AsyncAnthropic + `async with`, nên KHÔNG chặn server khi chờ Claude.
  - Server tự giữ lịch sử hội thoại, trình duyệt chỉ gửi tin mới (không tin `messages` từ client).
  - Kiểm tra dữ liệu vào, xử lý lỗi, xử lý khi người dùng ngắt kết nối.
  - Chat nhiều lượt trên cùng một kết nối (vòng lặp), không đóng sau một câu.
  - Có token tùy chọn (biến môi trường WS_TOKEN) để không ai gọi bừa làm tốn tiền.
"""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from anthropic import AsyncAnthropic
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from b6_10_writer_assistant import SYSTEM_PROMPT   # dùng lại system prompt đã có

client = AsyncAnthropic()
model = "claude-haiku-4-5"

MAX_MESSAGE_CHARS = 4000     # giới hạn độ dài một tin của người dùng
MAX_HISTORY = 20             # chỉ gửi tối đa 20 tin gần nhất (10 lượt) cho Claude
MAX_TOKENS = 2000

app = FastAPI()


def window(messages, max_history=MAX_HISTORY):
    """Lấy tối đa `max_history` tin cuối, và đảm bảo tin đầu là "user"."""
    tail = messages[-max_history:]
    while tail and tail[0]["role"] != "user":
        tail = tail[1:]
    return tail


def parse_user_message(data):
    """Trả về chuỗi tin nhắn hợp lệ, hoặc raise ValueError với lý do (gửi lại cho client)."""
    if not isinstance(data, dict) or not isinstance(data.get("message"), str):
        raise ValueError('Gói tin phải có dạng {"message": "..."}')
    text = data["message"].strip()
    if not text:
        raise ValueError("Tin nhắn rỗng")
    if len(text) > MAX_MESSAGE_CHARS:
        raise ValueError(f"Tin nhắn quá dài (tối đa {MAX_MESSAGE_CHARS} ký tự)")
    return text


async def stream_answer(websocket: WebSocket, messages) -> str:
    """Gọi Claude (async, streaming), đẩy từng đoạn chữ về client, trả về cả câu trả lời."""
    chunks = []
    async with client.messages.stream(
        model=model,
        system=SYSTEM_PROMPT,
        messages=window(messages),
        max_tokens=MAX_TOKENS,
    ) as stream:
        async for text in stream.text_stream:
            await websocket.send_json({"type": "text", "text": text})
            chunks.append(text)
        final_message = await stream.get_final_message()

    await websocket.send_json({"type": "done", "truncated": final_message.stop_reason == "max_tokens"})
    return "".join(chunks)


@app.websocket("/ws")
async def chat_endpoint(websocket: WebSocket, token: str = ""):
    # Nếu đặt WS_TOKEN thì client phải gửi đúng ?token=... mới được vào.
    expected = os.environ.get("WS_TOKEN")
    if expected and not secrets.compare_digest(token, expected):
        await websocket.close(code=1008)    # 1008 = policy violation
        return

    await websocket.accept()
    messages = []    # lịch sử của RIÊNG kết nối này, do server giữ

    try:
        while True:
            data = await websocket.receive_json()
            try:
                user_text = parse_user_message(data)
            except ValueError as e:
                await websocket.send_json({"type": "error", "message": str(e)})
                continue

            messages.append({"role": "user", "content": user_text})
            try:
                answer = await stream_answer(websocket, messages)
                messages.append({"role": "assistant", "content": answer})
            except WebSocketDisconnect:
                raise
            except Exception as e:
                messages.pop()    # bỏ lượt user vừa thêm để lịch sử vẫn hợp lệ
                await websocket.send_json({"type": "error", "message": f"Lỗi khi gọi Claude: {e}"})
    except WebSocketDisconnect:
        pass    # người dùng đóng tab / mất mạng: không có gì cần dọn thêm


# --- Trang thử nghiệm: nằm trong file riêng b6_09_writer_page.html để sửa cho dễ ---
PAGE_FILE = Path(__file__).parent / "b6_09_writer_page.html"


@app.get("/")
async def index():
    return FileResponse(PAGE_FILE, media_type="text/html")
