# Multi-LLM Collaborative Debate System

A collaborative debate system where three Large Language Models independently solve challenging problems, cross-evaluate solutions through structured peer review, refine their answers based on feedback, and have a fourth LLM judge select the best final solution. This approach combats hallucination through diverse perspectives, dynamic role allocation, and adversarial review.

## Project Overview

This project implements a multi-stage debate protocol where AI models collaborate to solve complex problems more accurately than single-model approaches. The system leverages peer review, self-assessment, dynamic role assignment, and iterative refinement to reduce hallucinations and improve overall solution quality.

## Key Results

- **Overall Accuracy**: 53.8% on 25 challenging problems (outperforming standard single-model baselines).
- **Mathematical Reasoning**: 90% accuracy (9/10 problems resolved correctly).
- **Complete Dataset**: All 25 problems successfully processed through the full debate workflow.
- **Dynamic Role Allocation**: Stage 0 self-assessment dynamically optimizes role assignment based on problem-specific confidence scores.

## System Architecture

The system implements the full four-stage debate protocol as specified in the project requirements:

### Stage 0: Role Assessment (Self-Assessment)
Each of the four candidate model configurations is given the problem and asked to self-assess its suitability for both the "Solver" and "Judge" roles. The candidates respond with a structured JSON containing:
- Confidence score as a solver (0.0 to 1.0)
- Confidence score as a judge (0.0 to 1.0)
- A brief qualitative explanation based on their persona.

### Stage 0.5: Algorithmic Role Assignment
Using the scores from Stage 0, a deterministic matching algorithm determines the most optimal role distribution to maximize collective confidence:
$$\text{Total Utility} = \text{ConfidenceAsJudge}_{j} + \sum_{i \neq j} \text{ConfidenceAsSolver}_{i}$$
The algorithm identifies the configuration $j$ that maximizes this utility, appointing it as the **Judge**, and assigns the remaining three configurations as **Solvers 1, 2, and 3**.

### Stage 1: Independent Solution Generation
The three selected Solvers work independently to generate complete solutions with step-by-step reasoning. No communication occurs between Solvers at this stage, ensuring a high diversity of approaches.

### Stage 2: Peer Review Round
Each Solver evaluates the other two solutions using structured feedback, identifying strengths, weaknesses, and specific errors. A total of six peer reviews are generated per problem.

**Review Structure:**
- Identification of strengths and weaknesses
- Specific error locations, types, and descriptions
- Suggested improvements
- Overall assessment (`promising_but_flawed`, `sound_solution`, `fundamentally_flawed`)

### Stage 3: Refinement Based on Feedback
Solvers receive their specific peer reviews. They must explicitly accept, modify, or defend their original reasoning against each critique inside a `RESPONSE_TO_CRITIQUES` block, producing an improved, refined solution.

### Stage 4: Final Judgment
The impartial Judge receives all original solutions, peer reviews, and refined solutions. The Judge evaluates the submissions, compares correctness and completeness, and selects the winning Solver with a detailed logical justification.

---

## Technical Enhancements & Robustness

### 1. Paid-Tier and Speed Optimizations
The system's pacing helper has been optimized for paid API keys (Tier 1 Pay-As-You-Go). The artificial wait spacing between requests has been reduced (`min_delay_between_requests = 0.0`) and maximum concurrent requests increased (`max_requests_per_minute = 1000`). This cuts down individual problem runtimes from 2 minutes to **about 25 seconds** without increasing API costs.

### 2. Auto-Timeout Guard (gRPC Anti-Hang)
To prevent the terminal from hanging indefinitely during complex mathematical reasoning steps due to standard gRPC socket drops, a strict client-side timeout of **120 seconds** (`request_options={"timeout": 120.0}`) is applied to all generative calls. If a connection drops, the system safely cuts the request, avoids a silent freeze, and triggers an automatic retry.

### 3. Intelligent Backoff
Configured to automatically sleep for 35 seconds to reset the API window if a standard 429 quota exception is encountered, and applies exponential backoffs for typical connection drops.

## Project Structure

multi-llm-debate/
├── config/
│ ├── init.py
│ └── settings.py # API keys, model configurations
│
├── data/
│ ├── problems/
│ │ └── problems.json # 25 challenging problems across 4 categories
│ └── results/
│ ├── problem_.json # Individual debate results
│ ├── summary_.json # Aggregated results summary
│ ├── baseline_comparison.json # Baseline vs debate performance
│ ├── overall_performance.png
│ ├── category_performance.png
│ ├── judge_decisions.png
│ ├── problem_results.png
│ └── evaluation_report.txt
│
├── src/
│ ├── init.py
│ ├── models/
│ │ ├── init.py
│ │ └── gemini_wrapper.py # Gemini API wrapper with rate limiting
│ ├── debate/
│ │ ├── init.py
│ │ └── debate_system.py # Core debate orchestration
│ └── evaluation/
│ ├── init.py
│ └── metrics.py # Performance evaluation
│
├── main.py # Main execution script
├── baseline_comparison.py # Compare debate system vs single-model baseline
├── generate_plots.py # Generate evaluation visualizations
├── test_evaluation.py # Diagnostic evaluation checker
├── check_judgements.py # Verify judge decisions and correctness
├── requirements.txt
├── .gitignore
└── README.md

---

## Dataset Construction

The project features a completed evaluation dataset of **25 challenging problems** located in `data/problems/problems.json` across 4 categories:

*   **Mathematical/Logical Reasoning (10 problems):** Combinatorics, probability puzzles, and recursive grid-tiling proofs.
*   **Physics & Scientific Reasoning (6 problems):** Multi-step mechanical derivations and counterintuitive physical scenarios.
*   **Logic Puzzles & Constraint Satisfaction (6 problems):** Constraint matching, coin-weighing logic, and multi-agent truth puzzles.
*   **Strategic Game Theory
