---
title: Northbeam Cloud Security Architecture Whitepaper
doc_type: security_whitepaper
tier: All
year: 2023
---
# Northbeam Cloud Security Architecture Whitepaper

Document NB-SEC-ARCH, version 3.1, published September 2023.

## 1. Purpose and scope

This whitepaper describes how Northbeam Cloud protects customer data across all products: ContactMatcher, Marketing Suite, Marketing Suite - Gold, Site Analytics, OneView, FinanceHub, Data Smasher, SaaS Connector Pack, SaaS Connector Pack - Gold, ChatBot Plugin, Storage, Support, Big Ol Database and Alchemy. Tier-specific commitments (uptime, response times, residency, breach notification) are defined in the Standard, Professional and Enterprise specification sheets; where a control differs by tier, this paper says so.

Northbeam maintains an information security management system aligned with ISO/IEC 27001 and undergoes an annual SOC 2 Type II examination. Reports are available to customers under NDA. Northbeam's control catalogue is mapped to NIST SP 800-53 Rev. 5 and organised by the six NIST Cybersecurity Framework 2.0 functions: Govern, Identify, Protect, Detect, Respond and Recover.

## 2. Shared responsibility

Northbeam is responsible for the security of the platform: infrastructure, network, application code, encryption and operational monitoring. Customers are responsible for their user accounts, role assignments, SSO configuration, the data they upload, and the integrations they enable through the SaaS Connector Pack.

<<<PAGEBREAK>>>

## 3. Infrastructure and network

- The platform runs on a major public cloud provider in three regions: US (Oregon), EU (Frankfurt) and APJ (Sydney). Each region uses at least three availability zones.
- Production, staging and corporate networks are separated. Production has no inbound access from the internet except through managed load balancers and a web application firewall.
- Administrative access to production goes through a bastion service with just-in-time approval and session recording.
- Distributed denial-of-service protection is applied at the network edge for all public endpoints.

## 4. Encryption

| Data state | Control | Tiers |
|---|---|---|
| At rest | AES-256, keys in a hardware-backed key management service, rotated yearly | All |
| At rest, customer-managed keys | BYOK for Storage and Big Ol Database | Enterprise |
| In transit, external | TLS 1.2 or higher; TLS 1.0/1.1 disabled | All |
| In transit, internal | Mutual TLS between services | All |
| Backups | Encrypted with the same key hierarchy as primary data | All |

## 5. Identity and access management

- Customer access: SAML 2.0 / OIDC single sign-on on Professional and Enterprise; multi-factor authentication is enforced for administrators on Professional and Enterprise and optional on Standard.
- Northbeam staff access follows least privilege. Production access requires MFA, a ticket and manager approval, expires after 8 hours and is reviewed quarterly.
- Service-to-service access uses short-lived credentials issued by the platform; no long-lived keys are stored in code.

<<<PAGEBREAK>>>

## 6. Logging and monitoring

- Administrative actions, authentication events and data-access events are logged centrally and protected from modification.
- Customer-visible audit log retention: Standard 90 days, Professional 12 months, Enterprise 13 months.
- Northbeam retains internal security logs for at least 13 months.
- A 24x7 security operations team triages alerts. Detection rules cover credential misuse, unusual data export and privilege escalation.

## 7. Resilience and backup

- Production data is replicated synchronously across availability zones within the customer's region.
- Point-in-time backups: every 15 minutes on Enterprise, every 4 hours on Professional and daily on Standard, matching each tier's RPO.
- Disaster recovery tests run twice a year; results are summarised in the SOC 2 report.

## 8. Secure development

- All code changes require peer review and pass static analysis and dependency scanning before deployment.
- An independent firm performs an annual penetration test; critical findings are fixed within 15 days.
- Northbeam runs a public vulnerability disclosure program.

## 9. Incident response

Northbeam's incident response plan defines triage, containment, eradication, recovery and post-incident review. Confirmed security breaches affecting customer data are notified to customers within the time stated in their tier's SLA: 24 hours (Enterprise), 48 hours (Professional) or 72 hours (Standard).

Sample document – fictional vendor. Northbeam Cloud is a fictional company created for a demonstration.
