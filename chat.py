from dotenv import load_dotenv
load_dotenv()

from anthropic import Anthropic 

client = Anthropic()
model = "claude-haiku-4-5"

messages = []

def add_user_message(messages, message):
    messages.append({"role": "user", "content": message})

def add_assistant_message(messages, message):
    messages.append({"role": "assistant", "content": message})

def chat(messages: list, model: str = model, max_tokens: int = 300, temperature: float = 0.7, verbose: bool = False) -> str:
    """
    Send a chat request to the Anthropic API and return the assistant's response.
    Nếu API lỗi thì để lỗi nổi lên (raise), không trả về gì, để khỏi lưu nhầm lỗi vào lịch sử.
    """
    response = client.messages.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,          # API Messages dùng max_tokens (không phải max_tokens_to_sample)
        temperature=temperature,
    )
    if verbose:
        print(f"[usage] input={response.usage.input_tokens}, output={response.usage.output_tokens}")
    return response.content[0].text

def chat_loop():

    messages = []
    
    print("chat with Claude (type 'exit' to quit)")
    
    while True:
        
        user_input = input("User: ")
        if user_input.lower() in ("exit", "quit"):
            break

        add_user_message(messages, user_input)
        answer = chat(messages)
        add_assistant_message(messages, answer)
        print(f"Assistant: {answer}")

chat_loop()