---
title: Northbeam Cloud Enterprise Tier - Product Specification Sheet
doc_type: product_spec
tier: Enterprise
year: 2023
---
# Northbeam Cloud Enterprise Tier — Product Specification Sheet

Document NB-SPEC-ENT, version 2023.2. Applies to all Enterprise tier subscriptions signed or renewed on or after 1 April 2023.

## 1. Overview

The Enterprise tier is Northbeam Cloud's highest service tier. It is designed for regulated and global customers that need the strongest availability commitment, 24x7 priority support, customer-selected data residency and contractual breach notification. Every product in the Northbeam catalogue is available on the Enterprise tier.

## 2. Included products

| Product | Category | Included on Enterprise |
|---|---|---|
| ContactMatcher | Customer data | Yes |
| Marketing Suite | Marketing | Yes |
| Marketing Suite - Gold | Marketing | Yes |
| Site Analytics | Analytics | Yes |
| OneView | Analytics | Yes |
| FinanceHub | Finance | Yes |
| Data Smasher | Data engineering | Yes |
| SaaS Connector Pack | Integration | Yes |
| SaaS Connector Pack - Gold | Integration | Yes |
| ChatBot Plugin | Customer engagement | Yes |
| Storage | Platform | Yes |
| Support | Platform | Yes (Premier) |
| Big Ol Database | Platform | Yes (Enterprise only) |
| Alchemy | AI and machine learning | Yes (Enterprise only) |

Pricing is not part of this specification. Current list prices and approved discount levels are held in the Northbeam deal desk systems.

<<<PAGEBREAK>>>

## 3. Service Level Agreement (SLA)

The Enterprise SLA applies to the production environment of every included product.

| SLA metric | Enterprise commitment |
|---|---|
| Monthly uptime commitment | 99.95% |
| P1 (critical) initial response | 15 minutes, 24x7x365 |
| P2 (high) initial response | 1 hour, 24x7x365 |
| Recovery Point Objective (RPO) | 15 minutes |
| Recovery Time Objective (RTO) | 1 hour |
| Service credits | 10% of monthly fee below 99.95%; 25% below 99.9%; 50% below 99.0% |
| Data residency | Customer choice of US (Oregon), EU (Frankfurt) or APJ (Sydney); data stays in the chosen region |
| Security breach notification | Within 24 hours of confirmation |

Monthly uptime is measured per calendar month as total minutes minus unplanned downtime minutes, divided by total minutes. Scheduled maintenance is announced at least 7 days in advance, limited to 4 hours per month and excluded from downtime.

Service credits must be claimed within 30 days of the end of the affected month. Credits are the customer's sole financial remedy for missed uptime and are capped at 50% of the monthly fee.

### Priority definitions

- P1 (critical): production service unavailable or data integrity at risk, no workaround.
- P2 (high): major function degraded for many users, workaround is difficult.
- P3 (normal): minor function affected; response within 1 business day.

<<<PAGEBREAK>>>

## 4. Security and compliance features

- Encryption at rest with AES-256; customer-managed keys (BYOK) available for Storage and Big Ol Database.
- Encryption in transit with TLS 1.2 or higher on all endpoints.
- Single sign-on via SAML 2.0 and OIDC; multi-factor authentication enforced for all administrator accounts.
- Role-based access control with custom roles and quarterly access-review reports.
- Audit logs of administrative and data-access events, retained for 13 months and exportable to the customer's SIEM.
- Dedicated tenant isolation option for Big Ol Database and Alchemy.
- Data processing agreement (DPA) with EU Standard Contractual Clauses available on request.

## 5. Support model

Enterprise customers receive Premier Support: a named Technical Account Manager, 24x7 phone and chat for P1 and P2 issues, quarterly service reviews and a root-cause analysis report for every P1 incident within 5 business days.

## 6. Platform limits

| Limit | Enterprise |
|---|---|
| Named users | Unlimited |
| API rate limit | 5,000 requests per minute per tenant |
| Sandbox environments | 3 |
| Storage included | 10 TB, expandable |

Sample document – fictional vendor. Northbeam Cloud is a fictional company created for a demonstration.
