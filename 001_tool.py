# ===========================================================================
# VÍ DỤ SỬ DỤNG CÔNG CỤ (TOOL USE) VỚI CLAUDE
#
# Luồng chạy của file này:
#   1. Ta gửi câu hỏi + MÔ TẢ công cụ cho Claude.
#   2. Claude không tự trả lời, mà ĐỀ NGHỊ gọi công cụ (stop_reason = "tool_use").
#   3. Code của ta tự chạy hàm thật, rồi gửi KẾT QUẢ (tool_result) lại cho Claude.
#   4. Claude đọc kết quả và viết câu trả lời cuối cùng.
# ===========================================================================

# Đọc file .env để lấy ANTHROPIC_API_KEY, gán vào biến môi trường.
from dotenv import load_dotenv
load_dotenv()

# Anthropic: lớp dùng để gọi API của Claude.
from anthropic import Anthropic
# ToolParam: kiểu dữ liệu (thực chất là dict) dùng để khai báo một công cụ.
# Message: kiểu của đối tượng tin nhắn mà API trả về (dùng để kiểm tra bằng isinstance).
from anthropic.types import ToolParam, Message
# datetime: thư viện chuẩn của Python để đọc ngày giờ hiện tại.
from datetime import datetime, timedelta
# calendar: dùng để biết một tháng có bao nhiêu ngày (khi cộng tháng/năm).
import calendar
# json: dùng để in tham số của công cụ cho dễ đọc.
import json


# ---------------------------------------------------------------------------
# PHẦN 1: HÀM THẬT (công cụ)
# Đây là hàm Python bình thường. Claude KHÔNG tự chạy nó;
# Claude chỉ đề nghị, còn code của ta mới là bên chạy hàm.
# ---------------------------------------------------------------------------
def get_current_datetime(date_format="%Y-%m-%d %H:%M:%S"):
    # date_format là chuỗi định dạng strftime, ví dụ "%H:%M:%S" -> "17:47:37".
    # Nếu chuỗi rỗng thì báo lỗi, đúng như mô tả trong schema bên dưới.
    if not date_format:
        raise ValueError("datetime_format cannot be empty")
    """Get the current date and time as a formatted string."""
    # datetime.now() lấy giờ hiện tại của máy, strftime() chuyển nó thành chuỗi.
    return datetime.now().strftime(date_format)

# ---------------------------------------------------------------------------
# PHẦN 2: SCHEMA (bản khai công cụ)
# Đây là phần Claude ĐỌC để biết công cụ tên gì, làm gì, nhận tham số nào.
# Claude dựa vào phần "description" để quyết định có nên gọi công cụ hay không.
# ---------------------------------------------------------------------------
get_current_datetime_schema = ToolParam({
  # "name": tên công cụ. Claude sẽ trả lại đúng tên này khi muốn gọi nó.
  "name": "get_current_datetime",
  # "description": mô tả công cụ làm gì, KHI NÀO nên dùng và KHI NÀO không nên dùng.
  "description": "Returns the current date and time as a formatted string. Use this whenever the user's request depends on the present moment and the answer is not already in the conversation: today's date, the current time, the day of the week, or calculating how long until or since a date. Do not use it for historical dates, for converting between time zones, or for date arithmetic on dates the user already supplied. The time is read from the system clock of the machine running the tool, in that machine's local time zone. The result carries no time zone label unless the format string includes one (for example %Z or %z), so add one of those if the time zone matters. The tool takes no required input. If date_format is omitted, the result looks like '2026-12-15 15:44:00'. The result is a single plain-text string. The tool returns an error if date_format is an empty string.",
  # "input_schema": mô tả các THAM SỐ đầu vào của công cụ, theo chuẩn JSON Schema.
  "input_schema": {
    # Toàn bộ tham số được gói trong một đối tượng (object).
    "type": "object",
    # "properties": danh sách các tham số mà công cụ nhận.
    "properties": {
      # Tham số tên date_format, khớp với tên tham số của hàm Python ở trên.
      "date_format": {
        # Kiểu dữ liệu: chuỗi.
        "type": "string",
        # Mô tả để Claude biết nên điền gì vào tham số này.
        "description": "Optional. A Python strftime format string that controls how the date and time are rendered. Common directives: %Y (4-digit year), %m (month 01-12), %d (day 01-31), %H (hour 00-23), %M (minute), %S (second), %A (weekday name), %B (month name), %Z (time zone name), %z (UTC offset). Examples: '%Y-%m-%d' returns '2026-12-15'; '%H:%M' returns '15:44'; '%A, %B %d, %Y' returns 'Tuesday, December 15, 2026'; '%Y-%m-%dT%H:%M:%S%z' returns an ISO 8601-style timestamp with UTC offset. Must not be empty. Defaults to '%Y-%m-%d %H:%M:%S' when omitted.",
        # Giá trị mặc định khi không truyền tham số.
        "default": "%Y-%m-%d %H:%M:%S",
        # Độ dài tối thiểu 1 ký tự, tức là không được để chuỗi rỗng.
        "minLength": 1,
        # Một vài ví dụ giúp Claude chọn đúng định dạng.
        "examples": ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%A, %B %d, %Y", "%H:%M"]
      }
    },
    # "required": danh sách tham số BẮT BUỘC. Rỗng nghĩa là mọi tham số đều tùy chọn.
    "required": [],
    # Không cho Claude thêm tham số nào ngoài những tham số đã khai báo ở trên.
    "additionalProperties": False
  }
})


