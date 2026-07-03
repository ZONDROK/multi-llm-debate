import json
import re
from typing import Dict, List, Any
from src.models.gemini_wrapper import GeminiWrapper
from config.settings import SOLVER_CONFIGS, JUDGE_CONFIG


class DebateSystem:
    
    def __init__(self):
        self.model = GeminiWrapper()
        
    def _parse_json_response(self, text: str) -> Dict[str, Any]:
        """Utility method to safely extract and parse JSON from LLM responses."""
        if not text:
            return {
                "confidence_as_solver": 0.5,
                "confidence_as_judge": 0.5,
                "reasoning": "Failed to receive response from model."
            }
            
        cleaned = text.strip()
        # Remove markdown code block wraps if present
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
            
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            # Fallback regex search for JSON boundaries
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(0))
                except:
                    pass
            # Return safe default values if parsing fails
            return {
                "confidence_as_solver": 0.5,
                "confidence_as_judge": 0.5,
                "reasoning": "Failed to parse self-assessment JSON correctly."
            }

    def stage0_role_assignment(self, problem: Dict[str, Any]) -> Dict[str, Dict]:
        print("\nSTAGE 0: Role Assessment & Algorithmic Assignment")
        
        # Combine all 4 candidate configurations
        candidates = SOLVER_CONFIGS + [JUDGE_CONFIG]
        self_assessments = []
        
        assessment_template = """Problem: {question}

You are evaluating your own capabilities to perform either as a "Solver" or a "Judge" for this specific problem.
Your profile name: {name}
Your specialized persona role: {role}
Your default system instruction: {system_prompt}

Assess your confidence (a decimal value from 0.0 to 1.0) for both roles on this specific problem.

Respond strictly in the following JSON format without any other markdown or text wrappers:
{{
  "confidence_as_solver": 0.85,
  "confidence_as_judge": 0.75,
  "reasoning": "Provide a brief explanation based on your profile and the nature of the problem."
}}
"""
        
        # Query each candidate for self-assessment
        for idx, candidate in enumerate(candidates):
            name = candidate.get("name", f"Candidate_{idx + 1}")
            role = candidate.get("role", candidate.get("name", "Judge"))
            print(f"Querying self-assessment for {name}...")
            
            prompt = assessment_template.format(
                question=problem["question"],
                name=name,
                role=role,
                system_prompt=candidate.get("system_prompt", "")
            )
            
            # Clone config and lower temperature to encourage strict JSON compliance
            temp_config = candidate.copy()
            temp_config["temperature"] = 0.1
            
            raw_response = self.model.generate_with_config(prompt, temp_config)
            
            assessment = self._parse_json_response(raw_response)
            
            self_assessments.append({
                "config": candidate,
                "name": name,
                "confidence_as_solver": float(assessment.get("confidence_as_solver", 0.5)),
                "confidence_as_judge": float(assessment.get("confidence_as_judge", 0.5)),
                "reasoning": assessment.get("reasoning", "")
            })
            
        print("\nSelf-Assessment Results:")
        for sa in self_assessments:
            print(f"  {sa['name']}:")
            print(f"    Solver Confidence: {sa['confidence_as_solver']}")
            print(f"    Judge Confidence:  {sa['confidence_as_judge']}")
            print(f"    Reasoning:         {sa['reasoning']}")
            
        
        best_judge_idx = -1
        max_total_utility = -1.0
        
        for judge_candidate_idx in range(4):
            judge_utility = self_assessments[judge_candidate_idx]["confidence_as_judge"]
            solvers_utility = sum(
                self_assessments[i]["confidence_as_solver"] 
                for i in range(4) if i != judge_candidate_idx
            )
            total_utility = judge_utility + solvers_utility
            
            if total_utility > max_total_utility:
                max_total_utility = total_utility
                best_judge_idx = judge_candidate_idx

        # Assign Judge and Solvers
        judge_config = self_assessments[best_judge_idx]["config"]
        solver_configs = [
            self_assessments[i]["config"] 
            for i in range(4) if i != best_judge_idx
        ]
        
        assignments = {
            "Solver_1": solver_configs[0],
            "Solver_2": solver_configs[1],
            "Solver_3": solver_configs[2],
            "Judge": judge_config
        }
        
        print("\nFinal Algorithmic Role Assignments:")
        for role, config in assignments.items():
            print(f"  {role}: {config.get('name')} ({config.get('role', 'Judge')})")
            
        return assignments
    
    def stage1_independent_solutions(
        self, 
        problem: Dict[str, Any],
        assignments: Dict[str, Dict]
    ) -> Dict[str, Dict[str, Any]]:
        
        print("\nSTAGE 1: Independent Solution")
        solutions = {}
        
        prompt_template = """Problem: {question}

Provide a complete solution with step-by-step reasoning. Structure your response as:

REASONING:
[Your detailed step-by-step reasoning]

ANSWER:
[Your final answer]

CONFIDENCE:
[Your confidence level from 0 to 1]
"""
        
        for solver_id in ["Solver_1", "Solver_2", "Solver_3"]:
            print(f"\nGenerating solution from {solver_id}...")
            config = assignments[solver_id]
            
            prompt = prompt_template.format(question=problem["question"])
            response = self.model.generate_with_config(prompt, config)
            
            solutions[solver_id] = {
                "raw_response": response,
                "config": config
            }
            
        return solutions
    
    def stage2_peer_review(
        self,
        problem: Dict[str, Any],
        solutions: Dict[str, Dict],
        assignments: Dict[str, Dict]
    ) -> Dict[str, List[Dict]]:
    
        print("\nSTAGE 2: Peer Review")
        reviews = {solver: [] for solver in ["Solver_1", "Solver_2", "Solver_3"]}
        
        review_template = """Problem: {question}

Solution to review from {reviewer_id}:
{solution}

As {your_role}, critically evaluate this solution. Provide:

STRENGTHS:
- [List strengths]

WEAKNESSES:
- [List weaknesses]

ERRORS:
- [Identify any logical errors, calculation mistakes, or unjustified assumptions]

SUGGESTED_CHANGES:
- [Specific suggestions for improvement]

OVERALL_ASSESSMENT:
[promising_but_flawed / sound_solution / fundamentally_flawed]
"""
        
        solver_ids = ["Solver_1", "Solver_2", "Solver_3"]
        
        for reviewer in solver_ids:
            reviewer_config = assignments[reviewer]
            
            for target in solver_ids:
                if target != reviewer:
                    print(f"\n{reviewer} reviewing {target}...")
                    
                    # Prevent KeyError by accessing with .get()
                    your_role_name = reviewer_config.get("role", reviewer_config.get("name", "Reviewer"))
                    
                    prompt = review_template.format(
                        question=problem["question"],
                        reviewer_id=target,
                        solution=solutions[target]["raw_response"],
                        your_role=your_role_name
                    )
                    
                    review = self.model.generate_with_config(prompt, reviewer_config)
                    
                    reviews[target].append({
                        "from": reviewer,
                        "review": review
                    })
        
        return reviews
    
    def stage3_refinement(
        self,
        problem: Dict[str, Any],
        solutions: Dict[str, Dict],
        reviews: Dict[str, List[Dict]],
        assignments: Dict[str, Dict]
    ) -> Dict[str, Dict]:
        
        print("\nSTAGE 3: Refinement")
        refined_solutions = {}
        
        refinement_template = """Problem: {question}

Your original solution:
{original_solution}

Peer reviews you received:

Review 1 (from {reviewer1}):
{review1}

Review 2 (from {reviewer2}):
{review2}

Address each critique and produce your refined solution. Structure as:

RESPONSE_TO_CRITIQUES:
- [For each critique, explain whether you accept it and what changes you made]

REFINED_REASONING:
[Your improved step-by-step reasoning]

REFINED_ANSWER:
[Your final answer]

CONFIDENCE:
[Your confidence level from 0 to 1]
"""
        
        for solver_id in ["Solver_1", "Solver_2", "Solver_3"]:
            print(f"\n{solver_id} refining solution...")
            config = assignments[solver_id]
            solver_reviews = reviews[solver_id]
            
            prompt = refinement_template.format(
                question=problem["question"],
                original_solution=solutions[solver_id]["raw_response"],
                reviewer1=solver_reviews[0]["from"],
                review1=solver_reviews[0]["review"],
                reviewer2=solver_reviews[1]["from"],
                review2=solver_reviews[1]["review"]
            )
            
            refined = self.model.generate_with_config(prompt, config)
            
            refined_solutions[solver_id] = {
                "original": solutions[solver_id]["raw_response"],
                "refined": refined,
                "reviews_received": solver_reviews
            }
        
        return refined_solutions
    
    def stage4_final_judgment(
        self,
        problem: Dict[str, Any],
        solutions: Dict[str, Dict],
        reviews: Dict[str, List[Dict]],
        refined_solutions: Dict[str, Dict],
        assignments: Dict[str, Dict]
    ) -> Dict[str, Any]:
    
        print("\nSTAGE 4: Final Judgment")
        
        judgment_template = """Problem: {question}

You are judging three solutions to this problem.

SOLVER 1 REFINED SOLUTION:
{solver1_refined}

SOLVER 2 REFINED SOLUTION:
{solver2_refined}

SOLVER 3 REFINED SOLUTION:
{solver3_refined}

Evaluate all solutions and determine which is best. Provide:

ANALYSIS:
[Compare the solutions, identify strengths and weaknesses of each]

WINNER:
[Solver_1, Solver_2, or Solver_3]

REASONING:
[Explain why this solution is best]

CONFIDENCE:
[Your confidence in this judgment from 0 to 1]

FINAL_ANSWER:
[The answer from the winning solution]
"""
        
        prompt = judgment_template.format(
            question=problem["question"],
            solver1_refined=refined_solutions["Solver_1"]["refined"],
            solver2_refined=refined_solutions["Solver_2"]["refined"],
            solver3_refined=refined_solutions["Solver_3"]["refined"]
        )
        
        # Access dynamically assigned Judge config
        judge_config = assignments["Judge"]
        judgment = self.model.generate_with_config(prompt, judge_config)
        
        return {
            "judgment": judgment,
            "problem": problem,
            "all_solutions": refined_solutions
        }
    
    def run_debate(self, problem: Dict[str, Any]) -> Dict[str, Any]:
        
        print(f"\n{'='*60}")
        print(f"PROBLEM {problem['id']}: {problem['question'][:80]}...")
        print(f"{'='*60}")
        
        assignments = self.stage0_role_assignment(problem)
        
        solutions = self.stage1_independent_solutions(problem, assignments)
        
        reviews = self.stage2_peer_review(problem, solutions, assignments)
        
        refined_solutions = self.stage3_refinement(problem, solutions, reviews, assignments)
        
        result = self.stage4_final_judgment(problem, solutions, reviews, refined_solutions, assignments)
        
        return result