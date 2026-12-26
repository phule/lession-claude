from dotenv import load_dotenv
load_dotenv()
import json
import ast
import re

from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"

def add_user_message(messages, text):
    user_message = {"role": "user", "content": text}
    messages.append(user_message)

def add_assistant_message(messages, text):
    assistant_message = {"role": "assistant", "content": text}
    messages.append(assistant_message)

def chat(messages, system=None, temperature=1.0, stop_sequences=[]):
    params = {
        "model": model,
        "max_tokens": 1000,
        "messages": messages,
        "temperature": temperature
    }
    if system:
        params["system"] = system
    if stop_sequences:
        params["stop_sequences"] = stop_sequences
    
    response = client.messages.create(**params)
    return response.content[0].text

def generate_dataset():
    prompt = """
Generate an evaluation dataset for a prompt evaluation. The dataset will be used to evaluate prompts that generate Python, JSON, or Regex specifically for AWS-related tasks. Generate an array of JSON objects, each representing task that requires Python, JSON, or a Regex to complete.

Example output:
```json
[
  {
    "task": "Description of task",
    ""format": "python" | "json" | "regex"
  },
  ...additional
]
```

* Focus on tasks that can be solved by writing a single Python function, a single JSON object, or a single regex
* Focus on tasks that do not require writing much code

Please generate 3 objects.
"""
    messages = []
    add_user_message(messages, prompt)
    add_assistant_message(messages, "```json")
    text=chat(messages,stop_sequences=["```"])
    return json.loads(text)
def run_prompt(test_case):
    """Merges the prompt and test case input, then returns the result"""
    prompt = f"""
You are a senior AWS engineer. Solve the following task so that a strict
code reviewer would give it a top score.

Task:
{test_case["task"]}

How to answer:
1. Follow the task's stated rules exactly (defaults, limits, allowed characters).
2. Generalize: make the solution correct for every valid input of the kind the
   task describes, not only the example. For ARNs, parse the full ARN format
   (arn:partition:service:region:account-id:resource) and handle all services,
   partitions and resource types; apply the task's fallback rule only where the
   field is truly empty.
3. If the task rests on a wrong or questionable assumption, answer in this order:
   (a) one short, precise sentence stating the fact (for example, which field
   an ARN of that service does not contain), (b) a fully working, non-trivial
   solution that still does exactly what the task asks, including its stated
   fallback value, and works for every case where the assumption does hold,
   (c) one short bullet with the correct real-world way to get the information.
4. Be robust: validate types, handle None, empty and malformed input.
5. Security: never put usernames, passwords, tokens or connection strings in
   examples. Reference secrets by name or ARN (Secrets Manager / SSM Parameter
   Store) and mention that only in one short note.
6. Do not include anything AWS sets automatically (for example AWS_REGION in
   Lambda) and do not include redundant items.
7. Be consistent: every example, test and comment must agree with your code.
   Verify each example mentally before writing it.
8. Length: your whole answer must be under 300 words so it is never cut off.
   Do NOT write a test suite or long docstrings; at most 2 one-line usage
   examples. Keep code under 35 lines.
9. If the task says to return a fallback value, return it instead of raising
   exceptions.
10. For secrets in config, use the name of the secret as the value
    (for example DB_SECRET_NAME) and state in one note that the app reads it
    at runtime. Do not use fake ${{...}} placeholders that Lambda cannot resolve.
11. Format: the solution in a single code block, then at most 3 short bullets.
    No headings, no tables.
"""

    messages = []
    add_user_message(messages, prompt)
    output = chat(messages)
    return output
def grade_by_model(test_case, output):
    # Create evaluation prompt
    eval_prompt = f"""
    You are an expert code reviewer. Evaluate this AI-generated solution.
    
    Task: {test_case["task"]}
    Solution: {output}
    
    Provide your evaluation as a structured JSON object with:
    - "strengths": An array of 1-3 key strengths
    - "weaknesses": An array of 1-3 key areas for improvement  
    - "reasoning": A concise explanation of your assessment
    - "score": A number between 1-10

    Output rules: return valid JSON only. Inside strings, never use double
    quote characters or backslashes; refer to code in plain words instead.
    """

    # The grader sometimes writes invalid JSON, so retry a few times.
    last_error = None
    for _ in range(3):
        messages = []
        add_user_message(messages, eval_prompt)
        add_assistant_message(messages, "```json")
        eval_text = chat(messages, stop_sequences=["```"])
        try:
            return json.loads(eval_text)
        except json.JSONDecodeError as e:
            last_error = e
    raise last_error
def run_test_case(test_case):
    """Calls run_prompt, then grades the result"""
    output = run_prompt(test_case)
    
    # TODO - Grading
    model_grade = grade_by_model(test_case, output)
    model_score = model_grade.get("score", 0)
    syntax_score = grade_syntax(output, test_case)
    score = (model_score + syntax_score) / 2
    reasoning = model_grade.get("reasoning", None)
    
    return {
        "output": output,
        "test_case": test_case,
        "score": score,
        "reasoning": reasoning
    }
def run_eval(dataset):
    """Loads the dataset and calls run_test_case with each case"""
    results = []
    
    for test_case in dataset:
        result = run_test_case(test_case)
        results.append(result)
    
    return results
def validate_json(text):
    try:
        json.loads(text.strip())
        return 10
    except json.JSONDecodeError:
        return 0

def validate_python(text):
    try:
        ast.parse(text.strip())
        return 10
    except SyntaxError:
        return 0

def validate_regex(text):
    try:
        re.compile(text.strip())
        return 10
    except re.error:
        return 0
def grade_syntax(output, test_case):
    if test_case["format"] == "json":
        return validate_json(output)
    if test_case["format"] == "python":
        return validate_python(output)
    return validate_regex(output)

# dataset = generate_dataset()
# with open("b6_24_dataset.json", "w") as f:
#     json.dump(dataset, f, indent=2)

with open("b6_24_dataset.json", "r") as f:
    dataset = json.load(f)

results = run_eval(dataset)
with open("b6_24_results.json", "w") as f:
    json.dump(results, f, indent=2)