---
name: account-passport
description: Read, interpret, and update the X account passport for positioning, target users, account stage, content boundaries, validated structures, and memory write-backs.
---

# Account Passport

Use this when the task touches long-term account memory.

## Source

Primary file:

```text
C:\Users\R50\Desktop\bridge-system\passport.txt
```

## Read

Extract:

- account name and follower count
- account stage
- target user
- core promise
- last analysis date and data period if present
- prior execution health score if present
- current judgment
- validated structures
- content boundaries
- today’s observation questions

## Update Rules

Only write new structures when there is evidence from Posts CSV:

- repeated interaction pattern
- homepage clicks
- follows
- quotes/reposts
- meaningful comments

Do not write a structure into passport just because one post got exposure. Mark it as “candidate” unless it creates downstream signal.

## Memory Format

Prefer short bullets:

```text
- 上次分析日期：
- 上次数据周期：
- 上次执行健康分：
- 结构名：数据样本 + 真实信号 + 复用方式
- 证据：日期、内容链接或内容摘要、关键数据
- 适用场景：
- 下次复用：
```

Keep the passport concise. Move temporary ideas to output review notes, not long-term memory.

## Dashen v2 Compatibility

The original Dashen skill uses a JSON passport. This local system currently uses `passport.txt`, so preserve the text format but keep the same memory ideas: baseline, analysis snapshots, execution history, viral patterns, fatigue signals, and notes.
