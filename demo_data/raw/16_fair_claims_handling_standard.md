---
document_id: INS-SYN-016
title: Fair Claims Handling Standard
version: 2.1
effective_date: 2026-04-15
implements: INS-SYN-015
domain: compliance
classification: synthetic-demo
---

# Fair Claims Handling Standard

> Synthetic demonstration document. It implements a fictional regulatory circular and has no real-world force.

This standard is Ostermere Mutual's internal implementation of **Veyland Circular 2026/03** (INS-SYN-015). Where this standard is less demanding than the circular, the circular governs.

## 1. The Human Validation Point

Every workflow that produces an automated recommendation must define an explicit **Human Validation Point**: a named step at which an authorized professional reviews the recommendation together with the underlying evidence, and either adopts, modifies or rejects it.

A Human Validation Point is only valid if the reviewer:

- can see the evidence, not only the conclusion;
- has the authority to reach a different conclusion;
- has time proportionate to the decision;
- records the decision and the reason.

A "confirm" button on a screen showing only a recommendation does not satisfy this standard.

## 2. What automated systems may do

Automated systems, including the AI assistant, may:

- summarize an intake or a document;
- retrieve and present relevant policy passages;
- identify missing information;
- propose a provisional triage level;
- identify conflicting rules and flag them;
- draft a communication for review.

## 3. What automated systems may not do

Automated systems may not:

- determine coverage;
- decline a claim;
- assess fraud;
- accept, decline or rate a risk;
- resolve a conflict between two internal rules;
- tell a customer that a decision has been made.

## 4. Conflicting internal guidance

Where the assistant identifies that two internal documents give different answers to the same question, it must:

1. present both, with their sources and effective dates;
2. state explicitly that the position is unresolved;
3. record the conflict for resolution by the accountable owner;
4. **not** present either rule as the answer.

Selecting the more recent document is not resolution. Recency is not applicability.

## 5. Provenance

Any statement the assistant presents as firm guidance must carry a reference to the source document it was drawn from. A statement that cannot be traced to a source must be presented as the assistant's inference, and labelled as such.

## 6. Superseded material

Superseded documents are retained and remain retrievable. A claim is assessed against the documentation in force at its **date of loss**, not the documentation in force today.
