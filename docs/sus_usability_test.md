# Usability test plan and SUS questionnaire (NFR-3)

Success criteria from the SRS: at least 5 participants, an average SUS score of 70 or more, and at least 90% of participants completing each task.

## Setup

- Run the system with the seed data (`deployment/seed.sql`).
- Participants are not team members and have not seen the system before.
- Each participant uses a patient account (`patient1@clinic.com`) for tasks 1 to 4 and sees the Arabic version for task 5.
- Read each task aloud, do not help, and note the time and any problem.

## Tasks

| # | Task | Feature |
|---|------|---------|
| 1 | Log in and find a Cardiology doctor | FR-3, FR-6 |
| 2 | Open a doctor profile and book a free slot for tomorrow | FR-7, FR-8 |
| 3 | Open "My appointments" and cancel the appointment | FR-9 |
| 4 | Open "My prescriptions" and print a prescription | FR-19 |
| 5 | Switch the language to Arabic and return to the doctor search | FR-5 |

## Task results

Mark 1 for completed without help, 0 otherwise.

| Participant | T1 | T2 | T3 | T4 | T5 | Notes |
|-------------|----|----|----|----|----|-------|
| P1 | | | | | | |
| P2 | | | | | | |
| P3 | | | | | | |
| P4 | | | | | | |
| P5 | | | | | | |
| Completion rate | | | | | | |

## SUS questionnaire

Each statement is rated from 1 (strongly disagree) to 5 (strongly agree).

1. I think that I would like to use this system frequently.
2. I found the system unnecessarily complex.
3. I thought the system was easy to use.
4. I think that I would need the support of a technical person to be able to use this system.
5. I found the various functions in this system were well integrated.
6. I thought there was too much inconsistency in this system.
7. I would imagine that most people would learn to use this system very quickly.
8. I found the system very cumbersome to use.
9. I felt very confident using the system.
10. I needed to learn a lot of things before I could get going with this system.

## Answers

| Participant | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 | Q8 | Q9 | Q10 | SUS |
|-------------|----|----|----|----|----|----|----|----|----|-----|-----|
| P1 | | | | | | | | | | | |
| P2 | | | | | | | | | | | |
| P3 | | | | | | | | | | | |
| P4 | | | | | | | | | | | |
| P5 | | | | | | | | | | | |
| Average | | | | | | | | | | | |

## Scoring

1. For odd questions (1, 3, 5, 7, 9), the contribution is the answer minus 1.
2. For even questions (2, 4, 6, 8, 10), the contribution is 5 minus the answer.
3. Add the 10 contributions and multiply the sum by 2.5. The result is between 0 and 100.
4. The test passes when the average SUS is 70 or more and every task has a completion rate of 90% or more.

Example: answers 4, 2, 4, 2, 4, 2, 4, 2, 4, 2 give contributions 3, 3, 3, 3, 3, 3, 3, 3, 3, 3 = 30, and 30 × 2.5 = 75.

## Findings and changes

| Problem observed | Participants | Change made |
|------------------|--------------|-------------|
| | | |
