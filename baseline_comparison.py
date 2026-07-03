import json
import time
import re
from pathlib import Path

from src.models.gemini_wrapper import GeminiWrapper
from src.evaluation.metrics import DebateEvaluator
from config.settings import PROBLEMS_FILE


def load_problems():
    with open(PROBLEMS_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def normalize_answer(ans: str) -> str:
    if not ans:
        return ""
    ans = ans.lower()
    ans = ans.replace(" ", "")
    ans = ans.replace("*", "")
    ans = ans.replace("\\", "")
    ans = re.sub(r"[^\w\.\-\+/=()]", "", ans)
    return ans


def extract_final_answer(text: str) -> str:
    """
    Extracts the cleanest possible final answer from model output.
    """
    if not text:
        return ""

    match = re.search(r"final answer\s*:\s*(.+)", text, re.IGNORECASE)
    if match:
        return match.group(1).strip()

    lines = [l.strip() for l in text.splitlines() if l.strip()]
    return lines[-1] if lines else text.strip()


class SafeGemini:
    def __init__(self):
        self.model = GeminiWrapper()

    def generate(self, max_retries=5, **kwargs):
        for attempt in range(max_retries):
            try:
                return self.model.generate(**kwargs)
            except Exception as e:
                if "429" in str(e):
                    wait = 10 * (attempt + 1)
                    print(f"Rate limit hit. Sleeping {wait}s...")
                    time.sleep(wait)
                else:
                    raise
        raise RuntimeError("Max retries exceeded for Gemini API")




def single_llm_baseline(problems, max_problems=25):
    model = SafeGemini()
    evaluator = DebateEvaluator()
    correct = 0

    target_problems = problems[:max_problems]

    for problem in target_problems:
        print(f"\nProblem {problem['id']}: {problem['question'][:60]}...")

        prompt = f"""Problem: {problem['question']}

Return ONLY the final answer.
No explanation.
No formatting.

FINAL ANSWER:
"""

        response = model.generate(
            prompt=prompt,
            temperature=0.7,
            top_p=0.9
        )

        final_answer = extract_final_answer(response)
        mock_result = {"judgment": final_answer}

        if evaluator.check_correctness(mock_result, problem):
            correct += 1
            print("Correct")
        else:
            print(" Incorrect")
            print(f" Expected: {problem['correct_answer']}")
            print(f" Got: {final_answer}")

        time.sleep(5)

    total = len(target_problems)
    accuracy = correct / total if total else 0
    print(f"\nSingle LLM Accuracy: {accuracy * 100:.1f}% ({correct}/{total})")
    return accuracy


def simple_voting_baseline(problems, max_problems=25):
    print("\n" + "=" * 60)
    print("BASELINE 2: Simple Voting (3 Solvers)")
    print("=" * 60)

    model = SafeGemini()
    evaluator = DebateEvaluator()
    correct = 0

    target_problems = problems[:max_problems]

    for problem in target_problems:
        print(f"\nProblem {problem['id']}: {problem['question'][:60]}...")

        prompt = f"""Problem: {problem['question']}

Return ONLY the final answer.

FINAL ANSWER:
"""

        votes = 0

        for solver_id in range(3):
            response = model.generate(
                prompt=prompt,
                temperature=0.7 + 0.1 * solver_id,
                top_p=0.9
            )

            final_answer = extract_final_answer(response)
            mock_result = {"judgment": final_answer}

            if evaluator.check_correctness(mock_result, problem):
                votes += 1

            time.sleep(5)

        if votes >= 2:
            correct += 1
            print(f"Correct ({votes}/3 votes)")
        else:
            print(f"Incorrect ({votes}/3 votes)")

    total = len(target_problems)
    accuracy = correct / total if total else 0
    print(f"\nVoting Accuracy: {accuracy * 100:.1f}% ({correct}/{total})")
    return accuracy



def compare_all_systems():

    problems = load_problems()
    evaluator = DebateEvaluator()

    single_acc = single_llm_baseline(problems, max_problems=25)
    voting_acc = simple_voting_baseline(problems, max_problems=25)

    debate_results = evaluator.load_results()
    debate_metrics = evaluator.calculate_metrics(debate_results)
    debate_acc = debate_metrics["accuracy"]


    print(f"1. Single LLM:     {single_acc * 100:6.1f}%")
    print(f"2. Voting:        {voting_acc * 100:6.1f}%")
    print(f"3. Debate System: {debate_acc * 100:6.1f}%")

    if single_acc > 0:
        print(f"\nImprovement vs Single: {((debate_acc - single_acc) / single_acc) * 100:+.1f}%")
    if voting_acc > 0:
        print(f"Improvement vs Voting: {((debate_acc - voting_acc) / voting_acc) * 100:+.1f}%")

    output_path = Path("data/results/baseline_comparison.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "single_llm": single_acc,
                "simple_voting": voting_acc,
                "debate_system": debate_acc,
            },
            f,
            indent=2
        )

    print(f"\nResults saved to {output_path}")



if __name__ == "__main__":
    compare_all_systems()