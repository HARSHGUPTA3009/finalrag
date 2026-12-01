---
title: Vendor Compliance Baseline for Cloud SaaS Providers
doc_type: compliance_baseline
tier: All
year: 2023
---
# Vendor Compliance Baseline for Cloud SaaS Providers

Document CB-2023, version 1.0. This baseline lists the minimum requirements a cloud SaaS vendor must meet before Northbeam's customers in regulated industries will approve it. Northbeam's presales team uses it to check each tier. Requirement IDs (CB-xx) are referenced in RFP responses.

Quoted legal and standards text is limited to public, freely reusable sources: Regulation (EU) 2016/679 (GDPR) from EUR-Lex, and NIST SP 800-53 Rev. 5 and the NIST Cybersecurity Framework (CSF) 2.0. ISO/IEC 27001, SOC 2 and PCI DSS are mentioned by name only.

## Summary of requirements

| ID | Area | Minimum requirement |
|---|---|---|
| CB-01 | Availability | Monthly uptime commitment of at least 99.9%, with service credits |
| CB-02 | Incident response time | P1 initial response within 1 hour, 24x7 |
| CB-03 | Recovery | RPO of 4 hours or less; RTO of 8 hours or less |
| CB-04 | Breach notification | Notify the customer without undue delay and within 72 hours of becoming aware |
| CB-05 | Encryption | Data encrypted at rest and in transit (TLS 1.2 or higher) |
| CB-06 | Audit logging | Administrative and access events logged; logs retained at least 12 months |
| CB-07 | Access control | MFA for privileged accounts; role-based access; least privilege |
| CB-08 | Data residency | EU personal data hosted in the EU, or transferred only with GDPR Chapter V safeguards |
| CB-09 | Assurance | Current independent attestation (for example ISO/IEC 27001 certificate or SOC 2 Type II report) |

<<<PAGEBREAK>>>

## CB-01 Availability floor

The vendor must contractually commit to at least 99.9% monthly uptime for production services and offer service credits when it is missed. This is an internal business requirement; it is not taken from a regulation. It supports the GDPR security requirement in Article 32(1)(b), which lists:

> "the ability to ensure the ongoing confidentiality, integrity, availability and resilience of processing systems and services;" — GDPR Art. 32(1)(b)

## CB-02 and CB-03 Response and recovery

P1 incidents must receive an initial response within 1 hour at any time of day. Recovery objectives must be RPO <= 4 hours and RTO <= 8 hours, and backups must be tested at least yearly. GDPR Article 32(1)(c) requires:

> "the ability to restore the availability and access to personal data in a timely manner in the event of a physical or technical incident;" — GDPR Art. 32(1)(c)

Related NIST SP 800-53 controls: CP-9 (System Backup) and CP-10 (System Recovery and Reconstitution).

## CB-04 Breach notification (72 hours)

The vendor must notify the customer of a personal data breach without undue delay and in any case within 72 hours of becoming aware of it. Shorter contractual timelines are preferred, because the customer, as controller, has its own 72-hour deadline:

> "In the case of a personal data breach, the controller shall without undue delay and, where feasible, not later than 72 hours after having become aware of it, notify the personal data breach to the supervisory authority competent in accordance with Article 55, unless the personal data breach is unlikely to result in a risk to the rights and freedoms of natural persons." — GDPR Art. 33(1)

> "The processor shall notify the controller without undue delay after becoming aware of a personal data breach." — GDPR Art. 33(2)

Related NIST SP 800-53 control: IR-6 (Incident Reporting).

<<<PAGEBREAK>>>

## CB-05 Encryption

Customer data must be encrypted at rest and in transit, using TLS 1.2 or higher for network traffic. GDPR Article 32(1)(a) names "the pseudonymisation and encryption of personal data" as an appropriate measure.

> "Protect the [Selection (one or more): confidentiality; integrity] of the following information at rest: [Assignment: organization-defined information at rest]." — NIST SP 800-53 Rev. 5, SC-28

> "Protect the [Selection (one or more): confidentiality; integrity] of transmitted information." — NIST SP 800-53 Rev. 5, SC-8

These map to NIST CSF 2.0 outcomes PR.DS-01 (data-at-rest) and PR.DS-02 (data-in-transit).

## CB-06 Audit logging

The vendor must log administrative actions, authentication events and access to customer data, protect logs from tampering, and keep them for at least 12 months. Related NIST SP 800-53 controls: AU-2 (Event Logging), AU-6 (Audit Record Review, Analysis, and Reporting), AU-9 (Protection of Audit Information) and AU-11 (Audit Record Retention).

## CB-07 Access control

Privileged accounts must use multi-factor authentication, access must be role-based, and access must be reviewed at least quarterly.

> "Implement multi-factor authentication for access to privileged accounts." — NIST SP 800-53 Rev. 5, IA-2(1)

> "Employ the principle of least privilege, allowing only authorized accesses for users (or processes acting on behalf of users) that are necessary to accomplish assigned organizational tasks." — NIST SP 800-53 Rev. 5, AC-6

<<<PAGEBREAK>>>

## CB-08 Data residency

Personal data of EU data subjects should be hosted in the EU. If it is processed outside the EU, the transfer must meet the conditions of GDPR Chapter V (Articles 44 to 50), for example an adequacy decision or Standard Contractual Clauses.

## CB-09 Independent assurance

The vendor must provide a current independent attestation, such as an ISO/IEC 27001 certificate or a SOC 2 Type II report, covering the services in scope. Where card data is processed, PCI DSS compliance is also required. This baseline does not reproduce text from those standards.

## How to use this baseline

For each vendor tier, mark every CB requirement as Met, Partially met or Not met, and cite the vendor document and page as evidence. A tier is approved only if CB-01 to CB-08 are Met.

## Sources

- Regulation (EU) 2016/679 (General Data Protection Regulation), Articles 32, 33 and 44–50. © European Union, https://eur-lex.europa.eu/eli/reg/2016/679/oj. Reuse authorised under Commission Decision 2011/833/EU.
- NIST SP 800-53 Rev. 5, Security and Privacy Controls for Information Systems and Organizations, https://doi.org/10.6028/NIST.SP.800-53r5. Work of the US Government, not subject to copyright in the United States.
- NIST Cybersecurity Framework (CSF) 2.0, https://doi.org/10.6028/NIST.CSWP.29.

Sample document – fictional vendor. Northbeam Cloud is a fictional company created for a demonstration.
