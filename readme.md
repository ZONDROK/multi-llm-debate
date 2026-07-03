## Stage 0: Role Assessment (Self-Assessment)
Four candidate LLM configurations receive the problem and evaluate their own competency for the "Solver" and "Judge" roles. Each model outputs a structured JSON with:
*   `solver_confidence` (Float, 0.0 to 1.0)
*   `judge_confidence` (Float, 0.0 to 1.0)
*   Persona-driven qualitative reasoning

### Stage 0.5: Algorithmic Role Assignment
Using the self-assessment scores, a matching algorithm maximizes collective confidence utility:
$$\text{Total Utility} = \text{ConfidenceAsJudge}_j + \sum_{i \neq j} \text{ConfidenceAsSolver}_i$$
The configuration $j$ maximizing this utility is assigned as the **Judge**, while the remaining three configurations act as **Solvers 1, 2, and 3**.

### Stage 1: Independent Solution Generation
The three appointed Solvers draft detailed, step-by-step solutions independently. Keeping solvers isolated at this stage ensures a diverse range of analytical approaches.

### Stage 2: Peer Review Round
Solvers critique the alternate solutions. They generate structured feedback identifying strengths, weaknesses, and categorized errors, rating each solution as:
*   `sound_solution`
*   `promising_but_flawed`
*   `fundamentally_flawed`

### Stage 3: Refinement Based on Feedback
Solvers review their peer critiques and draft a refined solution. They must explicitly defend, adapt, or correct their logic inside a structured `RESPONSE_TO_CRITIQUES` block.

### Stage 4: Final Judgment
The impartial Judge reviews all original answers, peer critiques, and revised solutions. The Judge then selects the winning solver and provides a logical comparative analysis.

---

## Technical Robustness & API Optimizations

1.  **Rate-Limiting & Cost Optimization:** Optimized for Paid Tier 1 API usage. Delays between requests are minimized (`min_delay_between_requests = 0.0`) and concurrent throughput is managed safely up to `max_requests_per_minute = 1000` to shorten run times to roughly 25 seconds per problem.
2.  **gRPC Socket-Drop Auto-Timeout:** Generative requests use a client-side timeout of 120 seconds (`request_options={"timeout": 120.0}`) to prevent hanging indefinitely on unstable gRPC connections.
3.  **Intelligent Exponential Backoff:** Automatically backs off and sleeps for 35 seconds to refresh the rate limit quota if a standard HTTP 429 exception occurs.

---

## Project Structure

```text
multi-llm-debate/
├── config/
│   ├── __init__.py
│   └── settings.py              # API configurations, credentials, and candidate setups
├── data/
│   ├── problems/
│   │   └── problems.json        # Curated dataset of 25 complex reasoning problems
│   └── results/                 # Trace folders for output metrics and visual plots
│       ├── problem_*.json       # Complete execution traces per problem
│       ├── summary_*.json       # Consolidated accuracy evaluations
│       ├── baseline_comparison.json  # Multi-stage vs standard baseline outputs
│       ├── overall_performance.png
│       ├── category_performance.png
│       ├── judge_decisions.png
│       ├── problem_results.png
│       └── evaluation_report.txt
├── src/
│   ├── __init__.py
│   ├── models/
│   │   ├── __init__.py
│   │   └── gemini_wrapper.py    # Rate-limited Google GenAI API client
│   ├── debate/
│   │   ├── __init__.py
│   │   └── debate_system.py     # Stage flow orchestration & role allocation
│   └── evaluation/
│       ├── __init__.py
│       └── metrics.py           # Verification and analysis metrics
├── main.py                      # Main pipeline execution script
├── baseline_comparison.py       # Baseline vs debate benchmarking script
├── generate_plots.py            # Visual report generator (matplotlib/seaborn)
├── test_evaluation.py           # System diagnostic tests
├── check_judgements.py          # Judge output structure verifier
├── requirements.txt
├── .gitignore
└── README.md

