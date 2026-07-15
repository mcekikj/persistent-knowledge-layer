---
type: concept
concept_id: automated-decision-boundary
status: stable
confidence: 0.97
aliases: [AI boundary, automation boundary]
last_validated_at: 2026-05-06
---

# Automated Decision Boundary

The line between what an automated system may do (summarize, retrieve, identify gaps, propose, flag conflicts, draft) and what it may not (determine coverage, decline, assess fraud, rate a risk, resolve an internal conflict, or tell a customer a decision has been made).

## Relationships

- **depends_on** → [[Human Validation Point]]  
  The boundary is only real if a meaningful Human Validation Point exists downstream of every automated recommendation.

### Referenced by

- [[Underwriting Referral]] — **enforces**
- [[Claim Triage Level]] — **constrained_by**

## Sources

- [[../Sources/INS-SYN-002]]
- [[../Sources/INS-SYN-011]]
- [[../Sources/INS-SYN-015]]
- [[../Sources/INS-SYN-016]]
- [[../Sources/INS-SYN-020]]
