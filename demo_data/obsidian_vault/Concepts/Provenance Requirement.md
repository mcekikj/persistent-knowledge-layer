---
type: concept
concept_id: provenance-requirement
status: stable
confidence: 0.98
aliases: [provenance, traceability]
last_validated_at: 2026-05-06
---

# Provenance Requirement

Every derived statement must be traceable to the source document and version it came from. A generated summary is not a source and may never be cited as one. An artifact whose sources cannot be identified is deleted, not corrected.

## Relationships

- **requires** → [[Superseded Source]]  
  Traceability is only meaningful if the version of the source as it stood at derivation time is still retrievable.
- **enables** → [[Human Validation Point]]  
  A reviewer cannot provide meaningful involvement unless the evidence behind the recommendation is visible to them. Provenance is what makes the validation point more than a confirm button.

### Referenced by

- [[Trace and Access]] — **illustrates**

## Sources

- [[../Sources/INS-SYN-015]]
- [[../Sources/INS-SYN-016]]
- [[../Sources/INS-SYN-017]]