# ---------------------------------------------------------------------------
# CÔNG CỤ THỨ HAI: add_duration_to_datetime (cộng một khoảng thời gian vào ngày giờ)
# Cần công cụ này để trả lời những câu như "103 ngày nữa là thứ mấy?".
# ---------------------------------------------------------------------------
def add_duration_to_datetime(datetime_str, duration=0, unit="days", input_format="%Y-%m-%d"):
    """Cộng (hoặc trừ, nếu duration âm) một khoảng thời gian vào một ngày giờ."""
    # strptime: đọc chuỗi ngày giờ theo input_format thành đối tượng datetime.
    date = datetime.strptime(datetime_str, input_format)

    if unit == "seconds":
        new_date = date + timedelta(seconds=duration)
    elif unit == "minutes":
        new_date = date + timedelta(minutes=duration)
    elif unit == "hours":
        new_date = date + timedelta(hours=duration)
    elif unit == "days":
        new_date = date + timedelta(days=duration)
    elif unit == "weeks":
        new_date = date + timedelta(weeks=duration)
    elif unit in ("months", "years"):
        # timedelta không có "tháng" hay "năm" (độ dài thay đổi), nên tự tính.
        months = duration * (12 if unit == "years" else 1)
        total = date.year * 12 + (date.month - 1) + months
        year, month = total // 12, total % 12 + 1
        # Giữ ngày hợp lệ: 31/01 + 1 tháng -> 28 (hoặc 29) tháng 2.
        day = min(date.day, calendar.monthrange(year, month)[1])
        new_date = date.replace(year=year, month=month, day=day)
    else:
        raise ValueError(f"Unsupported time unit: {unit}")

    # Trả về chuỗi dễ đọc, có cả THỨ trong tuần, ví dụ "Tuesday, March 23, 2027 ...".
    return new_date.strftime("%A, %B %d, %Y %I:%M:%S %p")


add_duration_to_datetime_schema = ToolParam({
  "name": "add_duration_to_datetime",
  "description": "Adds a specified duration to a datetime string and returns the resulting datetime in a detailed format, including the day of the week. Use it for date arithmetic: 'what date is 103 days from today', 'what day of the week will it be in 3 weeks', or subtracting time with a negative duration. It does NOT know the current date: if the starting point is 'today' or 'now', call get_current_datetime first and pass its result as datetime_str. The input_format must match datetime_str exactly. Returns an error if the unit is unsupported or datetime_str does not match input_format.",
  "input_schema": {
    "type": "object",
    "properties": {
      "datetime_str": {
        "type": "string",
        "description": "The starting date/time as a string, for example '2026-12-15' or '2026-12-15 18:33:00'."
      },
      "duration": {
        "type": "number",
        "description": "How much time to add. Use a negative number to subtract."
      },
      "unit": {
        "type": "string",
        "enum": ["seconds", "minutes", "hours", "days", "weeks", "months", "years"],
        "description": "The unit of the duration. Defaults to 'days'."
      },
      "input_format": {
        "type": "string",
        "description": "The strptime format of datetime_str. Must match it exactly, for example '%Y-%m-%d' for '2026-12-15' or '%Y-%m-%d %H:%M:%S' for '2026-12-15 18:33:00'. Defaults to '%Y-%m-%d'."
      }
    },
    "required": ["datetime_str"],
    "additionalProperties": False
  }
})

# ---------------------------------------------------------------------------
# CÔNG CỤ THỨ BA: set_reminder (đặt lời nhắc)
# Ở đây chỉ IN ra màn hình để minh họa; ứng dụng thật sẽ lưu vào lịch/cơ sở dữ liệu.
# ---------------------------------------------------------------------------
def set_reminder(content, timestamp):
    """Đặt một lời nhắc với nội dung `content` vào thời điểm `timestamp`."""
    print(
        f"----\nSetting the following reminder for {timestamp}:\n{content}\n----"
    )
    # Trả về một chuỗi xác nhận để Claude biết việc đã xong
    # (nếu hàm không return gì thì tool_result sẽ chỉ là "None").
    return f"Reminder set for {timestamp}: {content}"


