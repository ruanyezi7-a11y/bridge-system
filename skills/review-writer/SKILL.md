---
name: review-writer
description: Review next-day X performance, identify successful structures and attribution, and propose updates to passport memory without overfitting to one-off data.
---

# Review Writer

Use this after a new Posts CSV is available.

## Review

Compare the new export with the previous content package.

Identify:

- which post got attention
- whether attention came from own posts or replies
- whether there were follows or profile clicks
- which structure repeated
- execution health: short posts, long-form/link posts, reply ratio, conversion signal
- X algorithm signals: deep action ratio, dwell proxy, search readiness, author diversity risk, reply leverage
- whether total impressions hide weak conversion
- whether the homepage had enough trust content after comment-section distribution
- what did not work

## Write Back

Propose updates to `passport.txt`, but do not overfit.

Only mark a structure validated when it has at least one strong signal:

- follow
- profile click
- save/bookmark
- quote/repost
- meaningful comment
- long dwell/read-time proxy
- repeated engagement across multiple posts

Otherwise mark it as candidate.

## Output

Return:

```text
Dashen mode:
Execution health:
X algorithm score:
Validated:
Candidate:
Do not repeat:
Passport update suggestion:
Tomorrow’s test:
```
