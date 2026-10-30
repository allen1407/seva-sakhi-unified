"""Score System Usability Scale responses.

CSV columns: participant, q1..q10 (each 1-5, standard SUS order: odd items positive, even negative).
Run: python -m tools.sus sus.csv
Prints each participant's score (0-100), the mean and n. Below ~68 is below the usual average.
"""
import csv
import statistics
import sys


def sus_score(answers: list[int]) -> float:
    if len(answers) != 10 or any(not 1 <= a <= 5 for a in answers):
        raise ValueError("SUS needs exactly 10 answers, each 1-5")
    odd = sum(answers[i] - 1 for i in range(0, 10, 2))
    even = sum(5 - answers[i] for i in range(1, 10, 2))
    return (odd + even) * 2.5


def main(path: str) -> None:
    scores = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            s = sus_score([int(row[f"q{i}"]) for i in range(1, 11)])
            scores.append(s)
            print(f"{row['participant']}: {s:.1f}")
    if scores:
        print(f"mean {statistics.mean(scores):.1f} over n={len(scores)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
