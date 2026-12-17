# Accuracy

All tickets are synthetic and the Hindi and Bangla were not checked by a native speaker, so real tickets may score differently. Triage threshold: 45% category confidence.

## Test 1: 100 fresh tickets never used for training

| Language | Language | Category | Urgency | Urgency within one level | Tickets sent to triage | Category right when not in triage |
|---|---|---|---|---|---|---|
| en | 100% | 100% | 65% | 95% | 3 of 20 | 100% |
| hi | 100% | 95% | 85% | 95% | 3 of 20 | 100% |
| bn | 100% | 95% | 70% | 100% | 2 of 20 | 94% |
| hinglish | 100% | 95% | 75% | 100% | 2 of 20 | 100% |
| banglish | 100% | 95% | 75% | 90% | 2 of 20 | 100% |

## Test 2: 25 short, messy messages (typos, no punctuation), five per language form

Written after the word lists, but by the same author, so treat it as a rough guide. Only five messages per row.

| Language | Language | Category | Urgency | Urgency within one level | Tickets sent to triage | Category right when not in triage |
|---|---|---|---|---|---|---|
| en | 100% | 100% | 80% | 100% | 0 of 5 | 100% |
| hi | 100% | 100% | 80% | 100% | 1 of 5 | 100% |
| bn | 100% | 60% | 60% | 80% | 1 of 5 | 75% |
| hinglish | 100% | 100% | 80% | 100% | 1 of 5 | 100% |
| banglish | 100% | 100% | 100% | 100% | 1 of 5 | 100% |

## Test 3: cross-validation on the 600 training tickets (issues held out together)

| Language | Language | Category | Urgency | Urgency within one level | Tickets sent to triage | Category right when not in triage |
|---|---|---|---|---|---|---|
| en | 100% | 71% | 51% | 87% | 31 of 120 | 79% |
| hi | 100% | 62% | 51% | 82% | 33 of 120 | 66% |
| bn | 100% | 69% | 57% | 84% | 36 of 120 | 76% |
| hinglish | 100% | 65% | 57% | 83% | 33 of 120 | 75% |
| banglish | 100% | 68% | 57% | 84% | 26 of 120 | 73% |
