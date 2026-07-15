---
document_id: INS-SYN-020
title: Minutes - Claims AI Working Group
meeting_date: 2026-05-06
classification: synthetic-demo
---

# Minutes — Claims AI Working Group

**Date:** 6 May 2026
**Present:** D. Lindqvist (Underwriting), R. Achebe (Claims Operations), P. Nowak (Compliance), S. Halvorsen (Data & AI), Y. Tanaka (Product)

> Synthetic demonstration document. All names and decisions are fictional.

## 1. Trace and access — conflicting internal guidance

**Raised by:** R. Achebe.

Claims Operations reported that handlers are receiving two different answers about trace and access, depending on which document they consult.

- The **Claims Handling Manual** (INS-SYN-012, Chapter 7.3, in force 1 November 2025) states that trace-and-access costs are covered **as standard**, up to EUR 5,000, and instructs handlers to authorize expenditure up to that limit without referral.
- The **Endorsement Catalogue** (INS-SYN-008, v3.1, in force 1 January 2026) lists trace and access as **optional endorsement HS-TA-01**, at EUR 5,000, for an additional premium of EUR 24, and states that where it does not appear on the schedule the cost is not payable.

Both documents are current. Neither supersedes the other. They were written by different teams.

P. Nowak noted that this is precisely the situation contemplated by Veyland Circular 2026/03 §5: the firm's own documentation is internally inconsistent, and an automated system must not resolve the inconsistency on its own authority.

S. Halvorsen confirmed that the AI assistant had surfaced the conflict rather than choosing one — the assistant returned both statements with their sources and flagged the position as unresolved. The working group recorded this as the correct behaviour.

Y. Tanaka observed that the commercial answer is not obvious. If trace and access has been sold as an endorsement to some policyholders while being paid as standard to others, there is both a pricing question and a fairness question.

**ACTION 1:** Y. Tanaka to establish, from the policy administration system, how many in-force policies carry HS-TA-01 and how many trace-and-access payments have been made to policies without it. **Due 20 May 2026.**

**ACTION 2:** P. Nowak to advise on the customer-fairness position pending resolution. **Due 20 May 2026.**

**ACTION 3:** Pending resolution, handlers are to **refer** all trace-and-access questions rather than quoting a figure. No figure is to be communicated to a policyholder or a broker. **Effective immediately.**

**Status: UNRESOLVED.** Accountable owner: Y. Tanaka (Product). The working group explicitly declined to pick a rule in the meeting, on the grounds that the decision has pricing, reserving and conduct consequences that are outside its authority.

## 2. AI assistant and triage levels

**Raised by:** S. Halvorsen.

Proposal that the assistant be permitted to assign Triage Level 1 automatically for claims where no safety indicator is present, in order to reduce handler load.

P. Nowak objected. A triage level determines the speed of response, and for a vulnerable customer or an undetected safety issue, an incorrect Level 1 has real consequences. Under the Fair Claims Handling Standard, the assistant may **propose** a triage level, and a handler must adopt it.

R. Achebe supported the objection and added an operational point: handlers currently adopt the assistant's proposed level in roughly 90% of cases, which is fine, but only because they are reading the intake themselves. Removing the handler from the loop removes the thing that makes the 90% trustworthy.

**DECISION:** The assistant may **propose** any triage level, and must show the intake evidence supporting the proposal. It may **not assign** a triage level. This applies to all levels, including Level 1. Adoption is recorded against the handler.

**Rationale to be preserved:** the value of the assistant's proposal depends on the handler independently reading the evidence. An automated assignment would be trusted *because* the proposals had historically been good, while removing the very review that made them good. The working group considered this a general principle, not a claims-specific one.

## 3. Superseded documents in search results

**Raised by:** R. Achebe.

Handlers reported that searching for settlement guidance returns both the current policy overview (v1.2) and the superseded v1.1, and that it is not always obvious which is which.

**DECISION:** Superseded documents remain retrievable — they are needed for losses that occurred while they were in force — but must be visibly marked as superseded in any result, together with the identifier of the document that superseded them and the date. The date of loss, not today's date, determines which version applies.

## 4. Next meeting

3 June 2026.