set_reminder_schema = ToolParam({
  "name": "set_reminder",
  "description": "Sets a reminder for the user at a specific date and time. Use it when the user asks to be reminded of something. The timestamp must be an exact date and time: if the user gives a relative date such as 'in 177 days' or 'next Friday', first work out the exact date with the other tools (get_current_datetime, add_duration_to_datetime), then call this tool with the result.",
  "input_schema": {
    "type": "object",
    "properties": {
      "content": {
        "type": "string",
        "description": "What the user wants to be reminded about, for example 'Doctor appointment'."
      },
      "timestamp": {
        "type": "string",
        "description": "When the reminder should go off, as a date/time string, for example '2050-06-27' or '2050-06-27 09:00:00'."
      }
    },
    "required": ["content", "timestamp"],
    "additionalProperties": False
  }
})

# Danh sách TẤT CẢ công cụ gửi cho Claude. Claude tự chọn cái nào cần dùng.
tools = [
    get_current_datetime_schema,
    add_duration_to_datetime_schema,
    set_reminder_schema,
]


# ---------------------------------------------------------------------------
# PHẦN 3: CÁC HÀM TRỢ GIÚP
# Gom các thao tác lặp đi lặp lại thành hàm, để vòng hội thoại gọn và dễ đọc.
# ---------------------------------------------------------------------------
# Tạo "client" để nói chuyện với API. Key được lấy tự động từ biến môi trường.
client = Anthropic()
# Model sẽ dùng.
model = "claude-haiku-4-5"


def add_user_message(messages, message):
    """Thêm một lượt nói của NGƯỜI DÙNG (role = "user") vào lịch sử.

    `message` có thể là: chuỗi, danh sách các khối (ví dụ tool_results),
    hoặc nguyên một đối tượng Message của API.
    """
    user_message = {
        "role": "user",
        # Nếu là Message thì lấy phần .content, còn lại giữ nguyên.
        "content": message.content if isinstance(message, Message) else message
    }
    messages.append(user_message)


def add_assistant_message(messages, message):
    """Thêm một lượt nói của CLAUDE (role = "assistant") vào lịch sử.

    Cũng nhận chuỗi, danh sách khối, hoặc nguyên đối tượng Message.
    """
    assistant_message = {
        "role": "assistant",
        "content": message.content if isinstance(message, Message) else message
    }
    messages.append(assistant_message)


def chat(messages, system=None, temperature=1.0, stop_sequences=[], tools=None):
    """Gọi API và trả về NGUYÊN đối tượng Message (không chỉ riêng phần chữ).

    Cần trả về cả Message vì ta còn phải đọc stop_reason và các khối tool_use.
    """
    params = {
        "model": model,
        "max_tokens": 1000,              # số token tối đa của câu trả lời
        "messages": messages,            # lịch sử hội thoại hiện tại
        "temperature": temperature,      # độ ngẫu nhiên (0.0 đến 1.0)
        "stop_sequences": stop_sequences,
    }

    # Chỉ gửi tools / system khi có, để không gửi tham số thừa.
    if tools:
        params["tools"] = tools

    if system:
        params["system"] = system

    message = client.messages.create(**params)
    return message


def text_from_message(message):
    """Lấy phần CHỮ từ một Message.

    message.content là danh sách khối, có thể gồm cả khối "text" và "tool_use".
    Hàm này chỉ lấy các khối "text" rồi nối lại, nên không bị lỗi như content[0].text.
    """
    return "\n".join(
        [block.text for block in message.content if block.type == "text"]
    )


# ---------------------------------------------------------------------------
# PHẦN 4: CHẠY CÔNG CỤ
# ---------------------------------------------------------------------------
def run_tool(tool_name, tool_input):
    """Chạy MỘT công cụ theo tên, với tham số do Claude chọn. Trả về kết quả (chuỗi)."""
    if tool_name == "get_current_datetime":
        # Dấu ** "bung" dict tham số thành tham số có tên khi gọi hàm.
        return get_current_datetime(**tool_input)
    if tool_name == "add_duration_to_datetime":
        return add_duration_to_datetime(**tool_input)
    if tool_name == "set_reminder":
        return set_reminder(**tool_input)
    # Tên công cụ không có trong danh sách: báo lỗi để Claude biết.
    raise ValueError(f"Unknown tool: {tool_name}")


