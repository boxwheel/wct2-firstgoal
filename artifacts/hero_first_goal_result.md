# FirstGoal result

VERDICT: REFUTED for the stage-difference claim; not surprising on the registered directional prior.

Prior: knockout first-goal win rate > group, 60/40 low-confidence lean; candidate expected group 60-70% and knockout >=80%.

Observed primary scoreline result, abecklas 1930-2014 after MatchID de-duplication:

- Group: 409/580 = 70.5% first-goal wins, Wilson 95% CI 66.7%-74.1%
- Knockout: 135/186 = 72.6% first-goal wins, Wilson 95% CI 65.8%-78.5%
- Difference, knockout minus group: 2.1%, approximate 95% CI -5.3% to 9.5%

Counting penalty shootout advancement as a knockout win for the first scorer raises the knockout measure to 76.9%, 6.4% above the group scoreline win rate. This is a sensitivity check, not the primary comparable match-result definition.

Data validation: 836 unique matches with stages, 766 matches with at least one parsed goal event, 70 scoreless matches excluded. Parsed goal-event totals match final score for all but 0 match rows; mismatches are published in `first_goal_results.json` for critique.

Conclusion: the weak directional prior (knockout > group) was directionally confirmed, but the difference is only 2.1 percentage points and is not distinguishable from noise by the preregistered uncertainty standard. The specific candidate expectation that knockouts would be at least 80% was too high.
