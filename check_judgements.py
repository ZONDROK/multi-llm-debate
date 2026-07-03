import json
import re
from pathlib import Path

def extract_winner_robust(judgment):
    match = re.search(r'WINNER:\s*(Solver[_\s]?\d)', judgment, re.IGNORECASE)
    if match:
        winner = match.group(1)
        winner = winner.replace(' ', '_')
        return winner
    
    lines = judgment.split('\n')
    for i, line in enumerate(lines):
        if 'WINNER' in line.upper():
            if ':' in line:
                after_colon = line.split(':', 1)[1].strip()
                if after_colon:
                    solver_match = re.match(r'(Solver[_\s]?\d)', after_colon)
                    if solver_match:
                        return solver_match.group(1).replace(' ', '_')
            
            if i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                solver_match = re.match(r'(Solver[_\s]?\d)', next_line)
                if solver_match:
                    return solver_match.group(1).replace(' ', '_')
    
    return None


def check_judgments():
    results_dir = Path("data/results")
    
    print("="*60)
    print("CHECKING JUDGMENT PARSING")
    print("="*60)
    
    winners_found = []
    problems_checked = 0
    problem_details = []
    
    for file in sorted(results_dir.glob("problem_*.json")):
        if file.stem.startswith("summary"):
            continue
            
        problems_checked += 1
        
        with open(file, 'r', encoding='utf-8') as f:
            result = json.load(f)
        
        problem_id = result.get('problem', {}).get('id', 'N/A')
        judgment = result.get('judgment', '')
        
        print(f"\n--- Problem {problem_id} ---")
        
        winner = extract_winner_robust(judgment)
        
        if winner:
            print(f"Winner found: {winner}")
            winners_found.append(winner)
            problem_details.append({
                'id': problem_id,
                'winner': winner,
                'status': 'SUCCESS'
            })
        else:
            print(f"No winner extracted!")
            print(f"First 300 chars of judgment:")
            print(judgment[:300])
            print("...")
            winners_found.append('NONE')
            problem_details.append({
                'id': problem_id,
                'winner': None,
                'status': 'FAILED'
            })
    
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"Problems checked: {problems_checked}")
    print(f"Winners extracted: {len([w for w in winners_found if w != 'NONE'])}")
    print(f"Failed extractions: {len([w for w in winners_found if w == 'NONE'])}")
    
    if winners_found:
        from collections import Counter
        counts = Counter(winners_found)
        print("\nWinner distribution:")
        for winner, count in sorted(counts.items()):
            percentage = (count / len(winners_found)) * 100
            print(f"  {winner}: {count} ({percentage:.1f}%)")
    
    print("\n" + "="*60)
    print("DETAILED RESULTS")
    print("="*60)
    
    success_problems = [p for p in problem_details if p['status'] == 'SUCCESS']
    failed_problems = [p for p in problem_details if p['status'] == 'FAILED']
    
    if success_problems:
        print(f"\nSuccessfully parsed ({len(success_problems)}):")
        for p in success_problems:
            print(f"  Problem {p['id']}: {p['winner']}")
    
    if failed_problems:
        print(f"\nFailed to parse ({len(failed_problems)}):")
        for p in failed_problems:
            print(f"  Problem {p['id']}")

if __name__ == "__main__":
    check_judgments()