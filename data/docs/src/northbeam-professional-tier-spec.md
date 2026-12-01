---
title: Northbeam Cloud Professional Tier - Product Specification Sheet
doc_type: product_spec
tier: Professional
year: 2023
---
# Northbeam Cloud Professional Tier — Product Specification Sheet

Document NB-SPEC-PRO, version 2023.2. Applies to all Professional tier subscriptions signed or renewed on or after 1 April 2023.

## 1. Overview

The Professional tier is built for growing mid-market teams that need a strong availability commitment and extended support hours, with a choice of US or EU data residency. It includes the full analytics and finance product line but not the Enterprise-only platform products.

## 2. Included products

| Product | Category | Included on Professional |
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
| Support | Platform | Yes (Extended) |
| Big Ol Database | Platform | No (Enterprise only) |
| Alchemy | AI and machine learning | No (Enterprise only) |

Pricing is not part of this specification. Current list prices and approved discount levels are held in the Northbeam deal desk systems.

<<<PAGEBREAK>>>

## 3. Service Level Agreement (SLA)

| SLA metric | Professional commitment |
|---|---|
| Monthly uptime commitment | 99.9% |
| P1 (critical) initial response | 1 hour, 24x7 |
| P2 (high) initial response | 4 business hours |
| Recovery Point Objective (RPO) | 4 hours |
| Recovery Time Objective (RTO) | 8 hours |
| Service credits | 10% of monthly fee below 99.9%; 25% below 99.0% |
| Data residency | US (Oregon) or EU (Frankfurt), chosen at signup |
| Security breach notification | Within 48 hours of confirmation |

Monthly uptime is measured per calendar month as total minutes minus unplanned downtime minutes, divided by total minutes. Scheduled maintenance is announced at least 5 days in advance, limited to 6 hours per month and excluded from downtime.

Service credits must be claimed within 30 days of the end of the affected month and are capped at 25% of the monthly fee.

### Priority definitions

- P1 (critical): production service unavailable, no workaround.
- P2 (high): major function degraded, workaround is difficult.
- P3 (normal): minor function affected; response within 2 business days.

Business hours are 08:00–18:00 local time of the customer's primary contract region, Monday to Friday, excluding public holidays.

<<<PAGEBREAK>>>

## 4. Security and compliance features

- Encryption at rest with AES-256 using Northbeam-managed keys.
- Encryption in transit with TLS 1.2 or higher.
- Single sign-on via SAML 2.0; multi-factor authentication enforced for administrator accounts.
- Role-based access control with predefined roles.
- Audit logs of administrative events, retained for 12 months; export via API.
- DPA with EU Standard Contractual Clauses available on request.

## 5. Support model

Extended Support: 24x7 for P1 issues, business hours for P2 and below, a shared customer success manager and semi-annual service reviews.

## 6. Platform limits

| Limit | Professional |
|---|---|
| Named users | Up to 2,500 |
| API rate limit | 1,500 requests per minute per tenant |
| Sandbox environments | 1 |
| Storage included | 2 TB, expandable |

Sample document – fictional vendor. Northbeam Cloud is a fictional company created for a demonstration.
