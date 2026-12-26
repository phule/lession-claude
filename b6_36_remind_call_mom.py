# ===========================================================================
# VÍ DỤ: "Remind me to call mom in 3 hours"
#
# Claude phải gọi 3 công cụ NỐI TIẾP, vì kết quả công cụ trước là đầu vào của công cụ sau:
#   1. get_current_datetime      -> biết "bây giờ" là mấy giờ
#   2. add_duration_to_datetime  -> cộng thêm 3 giờ
#   3. set_reminder              -> đặt lời nhắc vào giờ vừa tính
# Code của ta chạy hàm thật, còn Claude chỉ đề nghị gọi và đọc kết quả.
# ===========================================================================
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()
client = Anthropic()
MODEL = "claude-haiku-4-5"
logger = logging.getLogger(__name__)
# File log nằm cạnh file code này, dù chạy lệnh từ thư mục nào.
LOG_FILE = Path(__file__).with_suffix(".log")


# ---------------------------------------------------------------------------
# PHẦN 1: HÀM THẬT (Claude không tự chạy, code của ta chạy)
# ---------------------------------------------------------------------------
def get_current_datetime(date_format="%Y-%m-%d %H:%M:%S"):
    return datetime.now().strftime(date_format)


def add_duration_to_datetime(datetime_str, duration, unit="hours",
                             input_format="%Y-%m-%d %H:%M:%S"):
    dt = datetime.strptime(datetime_str, input_format)
    # timedelta(hours=3) / timedelta(days=2)...: unit chính là tên tham số.
    new_dt = dt + timedelta(**{unit: duration})
    return new_dt.strftime("%Y-%m-%d %H:%M:%S")


def set_reminder(content, timestamp):
    # Ở đây chỉ in ra; ứng dụng thật sẽ lưu vào lịch / cơ sở dữ liệu.
    logger.info("   ⏰ ĐẶT NHẮC LÚC %s: %s", timestamp, content)
    return f"Reminder set for {timestamp}: {content}"


# Sổ đăng ký: tên công cụ -> hàm thật.
TOOL_REGISTRY = {
    "get_current_datetime": get_current_datetime,
    "add_duration_to_datetime": add_duration_to_datetime,
    "set_reminder": set_reminder,
}


# ---------------------------------------------------------------------------
# PHẦN 2: SCHEMA (phần Claude đọc để biết có công cụ gì và điền tham số gì)
# ---------------------------------------------------------------------------
tools = [
    {
        "name": "get_current_datetime",
        "description": "Returns the current date and time. Use it whenever the request depends on the present moment, such as 'in 3 hours' or 'tomorrow'.",
        "input_schema": {
            "type": "object",
            "properties": {
                "date_format": {
                    "type": "string",
                    "description": "Python strftime format. Defaults to '%Y-%m-%d %H:%M:%S'.",
                }
            },
            "required": [],
        },
    },
    {
        "name": "add_duration_to_datetime",
        "description": "Adds a duration to a datetime and returns the result as 'YYYY-MM-DD HH:MM:SS'. It does NOT know the current time: for 'now', call get_current_datetime first.",
        "input_schema": {
            "type": "object",
            "properties": {
                "datetime_str": {
                    "type": "string",
                    "description": "Starting datetime, e.g. '2026-12-25 11:42:53'. Must match input_format.",
                },
                "duration": {"type": "number", "description": "Amount to add."},
                "unit": {
                    "type": "string",
                    "enum": ["seconds", "minutes", "hours", "days", "weeks"],
                    "description": "Unit of the duration.",
                },
                "input_format": {
                    "type": "string",
                    "description": "strptime format of datetime_str. Defaults to '%Y-%m-%d %H:%M:%S'. Use '%Y-%m-%d' if datetime_str has no time.",
                },
            },
            "required": ["datetime_str", "duration", "unit"],
        },
    },
    {
        "name": "set_reminder",
        "description": "Sets a reminder at an exact date and time. If the user gives a relative time such as 'in 3 hours', work out the exact time with the other tools first.",
        "input_schema": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "What to be reminded about, e.g. 'Call mom'."},
                "timestamp": {"type": "string", "description": "When it should go off, e.g. '2026-12-25 14:42:53'."},
            },
            "required": ["content", "timestamp"],
        },
    },
]


# ---------------------------------------------------------------------------
# PHẦN 3: CHẠY CÔNG CỤ + VÒNG HỘI THOẠI
# ---------------------------------------------------------------------------
def run_tools(tool_uses):
    """Chạy các công cụ Claude đề nghị, trả về danh sách tool_result."""
    results = []
    for tu in tool_uses:
        try:
            output = TOOL_REGISTRY[tu.name](**tu.input)
            results.append({"type": "tool_result", "tool_use_id": tu.id,
                            "content": str(output), "is_error": False})
        except Exception as e:
            logger.exception("  ✗ LỖI khi chạy %s", tu.name)
            # Báo lỗi lại cho Claude, nó thường tự sửa tham số rồi gọi lại.
            results.append({"type": "tool_result", "tool_use_id": tu.id,
                            "content": f"Error: {e}", "is_error": True})
    return results


def run_conversation(user_msg, max_turns=10):
    messages = [{"role": "user", "content": user_msg}]

    for turn in range(max_turns):
        logger.info("--- Lượt %d ---", turn + 1)
        response = client.messages.create(
            model=MODEL, max_tokens=1000, messages=messages, tools=tools
        )
        # Lưu lượt nói của Claude (có thể chứa khối tool_use).
        messages.append({"role": "assistant", "content": response.content})

        # In phần chữ Claude nói (nếu có) và lý do dừng.
        text = "\n".join(b.text for b in response.content if b.type == "text")
        if text:
            logger.info("Claude: %s", text)
        logger.debug("Stop: %s", response.stop_reason)

        # Claude trả lời xong -> trả về câu cuối.
        if response.stop_reason == "end_turn":
            logger.info("✓ Xong sau %d lượt", turn + 1)
            return text

        # Claude đề nghị gọi công cụ -> ta chạy, gửi kết quả lại với role "user".
        if response.stop_reason == "tool_use":
            tool_uses = [b for b in response.content if b.type == "tool_use"]
            for tu in tool_uses:
                logger.info("→ Gọi: %s(%s)", tu.name, json.dumps(tu.input, ensure_ascii=False))
            results = run_tools(tool_uses)
            for r in results:
                # Lỗi đã được ghi ở run_tools, ở đây chỉ ghi kết quả thành công.
                if not r["is_error"]:
                    logger.info("  ✓ OK: %s", r["content"][:100])
            messages.append({"role": "user", "content": results})
            continue

        raise RuntimeError(f"Unexpected stop_reason: {response.stop_reason}")

    raise RuntimeError(f"Quá {max_turns} lượt, có thể bị lặp.")


if __name__ == "__main__":
    # Thư viện khác chỉ hiện từ WARNING; log của file này hiện từ INFO.
    # Đổi INFO thành DEBUG để xem thêm stop_reason, thành WARNING để tắt tiến trình.
    # Mỗi lần chạy ghi nối vào cuối file, nên xem lại được các lần trước.
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),                          # ra màn hình
            logging.FileHandler(LOG_FILE, encoding="utf-8"),  # ra file
        ],
    )
    logger.setLevel(logging.INFO)
    final = run_conversation("Remind me to call mom in 3 hours")
    logger.info("Câu trả lời cuối: %s", final)
    print(f"\n=== Câu trả lời cuối ===\n{final}")