def run_tools(message):
    """Chạy TẤT CẢ công cụ mà Claude đề nghị trong một Message.

    Trả về danh sách các khối tool_result, sẵn sàng gửi lại cho Claude.
    """
    # Chỉ lấy các khối yêu cầu gọi công cụ (bỏ qua khối text).
    tool_requests = [block for block in message.content if block.type == "tool_use"]
    tool_result_blocks = []

    for tool_request in tool_requests:
        try:
            tool_output = run_tool(tool_request.name, tool_request.input)
            tool_result_block = {
                "type": "tool_result",
                "tool_use_id": tool_request.id,   # phải KHỚP id của khối tool_use
                "content": str(tool_output),      # kết quả thật, ví dụ "17:47:37"
                "is_error": False,
            }
        except Exception as e:
            # Công cụ lỗi thì KHÔNG làm sập chương trình: báo lỗi lại cho Claude,
            # Claude đọc lỗi rồi thường tự thử lại với tham số khác.
            tool_result_block = {
                "type": "tool_result",
                "tool_use_id": tool_request.id,
                "content": f"Error: {e}",
                "is_error": True,
            }
        tool_result_blocks.append(tool_result_block)

    return tool_result_blocks


# ---------------------------------------------------------------------------
# PHẦN 5: VÒNG HỘI THOẠI
# Lặp lại cho đến khi Claude không đề nghị gọi công cụ nữa.
# ---------------------------------------------------------------------------
def run_conversation(messages):
    while True:
        # Gọi Claude với lịch sử hiện tại và danh sách công cụ.
        response = chat(messages, tools=tools)

        # Luôn lưu lượt nói của Claude (có thể chứa khối tool_use).
        add_assistant_message(messages, response)

        # Nếu Claude không đề nghị gọi công cụ thì đây là câu trả lời cuối.
        if response.stop_reason != "tool_use":
            break

        # Ngược lại: chạy công cụ, gửi kết quả lại (role = "user") rồi lặp tiếp.
        tool_result_blocks = run_tools(response)
        add_user_message(messages, tool_result_blocks)

    return messages


# ---------------------------------------------------------------------------
# PHẦN 6: IN HỘI THOẠI CHO DỄ ĐỌC
# ---------------------------------------------------------------------------
def short_id(tool_id):
    """Rút gọn id dài, ví dụ 'toolu_01ABC...XYZ' -> 'toolu_...WXYZ'."""
    return "toolu_..." + tool_id[-4:]


def print_conversation(messages):
    """In từng lượt của hội thoại: ai nói, và mỗi khối nội dung là gì."""
    print("=" * 70)
    print(f"HỘI THOẠI ({len(messages)} lượt)")
    print("=" * 70)

    for i, message in enumerate(messages):
        print(f"\n[{i}] {message['role'].upper()}")
        content = message["content"]

        # content có thể là một chuỗi đơn giản...
        if isinstance(content, str):
            print(f"    text        : {content}")
            continue

        # ...hoặc một danh sách các khối. Khối do API trả về là đối tượng
        # (TextBlock, ToolUseBlock), còn khối do ta tự tạo là dict (tool_result).
        for block in content:
            kind = block["type"] if isinstance(block, dict) else block.type

            if kind == "text":
                print(f"    text        : {block.text}")
            elif kind == "tool_use":
                print(f"    tool_use    : {block.name}  ({short_id(block.id)})")
                print(f"      input     : {json.dumps(block.input, ensure_ascii=False)}")
            elif kind == "tool_result":
                status = "LỖI" if block["is_error"] else "OK"
                print(f"    tool_result : [{status}]  ({short_id(block['tool_use_id'])})")
                print(f"      content   : {block['content']}")


# ---------------------------------------------------------------------------
# PHẦN 7: CHẠY THỬ
# ---------------------------------------------------------------------------
# Câu hỏi CẦN công cụ: Claude sẽ đề nghị gọi công cụ (có thể gọi nhiều lần).
messages = []
# Câu hỏi chỉ cần 1 công cụ (get_current_datetime):
# add_user_message(messages, "What is the exact time, formatted as HH:MM:SS?")
# Câu hỏi cần 2 công cụ nối tiếp (get_current_datetime rồi add_duration_to_datetime):
# add_user_message(messages, "What day is 103 days from today?")
# Câu hỏi cần add_duration_to_datetime rồi set_reminder:
add_user_message(
    messages,
    "Set a reminder for my doctor's appointment. It's 177 days after today."
)
run_conversation(messages)

# In toàn bộ hội thoại theo từng lượt, có cấu trúc.
print_conversation(messages)

# Câu trả lời cuối nằm ở lượt cuối cùng của lịch sử; chỉ lấy các khối text.
final_blocks = messages[-1]["content"]
print("\n" + "=" * 70)
print("CÂU TRẢ LỜI CUỐI")
print("=" * 70)
print("\n".join(block.text for block in final_blocks if block.type == "text"))
