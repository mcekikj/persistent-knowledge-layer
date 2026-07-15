---
type: concept
concept_id: claim-triage-level
status: stable
confidence: 0.95
aliases: [triage level, triage]
last_validated_at: 2026-05-06
---

# Claim Triage Level

The urgency classification applied at first notice of loss: Level 1 Standard, Level 2 Priority, Level 3 Urgent. It determines speed of response. The AI assistant may propose a level and must show the supporting intake evidence, but may not assign one - including Level 1.

## Relationships

- **constrained_by** → [[Automated Decision Boundary]]  
  The assistant may propose a triage level and must show the evidence, but may not assign one, including Level 1.
- **requires_validation_by** → [[Human Validation Point]]  
  A handler must adopt the proposed level. The working group's reasoning: the proposals are trustworthy precisely because handlers read the intake themselves, so automating the adoption would remove the thing that makes the proposals good.

### Referenced by

- No inbound relationships.

## Sources

- [[../Sources/INS-SYN-002]]
- [[../Sources/INS-SYN-005]]
- [[../Sources/INS-SYN-013]]
- [[../Sources/INS-SYN-014]]
- [[../Sources/INS-SYN-020]]
