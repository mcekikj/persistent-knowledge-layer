---
document_id: INS-SYN-017
title: Knowledge Provenance and Retention Standard
version: 1.0
effective_date: 2026-01-15
domain: compliance
classification: synthetic-demo
---

# Knowledge Provenance and Retention Standard

> Synthetic demonstration document.

This standard governs how derived knowledge — summaries, concept pages, comparisons and decision records produced by automated systems — is retained and traced at Ostermere Mutual.

## 1. Derived knowledge is not evidence

A generated summary, concept page or comparison is a **derived artifact**. It is an interpretation of one or more source documents. It is never itself a source, and it must never be cited as one.

Where a derived artifact is relied on in a decision, the underlying source must be available to the decision-maker.

## 2. Every derived statement carries provenance

Each derived artifact must record:

- the source documents it was derived from, by identifier;
- the version of each source at the time of derivation;
- the date of derivation;
- the date of last validation against the current sources;
- a confidence indication where the derivation was uncertain.

An artifact whose sources cannot be identified must be deleted, not corrected.

## 3. Superseded sources are retained

Superseded documents are not deleted. They are marked superseded, with the identifier of the superseding document and the date of supersession.

Derived artifacts that were built on a now-superseded source must be marked **stale** and re-derived. Until re-derivation, they must not be presented as current.

## 4. Conflicts are recorded, not resolved

Where two sources conflict, the conflict itself is recorded as a first-class object, with:

- the identifiers of the conflicting sources;
- the statement each source makes;
- the accountable owner for resolution;
- the status of the resolution.

An automated system must not close a conflict. It may only open one and propose candidate resolutions for the accountable owner.

## 5. Change is proposed, not applied

An automated system proposes changes to derived knowledge as a **patch**. The patch is validated, and where it affects a definition, a rule, a scope, an effective date, or resolves a conflict, it requires human approval before it is applied.

Low-risk patches — adding a source reference, adding a backlink, recording an alias that does not conflict with an existing one — may be applied automatically, and are logged.

## 6. Retention

Derived artifacts, the patches that produced them, and the identity of the approver are retained for the same period as the decisions they supported.
