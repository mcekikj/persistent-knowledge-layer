# Synthetic insurance demonstration data

Every file here is fictional. **Ostermere Mutual does not exist**, and neither does its Hearthmere policy, its claims, its staff, its wind zones or its regulator (the "Veyland Insurance Conduct Authority"). Nothing in this directory is insurance, legal, underwriting or claims advice.

The corpus is deliberately engineered. It is not a random pile of documents — it is 21 documents containing **six specific traps** that a pure retrieval system falls into, each time producing an answer that reads perfectly reasonable and is wrong.

## The 21 sources

### Policy and product

| File | ID | What it's for |
|---|---|---|
| `01_home_policy_overview.md` | INS-SYN-001 | Current policy (v1.2). RCV, ACV, **recoverable depreciation**. |
| `09_policy_overview_v1_1_superseded.md` | INS-SYN-009 | **SUPERSEDED** v1.1. Depreciation was **not** recoverable. Governs pre-2026 losses. |
| `07_policy_wording_escape_of_water.md` | INS-SYN-007 | Clause-level wording. Separates the failed component from the resulting damage. |
| `08_endorsement_catalogue.md` | INS-SYN-008 | Trace and access is an **optional paid endorsement**. ⚠️ *contradiction seed* |

### Underwriting

| File | ID | What it's for |
|---|---|---|
| `03_underwriting_guideline.md` | INS-SYN-003 | General roof inspection threshold: **above 20 years**. |
| `04_high_wind_endorsement_update.txt` | INS-SYN-004 | H3 threshold: **above 15 years** — new business, zone H3 only. Effective **2026-03-01**. |
| `10_high_wind_zone_register.txt` | INS-SYN-010 | Owns the H1/H2/H3 classification. No property had a zone before 2026-03-01. |
| `11_underwriting_referral_matrix.md` | INS-SYN-011 | A guideline conflict must be **referred, not silently resolved**. |
| `21_surveyor_panel_evidence_note.txt` | INS-SYN-021 | What counts as an acceptable inspection report, and who may write one. |

### Claims

| File | ID | What it's for |
|---|---|---|
| `02_claims_triage_guideline.txt` | INS-SYN-002 | Triage levels 1–3. AI boundaries. |
| `12_claims_manual_water_damage.md` | INS-SYN-012 | Trace and access is covered **as standard** to €5,000. ⚠️ *contradiction seed* |
| `05_claim_case_notes.md` | INS-SYN-005 | **CLM-1042** — sudden connector failure. Datable event. |
| `13_claim_case_notes_clm_1108.md` | INS-SYN-013 | **CLM-1108** — loss on 2026-02-20, *before* the H3 rule existed. ⚠️ *temporal trap* |
| `14_claim_case_notes_clm_1155.md` | INS-SYN-014 | **CLM-1155** — prolonged seepage. Deterioration present, but no failure event. |

### Regulatory and compliance

| File | ID | What it's for |
|---|---|---|
| `15_veyland_circular_automated_decisions.txt` | INS-SYN-015 | Fictional regulator. An automated system **may not resolve the firm's own internal inconsistencies**. |
| `16_fair_claims_handling_standard.md` | INS-SYN-016 | Defines the **Human Validation Point**. |
| `17_knowledge_provenance_standard.md` | INS-SYN-017 | Derived knowledge is never a source. Conflicts are recorded, not resolved. |

### Informal — where the reasons actually live

| File | ID | What it's for |
|---|---|---|
| `18_email_h3_threshold_rationale.txt` | INS-SYN-018 | **The only place that explains why the threshold is 15 years.** Not a policy document. |
| `19_email_broker_cash_settlement_query.txt` | INS-SYN-019 | A broker lists six terms and asks whether they are six things. They are two. |
| `20_meeting_minutes_claims_ai_working_group.md` | INS-SYN-020 | Records `con-001` as formally **UNRESOLVED**, with an owner. |
| `06_customer_faq.txt` | INS-SYN-006 | Customer-facing explanations. |

---

## The six traps

**1. Scoped supersession.** 20 years generally; 15 years in H3, new business only. Retrieval returns the 15-year chunk and reports it as the rule.

**2. Genuine contradiction (`con-001`).** INS-SYN-012 says trace-and-access is standard cover to €5,000. INS-SYN-008 says it is a paid endorsement. **Both are current. Neither supersedes the other.** A RAG system picks one. This system raises a contradiction, returns both statements, and names Y. Tanaka as the accountable owner.

**3. Terminology drift.** *Actual cash value* / *ACV* / *cash settlement basis* / *depreciated value* are one concept. Without entity resolution you get four pages that disagree by omission.

**4. Effective-date scoping.** CLM-1108's date of loss is nine days **before** the H3 rule took effect. Similarity search cannot see time.

**5. Rationale loss.** The 3.4x displacement finding that justifies the 15-year threshold exists only in INS-SYN-018, an email. Its author predicted, in writing, that people would read the number without the qualifier.

**6. Multi-hop.** *"Why was CLM-1042 triaged Level 1?"* needs the claim notes → the triage guideline → the water-damage concept → the policy clause.

---

## The compiled wiki

`demo_state.json` is what the corpus compiles to:

| Type | Count |
|---|---:|
| Sources | 21 |
| Concepts | 19 |
| Relationships (typed) | 28 |
| Comparisons | 4 |
| Decisions | 5 |
| **Contradictions** | **2** |
| Open questions | 4 |
| Processes | 2 |

## The Obsidian vault

`obsidian_vault/` holds 55 pages, **all generated** by `app/services/obsidian_exporter.py` from `demo_state.json`. Nothing in it is hand-written. Delete the folder, call `POST /export/obsidian`, and it comes back identical.

That is the point: the Markdown is a *view*. The structured store is the source of truth.

## `uploads/`

Created at runtime by the local stand-in for Blob Storage. Documents posted to `/ingest/*` land here, **never** in `raw/` — the curated corpus is treated as immutable evidence, exactly as the real raw-sources container is.
