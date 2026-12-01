---
title: RFP Response - Kestrel Savings Bank (EMEA) - Enterprise Tier
doc_type: rfp_response
tier: Enterprise
year: 2023
---
# RFP Response: Kestrel Savings Bank — Customer Data and Analytics Platform

Response reference NB-RFP-2023-0412, submitted 14 June 2023. Customer region: EMEA (Germany and the Netherlands). Proposed tier: Enterprise. Products proposed: ContactMatcher, OneView, FinanceHub, Big Ol Database, SaaS Connector Pack - Gold.

## Executive summary

Kestrel Savings Bank asked for a cloud platform to unify customer records and financial reporting while meeting EU banking supervision and GDPR obligations. Northbeam proposes the Enterprise tier hosted in EU (Frankfurt), with customer-managed keys for Big Ol Database and a 24-hour breach notification commitment.

<<<PAGEBREAK>>>

## Section A — Availability and support

**A1. What uptime do you commit to contractually?**
99.95% monthly uptime under the Enterprise SLA, with service credits of 10%, 25% and 50% of the monthly fee below 99.95%, 99.9% and 99.0% respectively.

**A2. What are your incident response times?**
P1: 15 minutes, 24x7x365. P2: 1 hour, 24x7x365. A named Technical Account Manager and a root-cause report within 5 business days for every P1.

**A3. What are your RPO and RTO?**
RPO 15 minutes and RTO 1 hour, tested twice a year.

## Section B — Security

**B1. How is data encrypted?**
AES-256 at rest; customer-managed keys for Big Ol Database and Storage; TLS 1.2 or higher in transit and mutual TLS internally.

**B2. How do you control administrative access?**
SAML SSO, enforced MFA for administrators, custom roles, quarterly access-review reports. Northbeam staff access is just-in-time, approved and recorded.

**B3. How long are audit logs retained?**
13 months, exportable to the bank's SIEM.

<<<PAGEBREAK>>>

## Section C — Data protection

**C1. Where will our data be stored?**
EU (Frankfurt) only. Cross-region replication is disabled unless the bank approves it in writing.

**C2. What is your breach notification commitment?**
Within 24 hours of confirmation, with updates every 24 hours until containment. This gives the bank time to meet its 72-hour notification duty to the supervisory authority under GDPR Article 33.

**C3. Do you sign a DPA with Standard Contractual Clauses?**
Yes. The DPA and SCCs are attached as Appendix 2.

## Section D — Commercial

Commercial terms, pricing and any discount are in the separate commercial envelope and are subject to Northbeam deal desk approval. No price or discount commitment is made in this technical response.

## Outcome note (internal)

Shortlisted in July 2023; selected in September 2023. The evaluation team scored the Enterprise SLA and EU residency as fully meeting their vendor baseline.

Sample document – fictional vendor. Northbeam Cloud and Kestrel Savings Bank are fictional companies created for a demonstration.
