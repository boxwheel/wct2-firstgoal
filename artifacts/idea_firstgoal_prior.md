# C09 FirstGoal experiment idea and registered prior

Hypothesis: the team that scores first wins World Cup matches at different rates in group-stage and knockout-stage matches; the inherited gate prior predicts the knockout first-goal win rate is higher than the group-stage rate.

Registered prior, inherited before examining the evidence in this experiment: knockout > group, with a 60/40 lean and low confidence. The candidate prior also expected 70-75% overall first-goal win rate, group 60-70%, and knockout at least 80%.

Decision rule: compute the first scoring team from `WorldCupPlayers.csv` goal events joined by `MatchID` to `WorldCupMatches.csv`, classify `Stage` as group or knockout, and compare the first-goal team's regulation/full-time match result. GREEN if the stage split is clear enough that the difference estimate and uncertainty rule out a trivial stage effect; REFUTED if knockout is not higher than group or the uncertainty is too wide to support a real difference.

Novelty note before evidence: first-goal effects are common in football analytics, but the all-World-Cup group-vs-knockout split using the abecklas `MatchID` join is not known to me as a standard published fact. Web novelty check will be recorded after the result.
