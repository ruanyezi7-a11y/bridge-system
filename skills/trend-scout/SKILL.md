---
name: trend-scout
description: Collect and classify current public trends for X content generation, including AI tools, money, university life, relationships, technology news, social discussion, and manual trend notes.
---

# Trend Scout

Use this when the user wants AI to find or use current topics.

## Sources

Current local files:

```text
C:\Users\R50\Desktop\bridge-system\trends\today_topics.txt
C:\Users\R50\Desktop\bridge-system\trends\auto_topics_YYYY-MM-DD.txt
C:\Users\R50\Desktop\bridge-system\trends\memes\YYYY-MM-DD\selected_memes.md
```

`run.py --auto-trends` fetches public Google News RSS topics. These are not X official trends.

`run.py --auto-memes` runs `meme_scout.py` and saves public hot-list topics by date and platform:

- weibo
- baidu
- bilibili
- google_news
- zhihu when accessible

Meme Scout is for traffic and net-feel. It does not need to fit the account persona.

## Classify

Group topics into:

- money
- relationships
- AI tools
- news
- university life
- playful tension
- comment-section angles
- personal-experience angles
- pure traffic/meme angles

## Fit Check

For each trend, decide:

- useful for this account?
- which content lane?
- safe to comment on?
- what angle fits a CS freshman building AI systems?
- for pure traffic: can it work without fitting the persona?
- risk level: low, medium, high

Avoid invented facts. If details are uncertain, frame as “I noticed this discussion” rather than reporting unverified claims.

Do not copy meme wording verbatim. Use second-order commentary, reaction, parody, or situation translation.

## Output

Return:

- 5-10 account-fit angles
- 8-15 pure traffic angles when meme radar is present
- source platform and risk level for each meme angle
