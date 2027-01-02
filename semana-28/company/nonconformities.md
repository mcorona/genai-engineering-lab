# Nonconformities and training records

> **Not legal advice, and not a certification.** Sample Distribution Co. is an invented company. Nothing here shows conformity with ISO/IEC 42001.
> None of this happened. The dates, figures and records are examples, with roles and never names of people.

**Version of the procedure:** 1.0, approved by the general manager on 2027-02-08. **Next review:** 2028-02-08. The register and the training records are records, and have no version.
**Owner of the register:** AIMS coordinator. **Owner of the training records:** people manager. **State shown:** 2027-07-15, the day of the [review](management_review.md).

## How a nonconformity is handled (10.2)

A nonconformity is something that does not meet a rule that the company took on: a clause, a law, a contract or its own documents. A goal that is missed is not one by itself. It goes to the review.

1. **Correct it now,** and limit the damage.
2. **Find the cause.** Ask why until the answer is something that the company can change. "Somebody made a mistake" is not a cause.
3. **Look for the same problem elsewhere.**
4. **Act on the cause,** with an owner and a date. Cause and action are on record in 14 days.
5. **Check that it worked,** later and with evidence. Whoever did the action does not check it alone.
6. **Close it,** and change the risks or the documents if needed.

## The register

| No. | Found | What does not conform | Rule | Owner | Status |
|---|---|---|---|---|---|
| NC-01 | 2027-02-11, in the record of sites visited | Five of the eight people in the EU office used a public chat tool that nobody approved, with names and messages of customers | Policy, commitments 3 and 4 | IT manager | **Closed** on 2027-05-20 |
| NC-02 | 2027-04-15, by the operator | The application logs of LegacyBridge were deleted after 7 days. The company asks for 180 | [Control of documents](processes.md#control-of-documents-and-records-75) | IT manager | **Closed** on 2027-06-15 |
| NC-03 | 2027-04-20, by the people manager | One of the 12 accounts was opened before its user had the training | Goal G2, and the process P6 | IT manager | **Open:** action due on 2027-07-30 |
| NC-04 | 2027-04-22, by the general manager | The quarterly report due on 2027-04-15 had not arrived. It came on 2027-05-06 | Roles: a report every three months | General manager | **Open:** action due on 2027-08-02 |

### NC-01: a tool that nobody approved (not technical)

- **Correction:** the tool was blocked on 2027-02-12. The privacy lead told counsel on the day it was found, and saved a list of the customers and the
  kinds of data involved. Then, with counsel's consent, the five people deleted their conversations. It was rated as an incident of medium level.
- **Cause, by asking why:** they used it to translate messages. Why that tool? They had no approved one. Why not? Nobody knew that they needed it. Why not? The first inventory asked only the units in the
  United States. Why? The project was planned from the head office, and **no step asked every office what it needs.**
- **Elsewhere:** the other eight units were asked again by 2027-02-19. Nothing new was found.
- **Action, on record on 2027-02-19:** the inventory asks all nine units every three months. The EU office got 8 licenses of the approved assistant
  and a training session on 2027-02-26. Nobody was punished.
- **Check:** on 2027-05-20 the AIMS coordinator asked the eight people and looked at the record of sites. Nobody had used the tool again.

### NC-02: logs deleted too early (technical)

- **Correction:** from 2027-04-16 the operator copies the logs every working day to a folder with limited access. Those of the first days of the pilot, 2027-04-05 to 2027-04-08, were lost.
- **Cause:** LegacyBridge came with the setting of the lab's test deployments, [one week](../../semana-26/results/statement_of_applicability.md). The company set its period on 2027-03-01 and
  **never gave it to the builder as a requirement.**
- **Elsewhere:** the other two approved tools already keep their logs for 180 days or more.
- **Action, on record on 2027-04-26:** the builder changed the setting to 180 days on 2027-05-10. The approval form now lists how long records are kept, and the operator checks it before each start.
- **Check:** on 2027-06-15 the privacy lead looked in the system itself, and not in the copies, for the logs of three dates after 2027-05-10. All three were there.

### NC-03: access before training

- **Correction:** the account was suspended on 2027-04-20. The person had the training on 2027-04-26, and got the account back on that day.
- **Cause:** the form to open an account does not ask for the training. IT trusted a list sent by email, and **the list was of people invited, not of people trained.**
- **Elsewhere:** the other 11 accounts were compared with the training records on 2027-04-21. All had been trained first.
- **Action, on record on 2027-04-28:** the form asks for the date of the training, and IT does not open the account without it. It was planned for 2027-05-31 and was not done. The review gave it a new date,
  2027-07-30.
- **Check, planned for 2027-09-30:** the people manager looks at every account opened since the change.

### NC-04: a late report (not technical)

- **Correction:** the report arrived on 2027-05-06, three weeks late.
- **Cause, on record on 2027-05-12, after 20 days and not 14:** the AIMS coordinator was absent, and **nobody else could do the report.** It is risk R1, already known.
- **Elsewhere:** the invoices and the alarms also depend on one person each. Both owners have until 2027-09-30 to name a second one.
- **Action:** a deputy, decided by the review on 2027-07-15, after 84 days, and due on 2027-08-02.
- **Check, planned for 2027-10-14:** the deputy prepares the report of that quarter.

## Training records (7.2)

They follow the [literacy plan](../../semana-26/governance/literacy_plan.md). The exercise for users has five answers, two of them wrong. Whoever misses both repeats it with help.

| Role | People | What | Date | Time each | Result |
|---|---|---|---|---|---|
| Top management | 3 | The policy, the forbidden uses, the decision that they sign | 2027-02-02 | 15 minutes | 3 accepted the policy |
| All employees, with top management | 120 | Reading the AI policy | To 2027-05-14 | 15 minutes | 117 by 2027-04-30, and 120 by 2027-05-14 |
| EU office | 8 | Approved tools, data of customers | 2027-02-26 | 45 minutes | 8 attended |
| AIMS coordinator | 1 | Course on management systems for AI | 2027-01-25 to 2027-01-29 | 5 days | Certificate of attendance on file |
| System owner and privacy lead | 2 | Forbidden uses, harms, the decision | 2027-03-12 | 1 hour | 2 explained them without help |
| Users of LegacyBridge | 12 | What it can do, doubtful figures, how to report | 2027-03-23, and one on 2027-04-26 (NC-03) | 45 minutes | All passed. Some repeated the exercise with help |
| Users of the office assistant (AI-02) | 60 | What it may be used for, which data never goes in | 2027-02-08 to 2027-02-12 | 30 minutes | 57 attended, and 3 wait for their license until they do |
| Users of the invoice reader (AI-03) | 5 | Checking each field against the invoice | 2027-02-09 | 30 minutes | 5 found the planted error |
| Approvers, all of them also users | 3 | Reviewing an order from its data | 2027-03-25 | 45 minutes | 3 rejected the order that could not be checked |
| Approver: the operations director | 1 | Both parts, for users and approvers | Planned for 2027-09-21 | 90 minutes | Pending. It has to be done before purchase orders are turned on |
| Operators | 3 | Alarms, the switch, writing down an incident | 2027-03-24 | 2 hours | 3 passed. They tried the switch on 2027-03-30, in 18 minutes |

**What this table does not say:** who had to repeat the exercise, or how many. With groups this small, people could guess it. Only the people team and the auditor
see that detail, and it is never used to evaluate anybody.

**Next:** a shorter session for all users by 2028-03-31, or before a change of model.
