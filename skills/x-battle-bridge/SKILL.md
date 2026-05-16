---
name: x-battle-bridge
description: Coordinate the full X/Twitter content operating system when the user wants Hermes or an AI agent to read account memory, analyze X Posts CSV data, fetch trends, generate daily posts, critique drafts, and prepare review updates.
---

# X Battle Bridge

Use this as the command-center skill for the daily X workflow.

## Workflow

1. Read `passport.txt` with `account-passport`.
2. Import or analyze `data/latest_x.csv` with `x-data-analyzer`.
3. Fetch or read trends with `trend-scout`, including meme radar when `--auto-memes` is enabled.
4. Run Dashen v2 mode recognition:
   - no prior analysis date: baseline analysis
   - recent data: 7-day execution review
   - 60+ days of history: quarterly review
5. Run X algorithm weighting diagnosis with `x_algorithm.py`.
6. Run 0-5000 follower flow diagnosis with `flow_classifier.py`.
7. Build today’s strategy with `content-planner`.
8. Generate the daily content package with `content-generator`.
9. Critique and tighten drafts with `dbskill-critic`.
10. After the next CSV export, use `review-writer` to propose passport updates.

## Local Tool Layer

The current deterministic tool layer is:

```powershell
cd C:\Users\R50\Desktop\bridge-system
python run.py --auto-import-downloads --auto-trends --auto-memes --llm on --quality strong
```

The one-click AI entry is `run_bridge.bat`. It requires a configured DeepSeek-compatible API key.

## Output Contract

Produce a practical daily package, not a long explanation:

- yesterday/recent data diagnosis
- Dashen v2 mode recognition and execution health score
- X algorithm weighting diagnosis
- natural/community flow diagnosis
- today’s main target
- 10 short posts
- comment/reply candidates
- pure traffic meme section
- one long-form outline
- publish order
- review fields for tomorrow

Do not silently fall back to generic content when data is missing. Say what is missing and what can still be done.

## Dashen v2 Rules

- Do not treat total impressions as account growth.
- Separate homepage/original posts, reply-section distribution, and external amplification.
- If reply/comment content is high, keep using it for distribution but require homepage content to carry trust.
- If the current CSV shows impressions near 1, do not invent a viral formula; produce a small-batch test plan.
- Save only validated structures to passport memory; weak signals stay as candidates.

## X Algorithm Rules

- Likes are shallow; comments, quotes, saves, profile clicks, follows, and dwell are deeper.
- Main posts should stay at 1-3 per day because same-author candidates get discounted.
- Cold-start production should move into 20-40 high-quality same-lane replies per day.
- Account image must be stable; pure traffic can be used early, but vertical content must keep training the target cluster.
- Search is a second exposure channel; main posts should include natural searchable entities and evergreen structures.
- Avoid clickbait mismatch, explicit edge content, AI-template phrasing, and random lane switching.

## Pure Traffic Rules

- `meme_scout.py` saves hot topics under `trends/memes/YYYY-MM-DD/` by platform.
- Pure traffic posts can ignore persona fit, but should still avoid direct copying, rumor, high-risk politics, and explicit sexual content.
- Treat traffic score as a sorting signal, not a guarantee.

## 0-5000 Follower Flow Rules

- `flow_classifier.py` separates natural-flow posts from community-value posts.
- Natural-flow posts are for strangers and should use: concrete evidence + attitude + question.
- Community-value posts are for similar people and should use: tutorial, checklist, SOP, case breakdown, stance, or mutual-help entry.
- Review natural-flow posts after 18-30 hours.
- Review community-value posts in the first 1-3 hours.
- No community: 60% natural-flow, 25% value, 15% replies.
- Small community: 40% natural-flow, 40% value, 20% replies.
