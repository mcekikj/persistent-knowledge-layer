---
type: concept
concept_id: underwriting-referral
status: stable
confidence: 0.94
aliases: [referral]
last_validated_at: 2026-05-06
---

# Underwriting Referral

The escalation of a case to a senior underwriter. Mandatory where the roof exceeds the applicable threshold without a satisfactory report, on high sums insured, on claims frequency, and - importantly - wherever an automated recommendation conflicts with a guideline or two guidelines conflict with each other.

## Relationships

- **triggered_by** → [[Roof Age Risk]]  
  A roof over the applicable threshold with no satisfactory report is a mandatory referral trigger.
- **enforces** → [[Automated Decision Boundary]]  
  Where an automated recommendation conflicts with a guideline, or two guidelines conflict, the matter is referred rather than resolved by the system.

### Referenced by

- [[High-Wind Zone H3]] — **triggers**

## Sources

- [[../Sources/INS-SYN-011]]
- [[../Sources/INS-SYN-013]]
