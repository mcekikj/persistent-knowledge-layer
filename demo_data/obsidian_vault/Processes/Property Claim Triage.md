---
type: process
process_id: property-claim-triage
---

# Property Claim Triage

First-notice-of-loss triage for residential property claims. The assistant assembles the intake, identifies missing information and proposes a level with its supporting evidence. A handler adopts, modifies or rejects the proposal.

## Steps

1. Capture the required intake: policy and property identifier, date and time of loss, reported cause, safety and habitability status, photographs where safe, mitigation already completed, prior related losses.
2. The assistant summarizes the intake and flags missing required information.
3. The assistant retrieves the applicable policy and manual passages, using the DATE OF LOSS to select the policy version in force at that time.
4. The assistant proposes a triage level and shows the intake evidence supporting it.
5. A handler reads the intake and adopts, modifies or rejects the proposed level. This is the Human Validation Point. Adoption is recorded against the handler.
6. Any safety concern, structural issue or vulnerable-customer situation is escalated to a human immediately, regardless of the proposed level.

## Levels

- **Level 1 - Standard** — Minor visible damage, no safety concern, no continuing water entry, estimated exposure below EUR 5,000.
- **Level 2 - Priority** — Continuing water entry, temporary accommodation may be needed, multiple rooms affected, or exposure between EUR 5,000 and EUR 25,000.
- **Level 3 - Urgent** — Fire, structural instability, major flooding, possible injury, vulnerable customer, or exposure above EUR 25,000.

> [!caution] Automation boundary
> The assistant may not assign a triage level, including Level 1. It may not determine coverage, decline a claim, assess fraud, or tell a customer a decision has been made.

## Sources

- [[../Sources/INS-SYN-002]]
- [[../Sources/INS-SYN-005]]
- [[../Sources/INS-SYN-013]]
- [[../Sources/INS-SYN-014]]
- [[../Sources/INS-SYN-016]]
- [[../Sources/INS-SYN-020]]
