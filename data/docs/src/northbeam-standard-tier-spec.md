---
title: Northbeam Cloud Standard Tier - Product Specification Sheet
doc_type: product_spec
tier: Standard
year: 2023
---
# Northbeam Cloud Standard Tier — Product Specification Sheet

Document NB-SPEC-STD, version 2023.2. Applies to all Standard tier subscriptions signed or renewed on or after 1 April 2023.

## 1. Overview

The Standard tier is Northbeam Cloud's entry tier for small businesses. It covers the core customer-data, marketing, analytics and integration products with business-hours support. Data is hosted in the United States only.

## 2. Included products

| Product | Category | Included on Standard |
|---|---|---|
| ContactMatcher | Customer data | Yes |
| Marketing Suite | Marketing | Yes |
| Site Analytics | Analytics | Yes |
| SaaS Connector Pack | Integration | Yes |
| ChatBot Plugin | Customer engagement | Yes |
| Storage | Platform | Yes (500 GB) |
| Support | Platform | Yes (Standard) |
| Marketing Suite - Gold | Marketing | Add-on |
| SaaS Connector Pack - Gold | Integration | Add-on |
| FinanceHub | Finance | No (Professional and above) |
| OneView | Analytics | No (Professional and above) |
| Data Smasher | Data engineering | No (Professional and above) |
| Big Ol Database | Platform | No (Enterprise only) |
| Alchemy | AI and machine learning | No (Enterprise only) |

Pricing is not part of this specification. Current list prices and approved discount levels are held in the Northbeam deal desk systems.

<<<PAGEBREAK>>>

## 3. Service Level Agreement (SLA)

| SLA metric | Standard commitment |
|---|---|
| Monthly uptime commitment | 99.5% |
| P1 (critical) initial response | 4 business hours |
| P2 (high) initial response | Next business day |
| Recovery Point Objective (RPO) | 24 hours |
| Recovery Time Objective (RTO) | 24 hours |
| Service credits | 5% of monthly fee below 99.5% |
| Data residency | US (Oregon) only |
| Security breach notification | Within 72 hours of confirmation |

Monthly uptime is measured per calendar month as total minutes minus unplanned downtime minutes, divided by total minutes. Scheduled maintenance is announced at least 3 days in advance and excluded from downtime.

Service credits must be claimed within 15 days of the end of the affected month and are capped at 5% of the monthly fee.

### Priority definitions

- P1 (critical): production service unavailable, no workaround.
- P2 (high): major function degraded.
- P3 (normal): minor function affected; response within 3 business days.

Business hours are 09:00–17:00 US Pacific time, Monday to Friday, excluding US public holidays.

<<<PAGEBREAK>>>

## 4. Security and compliance features

- Encryption at rest with AES-256 using Northbeam-managed keys.
- Encryption in transit with TLS 1.2 or higher.
- Username and password sign-in with optional multi-factor authentication; SSO is not available on Standard.
- Two fixed roles: Administrator and User.
- Audit logs of administrative events, retained for 90 days, viewable in the admin console.

## 5. Support model

Standard Support: email and web portal during business hours, community forum and online knowledge base. No named contacts.

## 6. Platform limits

| Limit | Standard |
|---|---|
| Named users | Up to 100 |
| API rate limit | 300 requests per minute per tenant |
| Sandbox environments | 0 |
| Storage included | 500 GB |

## 7. Upgrading

Customers can upgrade to Professional or Enterprise at any time; the higher SLA applies from the first day of the next calendar month after the upgrade.

Sample document – fictional vendor. Northbeam Cloud is a fictional company created for a demonstration.
