# wct2-firstgoal

Layer 2 experiment for the FIFA World Cup middle-out campaign, lane `FirstGoal`.

Hypothesis C09: the win rate of the first-scoring team differs between group-stage and knockout-stage World Cup matches. The registered gate prior was knockout > group, with a 60/40 low-confidence lean.

## Reproduce

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
mkdir -p data/abecklas
.venv/bin/kaggle datasets download abecklas/fifa-world-cup -p data/abecklas --unzip
.venv/bin/python src/analyze_first_goal.py
```

Raw Kaggle data is not committed. The required files are:

- `data/abecklas/WorldCupMatches.csv`
- `data/abecklas/WorldCupPlayers.csv`

The analysis covers 1930-2014 because the required `MatchID` goal-event join exists in abecklas. The 2018 and 2022 piterfm match file does not provide comparable first-goal event rows in this campaign's source-data contract.
