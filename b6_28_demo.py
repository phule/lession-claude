from dotenv import load_dotenv
load_dotenv()
import json
from concurrent.futures import ThreadPoolExecutor

from anthropic import Anthropic

client = Anthropic()
model = "claude-haiku-4-5"

def add_user_message(messages, text):
    user_message = {"role": "user", "content": text}
    messages.append(user_message)

def add_assistant_message(messages, text):
    assistant_message = {"role": "assistant", "content": text}
    messages.append(assistant_message)

def chat(messages, system=None, temperature=1.0, stop_sequences=None, max_tokens=2000):
    params = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
        "temperature": temperature
    }
    if system:
        params["system"] = system
    if stop_sequences:
        params["stop_sequences"] = stop_sequences

    response = client.messages.create(**params)
    return response.content[0].text

def ask_json(prompt, check=None, retries=3):
    """Ask Claude for JSON (prefill + stop sequence). Retry if the JSON is invalid."""
    last_error = None
    for _ in range(retries):
        messages = []
        add_user_message(messages, prompt)
        add_assistant_message(messages, "```json")
        text = chat(messages, stop_sequences=["```"])
        try:
            data = json.loads(text)
            if check:
                check(data)
            return data
        except (json.JSONDecodeError, ValueError, KeyError, TypeError) as e:
            last_error = e
    raise last_error


class PromptEvaluator:
    def __init__(self, max_concurrent_tasks=3):
        self.max_concurrent_tasks = max_concurrent_tasks

    def generate_dataset(self, task_description, prompt_inputs_spec, output_file, num_cases=3):
        """Ask Claude for test cases, save them to output_file and return them."""
        spec_lines = "\n".join(f"- {k}: {v}" for k, v in prompt_inputs_spec.items())
        example = [{
            "prompt_inputs": {k: "..." for k in prompt_inputs_spec},
            "solution_criteria": ["Short, checkable criterion", "..."]
        }]
        prompt = f"""
        Generate an evaluation dataset for this task:

        {task_description}

        Each test case needs realistic values for these inputs:
        {spec_lines}

        and 2-4 short "solution_criteria" that a good answer must meet.

        Return a JSON array in this shape:
        {json.dumps(example, indent=2)}

        Rules: valid JSON only, never use double quote characters or backslashes
        inside strings, make the cases different from each other.
        Please generate {num_cases} test cases.
        """

        def check(data):
            if not isinstance(data, list) or not data:
                raise ValueError("expected a non-empty list")
            for case in data:
                if not all(k in case["prompt_inputs"] for k in prompt_inputs_spec):
                    raise ValueError("a test case is missing some inputs")

        dataset = ask_json(prompt, check=check)
        for case in dataset:
            case["task_description"] = task_description

        with open(output_file, "w") as f:
            json.dump(dataset, f, indent=2)
        return dataset

    def grade_by_model(self, test_case, output, extra_criteria=None):
        criteria = "\n".join(f"- {c}" for c in test_case.get("solution_criteria", []))
        if extra_criteria:
            criteria += "\n" + extra_criteria.strip()
        inputs = json.dumps(test_case["prompt_inputs"], indent=2)
        eval_prompt = f"""
        You are an expert reviewer. Evaluate this AI-generated solution.

        Task: {test_case.get("task_description", "")}
        Inputs given to the AI:
        {inputs}

        Criteria the solution should meet:
        {criteria}

        Solution:
        {output}

        Provide your evaluation as a JSON object with:
        - "strengths": An array of 1-3 key strengths
        - "weaknesses": An array of 1-3 key areas for improvement
        - "reasoning": A concise explanation of your assessment
        - "score": A number between 1-10

        Output rules: return valid JSON only. Inside strings, never use double
        quote characters or backslashes.
        """
        return ask_json(eval_prompt, check=lambda d: d["score"])

    def run_test_case(self, run_prompt, test_case, extra_criteria=None):
        output = run_prompt(test_case["prompt_inputs"])
        grade = self.grade_by_model(test_case, output, extra_criteria)
        return {
            "output": output,
            "test_case": test_case,
            "score": grade.get("score", 0),
            "reasoning": grade.get("reasoning"),
        }

    def run_evaluation(self, run_prompt, dataset, extra_criteria=None):
        """Run every test case (in parallel) and return the graded results."""
        workers = max(1, min(self.max_concurrent_tasks, len(dataset)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(
                lambda case: self.run_test_case(run_prompt, case, extra_criteria),
                dataset,
            ))


def run_prompt(prompt_inputs):
    prompt = f"""
generate a one-day meal plan for an athlete that meets their dietary restrictions:
<athlete_information>
- Height: {prompt_inputs["height"]}
- Weight: {prompt_inputs["weight"]}
- Goal: {prompt_inputs["goal"]}
- Dietary restrictions: {prompt_inputs["restrictions"]}
</athlete_information>
guidelines:
1. Include accurate daily calorie amount
2. Show protein, fat,and card amounts
3. Specify when to eat each meal
4. Use only foods that fit restrictions
5. List all portion sizes in grams or ounces
6. Keep budget-friendly if mentioned
"""

    messages = []
    add_user_message(messages, prompt)
    return chat(messages)


evaluator = PromptEvaluator(
    max_concurrent_tasks=50
)

dataset = evaluator.generate_dataset(
    task_description="Write a compact, concise 1 day meal plan for a single athlete",
    prompt_inputs_spec={
        "height": "Athlete's height in cm",
        "weight": "Athlete's weight in kg",
        "goal": "Goal of the athlete",
        "restrictions": "Dietary restrictions of the athlete"
    },
    output_file="b6_28_dataset_athlete.json",
    num_cases=3
)

results = evaluator.run_evaluation(
    run_prompt=run_prompt,
    dataset=dataset,
    extra_criteria="""
    The output should include:
    - Daily caloric total
    - Macronutrient breakdown (carbs, protein, fat)
    - Meals with exact foods, portions, and timing
    """
)

with open("b6_28_results_athlete.json", "w") as f:
    json.dump(results, f, indent=2)

for r in results:
    print(r["score"], "|", r["test_case"]["prompt_inputs"])
