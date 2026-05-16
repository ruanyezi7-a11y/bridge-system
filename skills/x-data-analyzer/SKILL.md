---
name: x-data-analyzer
description: Analyze exported X/Twitter Posts CSV data, distinguish original posts from replies, summarize recent performance, and identify structures, signals, and attribution risks.
---

# X Data Analyzer

Use this when reading X Posts CSV exports.

## Source

Default file:

```text
C:\Users\R50\Desktop\bridge-system\data\latest_x.csv
```

The script can auto-import the newest recognized CSV from Downloads.

## Analyze

Report:

- date range and sample count
- total impressions, engagements, profile clicks, follows
- average impressions and max single-post impressions
- original/homepage count vs reply/comment count
- reply ratio and whether homepage content is too thin
- execution health score using cold-start targets
- X algorithm score: deep actions vs shallow likes, dwell proxy, search readiness, author diversity risk, reply leverage
- top original posts
- top replies/comments
- content type breakdown such as AI/tech, money, relationships, university life, content system
- high-exposure but low-conversion posts
- candidate structures
- attribution risk: own post, reply section, external amplification, quote/repost

## Signals

Do not rank by impressions alone. Prefer:

- follows
- profile clicks
- bookmarks/saves
- quotes/reposts
- replies
- dwell/read-time proxy
- engagement rate with enough impressions

Replies starting with `@` are useful for distribution analysis, but should not automatically become homepage content.

If multiple posts show impressions near 1, say the data is not enough to infer taste. Treat the next day as small-batch testing.

## X Algorithm Rules

Apply the local `x_algorithm.py` model:

- Likes are shallow signal.
- Replies, quotes, reposts, bookmarks, profile clicks, new follows, and dwell are deeper signals.
- Main posts should stay around 1-3 per day; extra production goes to replies.
- Reply leverage target for cold start: 20-40 high-quality same-lane replies per day.
- Stable account image matters; pure traffic should be separated from vertical content.
- Search long-tail matters; main posts should include natural searchable entities, not hashtag stuffing.

## Output

Return a concise diagnosis:

```text
What worked:
What did not work:
Best reusable structure:
Main attribution risk:
What to test today:
```
