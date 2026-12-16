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
messages = []
# add_user_message(messages, "How do I solve 5x + 2 = 3 for x?")
# Without system prompt
#answer = chat(messages)
#print(answer)

# system = """
# You are a patient math tutor.
# Do not directly answer a student's questions.
# Guide them to a solution step by step.
# """

# answer = chat(messages, system=system)
# print(answer)

add_user_message(messages, "What is the derivative of x^2?")
answer = chat(messages, temperature=0.0)
print(answer)


answer = chat(messages, temperature=1.0)
print(answer)