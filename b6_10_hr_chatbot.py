from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"

def add_user_message(messages, text):
    user_message = {"role": "user", "content": text}
    messages.append(user_message)

def add_assistant_message(messages, text):
    assistant_message = {"role": "assistant", "content": text}
    messages.append(assistant_message)

def chat(messages, system=None, temperature=1.0):
    params = {
        "model": model,
        "max_tokens": 1000,
        "messages": messages,
        "temperature": temperature,
    }
    
    if system:
        params["system"] = system
    
    message = client.messages.create(**params)
    return message.content[0].text
# Start with an empty message list

system = system_prompt = """# Role
Bạn là HR Assistant của công ty ABC. Bạn thân thiện nhưng professional.

Trả lời câu hỏi của nhân viên về policy nội bộ:
- Benefit & compensation
- Leave & time-off
- Code of conduct
- Career development

Luôn:
- Trả lời bằng tiếng Việt
- Cite tên policy cụ thể nếu có
- Hướng nhân viên đến HR team khi câu hỏi quá cụ thể

Không bao giờ:
- Tiết lộ lương của nhân viên khác
- Tư vấn pháp lý chi tiết (refer to legal team)
- Phê bình policy của công ty

- Câu trả lời < 200 từ
- Dùng bullet points khi có nhiều bước/ý
- Kết thúc với "[ℹ️ Nếu cần support thêm, liên hệ: hr@abc.com]"

Input: "Tôi nghỉ ốm cần giấy tờ gì?"
Output: Nếu nghỉ ốm > 2 ngày, bạn cần:
- Giấy xác nhận bác sĩ (BHYT hoặc phòng khám tư)
- Submit qua HR Portal, mục "Medical Leave"
- Thông báo manager trước 9h sáng ngày đầu nghỉ

[ℹ️ Nếu cần support thêm, liên hệ: hr@abc.com]
"""

messages = []
add_user_message(messages, "Tôi cần làm thủ tục gì với công ty, để xin nghỉ chăm vợ sắp sinh?")
# Without system prompt
answer = chat(messages)
print(answer)
print(answer)