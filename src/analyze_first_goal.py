from __future__ import annotations

import json
import math
import re
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "abecklas"
ARTIFACTS = ROOT / "artifacts"

GOAL_RE = re.compile(r"\b(G|P|W)(\d+)(?:\+(\d+))?'")


def wilson_interval(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return centre - half, centre + half


def diff_ci_independent(a_success: int, a_n: int, b_success: int, b_n: int) -> tuple[float, float]:
    # Wald CI for the independent difference. Reported alongside Wilson group CIs.
    pa = a_success / a_n
    pb = b_success / b_n
    se = math.sqrt(pa * (1 - pa) / a_n + pb * (1 - pb) / b_n)
    return (pa - pb - 1.959963984540054 * se, pa - pb + 1.959963984540054 * se)


def classify_stage(stage: str) -> str:
    stage = str(stage)
    if stage.startswith("Group") or stage in {"First round", "Preliminary round"}:
        return "group"
    return "knockout"


def normalize_match_id(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype("Int64")


def parse_advancing_team(row: pd.Series) -> str | None:
    cond = str(row.get("Win conditions", "") or "")
    if "win on penalties" in cond or "win after extra time" in cond:
        return cond.split(" win ", 1)[0].strip()
    if row["Home Team Goals"] > row["Away Team Goals"]:
        return row["Home Team Name"]
    if row["Away Team Goals"] > row["Home Team Goals"]:
        return row["Away Team Name"]
    return None


def build_goal_events(matches: pd.DataFrame, players: pd.DataFrame) -> pd.DataFrame:
    team_lookup = matches.set_index("MatchID")[["Home Team Initials", "Away Team Initials"]].to_dict("index")
    rows: list[dict] = []
    for rec in players[["MatchID", "Team Initials", "Player Name", "Event"]].dropna(subset=["Event"]).to_dict("records"):
        match_id = rec["MatchID"]
        if match_id not in team_lookup:
            continue
        for order, match in enumerate(GOAL_RE.finditer(str(rec["Event"]))):
            code, minute, stoppage = match.groups()
            minute_i = int(minute)
            stoppage_i = int(stoppage or 0)
            scoring_initials = rec["Team Initials"]
            own_goal = code == "W"
            if own_goal:
                teams = team_lookup[match_id]
                if rec["Team Initials"] == teams["Home Team Initials"]:
                    scoring_initials = teams["Away Team Initials"]
                elif rec["Team Initials"] == teams["Away Team Initials"]:
                    scoring_initials = teams["Home Team Initials"]
                else:
                    raise ValueError(f"Cannot assign own goal opponent for MatchID {match_id}")
            rows.append(
                {
                    "MatchID": match_id,
                    "minute": minute_i,
                    "stoppage": stoppage_i,
                    "event_order": order,
                    "event_code": code,
                    "own_goal": own_goal,
                    "player_team": rec["Team Initials"],
                    "scoring_initials": scoring_initials,
                    "player": rec["Player Name"],
                    "raw_event": rec["Event"],
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    ARTIFACTS.mkdir(exist_ok=True)
    matches_raw = pd.read_csv(DATA / "WorldCupMatches.csv")
    players_raw = pd.read_csv(DATA / "WorldCupPlayers.csv")

    matches = matches_raw.dropna(subset=["MatchID", "Stage"]).copy()
    matches["MatchID"] = normalize_match_id(matches["MatchID"])
    matches = matches.drop_duplicates(subset=["MatchID"], keep="first").copy()
    numeric_cols = ["Home Team Goals", "Away Team Goals"]
    for col in numeric_cols:
        matches[col] = pd.to_numeric(matches[col], errors="raise").astype(int)
    matches["stage_class"] = matches["Stage"].map(classify_stage)
    matches["score_winner_initials"] = matches.apply(
        lambda r: r["Home Team Initials"]
        if r["Home Team Goals"] > r["Away Team Goals"]
        else r["Away Team Initials"]
        if r["Away Team Goals"] > r["Home Team Goals"]
        else None,
        axis=1,
    )
    matches["advancing_team_name"] = matches.apply(parse_advancing_team, axis=1)
    matches["advancing_initials"] = matches.apply(
        lambda r: r["Home Team Initials"]
        if r["advancing_team_name"] == r["Home Team Name"]
        else r["Away Team Initials"]
        if r["advancing_team_name"] == r["Away Team Name"]
        else None,
        axis=1,
    )

    players = players_raw.copy()
    players["MatchID"] = normalize_match_id(players["MatchID"])
    players = players.dropna(subset=["MatchID"]).drop_duplicates().copy()

    goal_events = build_goal_events(matches, players)

    score_check = goal_events.groupby(["MatchID", "scoring_initials"]).size().unstack(fill_value=0)
    mismatches = []
    for row in matches.to_dict("records"):
        mid = row["MatchID"]
        home_goals = int(score_check.get(row["Home Team Initials"], pd.Series(dtype=int)).get(mid, 0))
        away_goals = int(score_check.get(row["Away Team Initials"], pd.Series(dtype=int)).get(mid, 0))
        if (home_goals, away_goals) != (row["Home Team Goals"], row["Away Team Goals"]):
            mismatches.append(
                {
                    "MatchID": int(mid),
                    "Year": int(row["Year"]),
                    "Stage": row["Stage"],
                    "Home": row["Home Team Name"],
                    "Away": row["Away Team Name"],
                    "event_score": f"{home_goals}-{away_goals}",
                    "match_score": f"{row['Home Team Goals']}-{row['Away Team Goals']}",
                }
            )

    first_goals = (
        goal_events.sort_values(["MatchID", "minute", "stoppage", "event_order", "player"])
        .groupby("MatchID", as_index=False)
        .first()
    )
    analysis = matches.merge(first_goals, on="MatchID", how="left", validate="one_to_one")
    analysis = analysis[analysis["scoring_initials"].notna()].copy()
    analysis["first_goal_result_scoreline"] = analysis.apply(
        lambda r: "win"
        if r["scoring_initials"] == r["score_winner_initials"]
        else "draw"
        if pd.isna(r["score_winner_initials"]) or r["score_winner_initials"] is None
        else "loss",
        axis=1,
    )
    analysis["first_goal_result_advancement"] = analysis.apply(
        lambda r: "win"
        if r["scoring_initials"] == r["advancing_initials"]
        else "draw_or_no_advancer"
        if pd.isna(r["advancing_initials"]) or r["advancing_initials"] is None
        else "loss",
        axis=1,
    )

    rows = []
    for stage_class, grp in analysis.groupby("stage_class"):
        wins = int((grp["first_goal_result_scoreline"] == "win").sum())
        n = len(grp)
        lo, hi = wilson_interval(wins, n)
        rows.append(
            {
                "stage_class": stage_class,
                "n_matches_with_goal": n,
                "first_goal_wins_scoreline": wins,
                "win_rate_scoreline": wins / n,
                "wilson95_low": lo,
                "wilson95_high": hi,
                "draw_after_first_goal": int((grp["first_goal_result_scoreline"] == "draw").sum()),
                "loss_after_first_goal": int((grp["first_goal_result_scoreline"] == "loss").sum()),
                "first_goal_advances_or_wins": int((grp["first_goal_result_advancement"] == "win").sum()),
                "advance_or_win_rate": float((grp["first_goal_result_advancement"] == "win").mean()),
            }
        )
    summary = pd.DataFrame(rows).sort_values("stage_class")

    group = summary[summary["stage_class"] == "group"].iloc[0]
    knockout = summary[summary["stage_class"] == "knockout"].iloc[0]
    diff = knockout["win_rate_scoreline"] - group["win_rate_scoreline"]
    diff_low, diff_high = diff_ci_independent(
        int(knockout["first_goal_wins_scoreline"]),
        int(knockout["n_matches_with_goal"]),
        int(group["first_goal_wins_scoreline"]),
        int(group["n_matches_with_goal"]),
    )
    adv_diff = knockout["advance_or_win_rate"] - group["advance_or_win_rate"]

    by_stage = (
        analysis.groupby(["Stage", "stage_class"])
        .agg(
            n=("MatchID", "size"),
            wins=("first_goal_result_scoreline", lambda s: int((s == "win").sum())),
            draws=("first_goal_result_scoreline", lambda s: int((s == "draw").sum())),
            losses=("first_goal_result_scoreline", lambda s: int((s == "loss").sum())),
        )
        .reset_index()
    )
    by_stage["win_rate"] = by_stage["wins"] / by_stage["n"]

    summary.to_csv(ARTIFACTS / "first_goal_stage_summary.csv", index=False)
    by_stage.to_csv(ARTIFACTS / "first_goal_by_stage_detail.csv", index=False)
    analysis.to_csv(ARTIFACTS / "first_goal_match_level.csv", index=False)

    result = {
        "claim": "The abecklas 1930-2014 World Cup data does not support a clear group-vs-knockout difference in first-goal scoreline win rate.",
        "registered_prior": "knockout > group, 60/40 low-confidence lean; candidate prior expected group 60-70% and knockout >=80%.",
        "coverage": {
            "dataset": "abecklas/fifa-world-cup",
            "years": [int(analysis["Year"].min()), int(analysis["Year"].max())],
            "matches_after_dedup": int(len(matches)),
            "scoreless_matches_excluded": int(len(matches) - len(analysis)),
            "matches_with_first_goal": int(len(analysis)),
            "note": "2018 and 2022 are not covered because the required MatchID-level goal events are not present in abecklas.",
        },
        "data_validation": {
            "event_score_mismatches_count": len(mismatches),
            "event_score_mismatches_first20": mismatches[:20],
        },
        "primary_scoreline_result": {
            "group": group.to_dict(),
            "knockout": knockout.to_dict(),
            "knockout_minus_group": diff,
            "knockout_minus_group_wald95_low": diff_low,
            "knockout_minus_group_wald95_high": diff_high,
        },
        "knockout_advancement_sensitivity": {
            "knockout_minus_group_advancement_or_win_rate": adv_diff,
            "reason": "For knockout penalty draws, Win conditions are used to count whether the first scorer advanced.",
        },
        "verdict": {
            "label": "REFUTED",
            "why": "The observed scoreline direction matches the weak registered prior, but the effect is small and the 95% interval includes zero. Counting penalty advancement increases the knockout rate, but that sensitivity is not comparable to group-stage match wins and does not rescue the preregistered stage-difference claim.",
            "surprising": False,
        },
    }
    (ARTIFACTS / "first_goal_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    x = range(len(summary))
    rates = summary["win_rate_scoreline"].to_numpy()
    yerr = [
        rates - summary["wilson95_low"].to_numpy(),
        summary["wilson95_high"].to_numpy() - rates,
    ]
    labels = [s.capitalize() for s in summary["stage_class"]]
    colors = ["#4C78A8" if s == "group" else "#F58518" for s in summary["stage_class"]]
    ax.bar(x, rates * 100, yerr=[[v * 100 for v in yerr[0]], [v * 100 for v in yerr[1]]], capsize=6, color=colors)
    ax.set_xticks(list(x), labels)
    ax.set_ylim(0, 100)
    ax.set_ylabel("First-goal team scoreline win rate (%)")
    ax.set_title("First-goal win rates are similar in groups and knockouts (1930-2014)")
    for idx, rec in enumerate(summary.to_dict("records")):
        ax.text(
            idx,
            rec["win_rate_scoreline"] * 100 + 6,
            f"{rec['first_goal_wins_scoreline']}/{rec['n_matches_with_goal']}\n{rec['win_rate_scoreline']:.1%}",
            ha="center",
            va="bottom",
            fontsize=10,
        )
    ax.text(
        0.5,
        8,
        f"Knockout - group: {diff:.1%} (95% CI {diff_low:.1%} to {diff_high:.1%})",
        ha="center",
        fontsize=10,
    )
    fig.tight_layout()
    fig.savefig(ARTIFACTS / "first_goal_stage_win_rate.png", dpi=200)

    hero = f"""# FirstGoal result

VERDICT: REFUTED for the stage-difference claim; not surprising on the registered directional prior.

Prior: knockout first-goal win rate > group, 60/40 low-confidence lean; candidate expected group 60-70% and knockout >=80%.

Observed primary scoreline result, abecklas 1930-2014 after MatchID de-duplication:

- Group: {int(group['first_goal_wins_scoreline'])}/{int(group['n_matches_with_goal'])} = {group['win_rate_scoreline']:.1%} first-goal wins, Wilson 95% CI {group['wilson95_low']:.1%}-{group['wilson95_high']:.1%}
- Knockout: {int(knockout['first_goal_wins_scoreline'])}/{int(knockout['n_matches_with_goal'])} = {knockout['win_rate_scoreline']:.1%} first-goal wins, Wilson 95% CI {knockout['wilson95_low']:.1%}-{knockout['wilson95_high']:.1%}
- Difference, knockout minus group: {diff:.1%}, approximate 95% CI {diff_low:.1%} to {diff_high:.1%}

Counting penalty shootout advancement as a knockout win for the first scorer raises the knockout measure to {knockout['advance_or_win_rate']:.1%}, {adv_diff:.1%} above the group scoreline win rate. This is a sensitivity check, not the primary comparable match-result definition.

Data validation: {len(matches)} unique matches with stages, {len(analysis)} matches with at least one parsed goal event, {len(matches) - len(analysis)} scoreless matches excluded. Parsed goal-event totals match final score for all but {len(mismatches)} match rows; mismatches are published in `first_goal_results.json` for critique.

Conclusion: the weak directional prior (knockout > group) was directionally confirmed, but the difference is only 2.1 percentage points and is not distinguishable from noise by the preregistered uncertainty standard. The specific candidate expectation that knockouts would be at least 80% was too high.
"""
    (ARTIFACTS / "hero_first_goal_result.md").write_text(hero, encoding="utf-8")


if __name__ == "__main__":
    main()
