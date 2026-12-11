# Excellenta: SFR framework name changes (2026-10-15)

On 2026-10-15 SFR production was re-synced with the SCF 2026.1 workbook. Framework `name` values now come from the workbook's Authoritative Sources sheet. Codes and ids were kept for 169 frameworks. Nine codes were removed and 81 frameworks were added.

## What to check in `SFR_NAME_TO_LOCAL_CODE`

1. **Every key that is a name:** look it up in the "Renamed" table below. If the key was the old name, it no longer matches. Replace the key with the SFR `code`, which is unchanged, and match on `code` rather than `name` from now on.
2. **Every key or value that uses a removed code** (`FedRAMP`, `CMMC`, `GDPR`, `HIPAA`, `CCPA`, `SOX`, `LGPA`, `PIPEDA`, `UK-`): switch it to the replacement code in the "Removed codes" table. Any framework ids Excellenta stored for these (104–111, 417) no longer exist.
3. **Meaning changes that keep the same code:** these codes used to hold the wrong workbook column and now hold the base document. Check that your local mapping still means the same framework:
   - `PCI-DSS`: was SAQ P2PE only (74 mappings), now full PCI DSS 4.0.1 (1,218).
   - `NIST-800-53`: was the 800-53B High baseline, now SP 800-53 R5.
   - `NIST-800-171`: was 800-171A R3, now SP 800-171 R3.
   - `CIS-CSC`: was IG3, now the full CSC 8.1.
   - `US-FedRAMP`: was the LI-SaaS baseline, now the Low baseline. Moderate, High and LI-SaaS are new codes (`US-FEDRAMP-R5-MODERATE` and so on).
   - `US-CMMC`: was Level 3, now Level 1. Levels 2 and 3 are new codes.
   - `US-HIPAA`: was the Security Rule, now HIPAA Administrative Simplification. The Security Rule is a new code.
   - `CA`, `NZ`, `SG`, `EMEA-SA`, `EMEA-ES`, `EMEA-DE`, `EMEA-IL`: now the national data-protection law. Other national documents have new codes.
4. **Jurisdiction tags:** NIST, GovRAMP, BSI, TISAX, UL and NAIC frameworks are untagged (global), as the workbook lists them. If Excellenta's guard drops frameworks "tagged for other countries", these now pass as global.
5. **After the new code deploys:** EU member-state requests also return `EU`-tagged frameworks (GDPR, NIS2, DORA). Excellenta's guard must treat `EU` as matching DE, FR and the other member states, or it will drop them.
6. **One code changes again on the next resync:** `EMEA-GERMANY-BANKING-SUPERVISORY-REQUIREMENTS-FOR-` becomes `EMEA-GERMANY-BANKING-SUPERVISORY-REQUIREMENTS-FOR` (trailing dash fixed). Don't map it until after the resync.

## Removed codes

| Old code | Old name | Use instead | New name |
|---|---|---|---|
| `CCPA` (id 109) | California Consumer Privacy Act | `US-CA-CCPA` (id 366) | California Consumer Privacy Act (CCPA) (2026) |
| `CMMC` (id 104) | Cybersecurity Maturity Model Certification | `US-CMMC` (id 339) | Cybersecurity Maturity Model Certification (CMMC) 2.0 - Level 1 |
| `FedRAMP` (id 105) | Federal Risk and Authorization Management Program | `US-FedRAMP` (id 348) | FedRAMP R5 - Low Baseline |
| `GDPR` (id 110) | General Data Protection Regulation | `EU-GDPR` (id 393) | EU General Data Protection Regulation (GDPR) (2016) |
| `HIPAA` (id 106) | Health Insurance Portability and Accountability Act | `US-HIPAA` (id 355) | HIPAA Administrative Simplification (2013) |
| `LGPA` (id 111) | Lei Geral de Proteção de Dados | `BR-LGPD` (id 444) | Brazil - General Data Protection Law (LGPD) (2018) |
| `PIPEDA` (id 107) | Personal Information Protection and Electronic Documents Act | `CA` (id 445) | Canada - Personal Information Protection and Electronic Documents Act (PIPEDA) (2000) |
| `SOX` (id 108) | Sarbanes-Oxley Act | `US-SOX` (id 362) | SOX (2002) |
| `UK-` (id 417) | UK- | `EMEA-UK-DPA` (id 520) | UK - Data Protection Act (DPA) (1998) |

## Renamed (168 frameworks; codes and ids unchanged)

| Code | Old name | New name |
|---|---|---|
| `AICPA-PMF` | AICPA-PMF | AICPA Privacy Management Framework (PMF) (2020) |
| `AICPA-TSC` | AICPA-TSC | Trust Services Criteria (TSC) (2017) |
| `APEC-Privacy` | APEC-Privacy | APEC Privacy Framework (2015) |
| `AR` | AR | Argentina - Protection of Personal Data (2018) |
| `AU-APP` | AU-APP | Australia - Privacy Principles (2026) |
| `AU-CPS230` | AU-CPS230 | Australia - Prudential Standard CPS 230 (2023) |
| `AU-CPS234` | AU-CPS234 | Australia - Prudential Standard CPS 234 (2019) |
| `AU-Essential8` | AU-Essential8 | Australia - Essential Eight (2024) |
| `AU-ISM` | AU-ISM | Australia - Information Security Manual (ISM) (June 2024) |
| `AU-IoT` | AU-IoT | Australia - Code of Practice - Securing the Internet of Things for Consumers (2020) |
| `AU-Privacy` | AU-Privacy | Australia - Privacy Act of 1998 |
| `BM` | BM | Bermuda - Bermuda Monetary Authority Code of Conduct (2020) |
| `BR-LGPD` | BR-LGPD | Brazil - General Data Protection Law (LGPD) (2018) |
| `BS` | BS | Bahamas - DPA (2003) |
| `BSI-200` | BSI-200 | Standard 200-1 (v1.0) |
| `CA` | CA | Canada - Personal Information Protection and Electronic Documents Act (PIPEDA) (2000) |
| `CIS-CSC` | CIS-CSC | Critical Security Controls (CSC) (v8.1) |
| `CL` | CL | Chile - Act 19628 (1999) |
| `CN-Cyber` | CN-Cyber | China - Cybersecurity Law (2017) |
| `CN-DNSIP` | CN-DNSIP | China - Decision on Strengthening Network Information Protection (2012) |
| `CN-DSL` | CN-DSL | China - Data Security Law (2021) |
| `CN-Privacy` | CN-Privacy | China - Personal Information Protection Law (2021) |
| `CO` | CO | Colombia - Law 1581 (2012) |
| `COBIT` | COBIT | Control Objectives for Information and Related Technologies (COBIT) (2019) |
| `COSO` | COSO | Committee of Sponsoring Organizations (COSO) (2013) |
| `CR-CMM` | CR-CMM | Cyber Resilience Capability Maturity Model (CR-CMM) (2026) |
| `CSA-CCM` | CSA-CCM | Cloud Controls Matrix (CCM) (v4.1.0) |
| `CSA-IoT` | CSA-IoT | IoT Security Controls Framework (v2) |
| `EMEA-AE` | EMEA-AE | UAE - National Information Assurance Framework (NIAF) (2023) |
| `EMEA-AT` | EMEA-AT | Austria - Federal Act concerning the Protection of Personal Data (2000) |
| `EMEA-BE` | EMEA-BE | Belgium - Act of 8 December 1992 |
| `EMEA-CH` | EMEA-CH | Switzerland - FADP |
| `EMEA-DE` | EMEA-DE | Germany - Federal Data Protection Act (2017) |
| `EMEA-ES` | EMEA-ES | Spain - Royal Decree 1720/2007 |
| `EMEA-GR` | EMEA-GR | Greece - Protection of Individuals with Regard to the Processing of Personal Data (1997) |
| `EMEA-HU` | EMEA-HU | Hungary - Informational Self-Determination and Freedom of Information (2011) |
| `EMEA-IE` | EMEA-IE | Ireland - Data Protection Act (DPA) (2003) |
| `EMEA-IL` | EMEA-IL | Israel - Protection of Privacy Law, 5741 (1981) |
| `EMEA-IT` | EMEA-IT | Italy - Personal Data Protection Code (2003) |
| `EMEA-KE` | EMEA-KE | Kenya - Data Protection Act (DPA) (2019) |
| `EMEA-NG` | EMEA-NG | Nigeria - Data Protection Regulation (DPR) (2019) |
| `EMEA-NO` | EMEA-NO | Norway - Personal Data Act (PDA) (2018) |
| `EMEA-PL` | EMEA-PL | Poland - Act of 29 August 1997 on the Protection of Personal Data |
| `EMEA-QA` | EMEA-QA | Qatar - Personal Data Privacy Protection Law (PDPPL) (2020) |
| `EMEA-RS` | EMEA-RS | Serbia - Act of 9 November 2018 on Personal Data Protection |
| `EMEA-RU` | EMEA-RU | Russia - Federal Law of 27 (2006) |
| `EMEA-SA` | EMEA-SA | Saudi Arabia - Personal Data Protection Law (PDPL) (2023) |
| `EMEA-TR` | EMEA-TR | Turkey - Law on the Protection of Personal Data (LPPD) (2016) |
| `EMEA-ZA` | EMEA-ZA | South Africa - Protection of Personal Information Act (POPIA) (2013) |
| `EU-AI-Act` | EU-AI-Act | EU Artificial Intelligence Act (AI Act) (2024) |
| `EU-CRA` | EU-CRA | EU Cyber Resilience Act (CRA) (2022) |
| `EU-DORA` | EU-DORA | EU Digital Operational Resilience Act (DORA) (2023) |
| `EU-EBA` | EU-EBA | EU EBA Guidelines on ICT and Security Risk Management (2025) |
| `EU-GDPR` | EU-GDPR | EU General Data Protection Regulation (GDPR) (2016) |
| `EU-NIS2` | EU-NIS2 | EU NIS2 Directive (2022) |
| `EU-PSD2` | EU-PSD2 | EU Second Payment Services Directive (PSD2) (2015) |
| `HK` | HK | Hong Kong - Personal Data Ordinance (2022) |
| `IEC-60601` | IEC-60601 | IEC TR 60601-4-5 (2021) |
| `IEC-62443` | IEC-62443 | IEC 62443-2-1 (2024) |
| `IMO-Maritime` | IMO-Maritime | International Maritime Organization (IMO) Guidelines on Maritime Cyber Risk Management (2025) |
| `IN-DPDPA` | IN-DPDPA | India - DPDPA (2023) |
| `IN-ITR` | IN-ITR | India - Privacy Rules (2011) |
| `IN-SEBI` | IN-SEBI | India - SEBI CSCRF (2024) |
| `ISO-SAE-21434` | ISO-SAE-21434 | ISO 21434 (2021) |
| `ISO22301` | ISO22301 | ISO 22301 (2019) |
| `ISO27001` | ISO/IEC 27001 | ISO 27001 (2022) |
| `ISO27002` | ISO/IEC 27002 | ISO 27002 (2022) |
| `ISO27017` | ISO27017 | ISO 27017 (2015) |
| `ISO27018` | ISO27018 | ISO 27018 (2025) |
| `ISO27701` | ISO27701 | ISO 27701 (2025) |
| `ISO29100` | ISO29100 | ISO 29100 (2024) |
| `ISO31000` | ISO31000 | ISO 31000 (2018) |
| `ISO31010` | ISO31010 | ISO 31010 (2009) |
| `ISO42001` | ISO42001 | ISO 42001 (2023) |
| `JP-APPI` | JP-APPI | Japan - Act on the Protection of Personal Information (2020) |
| `JP-ISMAP` | JP-ISMAP | Japan - Information System Security Management and Assessment Program (ISMAP) |
| `KR` | KR | South Korea - Personal Information Protection Act (PIPA) (2011) |
| `MITRE-ATTACK` | MITRE-ATTACK | MITRE ATT&CK (v16.1) |
| `MPA-CSP` | MPA-CSP | Content Security Best Practices Common Guidelines (v5.3.1) |
| `MX` | MX | Mexico - Federal Law on Protection of Personal Data held by Private Parties (2010) |
| `MY` | MY | Malaysia - Personal Data Protection Act (PDPA) (2010) |
| `NAIC-MDL668` | NAIC-MDL668 | Insurance Data Security Model Law 668 (2017) |
| `NIST-800-160` | NIST-800-160 | NIST SP 800-160 (Vol 2, Rev 1) |
| `NIST-800-161` | NIST-800-161 | NIST SP 800-161 R1 UDP1 |
| `NIST-800-171` | NIST-800-171 | NIST SP 800-171 R3 |
| `NIST-800-172` | NIST-800-172 | NIST SP 800-172 |
| `NIST-800-207` | NIST-800-207 | NIST SP 800-207 |
| `NIST-800-218` | NIST-800-218 | NIST SP 800-218 |
| `NIST-800-37` | NIST-800-37 | NIST SP 800-37 R2 |
| `NIST-800-39` | NIST-800-39 | NIST SP 800-39 |
| `NIST-800-53` | NIST SP 800-53 | NIST SP 800-53 R5 |
| `NIST-800-82` | NIST-800-82 | NIST SP 800-82 R3 |
| `NIST-AI-600` | NIST-AI-600 | NIST AI 600-1 |
| `NIST-AI-RMF` | NIST-AI-RMF | NIST AI 100-1 (AI RMF 1.0) |
| `NIST-CSF` | NIST Cybersecurity Framework | NIST Cybersecurity Framework (v2.0) |
| `NIST-Privacy` | NIST Privacy Framework | NIST Privacy Framework (v1.0) |
| `NZ` | NZ | New Zealand - Privacy Act (2020) |
| `OECD-Privacy` | OECD-Privacy | OECD Privacy Principles (2010) |
| `OWASP-Top10` | OWASP-Top10 | OWASP Top 10 (2025) |
| `PCI-DSS` | PCI Data Security Standard | Payment Card Industry Data Security Standard (PCI DSS) (v4.01) |
| `PH` | PH | Philippines - Data Privacy Act (DPA) (2012) |
| `SCF-DPMP` | SCF-DPMP | Data Privacy Management Principle (DPMP) (2025) |
| `SG` | SG | Singapore - Personal Data Protection Ac (PDPA) (2012) |
| `SIG` | SIG | SIG (2025) |
| `SPARTA` | SPARTA | SPARTA Countermeasures |
| `SWIFT-CSF` | SWIFT-CSF | SWIFT Customer Security Controls Framework (2025) |
| `TISAX-ISA` | TISAX-ISA | TISAX ISA (6.0.3) |
| `TW` | TW | Taiwan - Personal Data Protection Act (PDPA) (2025) |
| `UL-2900` | UL-2900 | UL 2900-1 (2017) |
| `UN-R155` | UN-R155 | UN Regulation No. 155 (2021) |
| `UN-WP29` | UN-WP29 | UNECE WP.29 (2020) |
| `US-AK-PIPA` | US-AK-PIPA | Alaska Personal Information Protection Act (PIPA) (2009) |
| `US-C2M2` | US-C2M2 | Cybersecurity Capability Maturity Model (C2M2) (v2.1) |
| `US-CA-CCPA` | US-CA-CCPA | California Consumer Privacy Act (CCPA) (2026) |
| `US-CA-SB1386` | US-CA-SB1386 | California SB1386 (2002) |
| `US-CA-SB327` | US-CA-SB327 | California SB327 (2018) |
| `US-CERT-RMM` | US-CERT-RMM | CERT-RMM (v1.2) |
| `US-CISA-CPG` | US-CISA-CPG | CISA Cross-Sector Cybersecurity Performance Goals (CPG) (2.0) |
| `US-CISA-SSDAF` | US-CISA-SSDAF | CISA Secure Software Development Attestation Form (SSDAF) (2024) |
| `US-CISA-TIC` | US-CISA-TIC | CISA Trusted Internet Connections 3.0 Security Capabilities Catalog (TIC 3.0) |
| `US-CJIS` | US-CJIS | Criminal Justice Information Services (CJIS) Security Policy (v6.0) |
| `US-CMMC` | US-CMMC | Cybersecurity Maturity Model Certification (CMMC) 2.0 - Level 1 |
| `US-CO-CPA` | US-CO-CPA | Colorado Privacy Act (2021) |
| `US-COPPA` | US-COPPA | Children's Online Privacy Protection Act (COPPA) (2024) |
| `US-DFARS` | US-DFARS | DFARS 252.204-7012 |
| `US-DPF` | US-DPF | Data Privacy Framework (2023) |
| `US-DoD-ZT` | US-DoD-ZT | Department of War (DoW) - Zero Trust Execution Roadmap (v1.1) |
| `US-EO14028` | US-EO14028 | Executive Order 14028 - Improving the Nation's Cybersecurity |
| `US-FACTA` | US-FACTA | Fair & Accurate Credit Transactions Act (FACTA) & Fair Credit Reporting Act (FCRA) (2023) |
| `US-FAR` | US-FAR | FAR 52.204-21 |
| `US-FCA-CRM` | US-FCA-CRM | Farm Credit Administration (FCA) Cyber Risk Management (2023) |
| `US-FDA-21CFR` | US-FDA-21CFR | Food & Drug Administration (FDA) 21 CFR Part 11 (2025) |
| `US-FERPA` | US-FERPA | Family Educational Rights and Privacy Act (FERPA) (2010) |
| `US-FINRA` | US-FINRA | FINRA Cybersecurity Rules |
| `US-FIPPS` | US-FIPPS | US Fair Information Practice Principles (FIPPs) (1973) |
| `US-FTC` | US-FTC | Federal Trade Commission (FTC) Act |
| `US-FedRAMP` | US-FedRAMP | FedRAMP R5 - Low Baseline |
| `US-GLBA` | US-GLBA | Gramm Leach Bliley Act (GLBA) (2023) |
| `US-HHS-45CFR` | US-HHS-45CFR | HHS § 155.260 (2016) |
| `US-HIPAA` | US-HIPAA | HIPAA Administrative Simplification (2013) |
| `US-IL-BIPA` | US-IL-BIPA | Illinois Biometric Information Privacy Act (BIPA) (2008) |
| `US-IL-IPA` | US-IL-IPA | Illinois Identity Protection Act (IPA) (2009) |
| `US-IL-PIPA` | US-IL-PIPA | Illinois Personal Information Protection Act (PIPA) (2006) |
| `US-IRS-1075` | US-IRS-1075 | IRS 1075 (2021) |
| `US-MA-201CMR` | US-MA-201CMR | Massachusetts 201 CMR 17.00 (2008) |
| `US-MARS-E` | US-MARS-E | MARS-E Document Suite (2.0) |
| `US-NERC-CIP` | US-NERC-CIP | NERC Critical Infrastructure Protection (CIP) (2024) |
| `US-NISPOM` | US-NISPOM | National Industrial Security Program Operating Manual (NISPOM) (2020) |
| `US-NNPI` | US-NNPI | Safeguarding of NNPI (2010) |
| `US-NV-NOGE` | US-NV-NOGE | Nevada Operation of Gaming Establishment (NOGE) Regulation 5.260 (2024) |
| `US-NV-Privacy` | US-NV-Privacy | Nevada Privacy Law (2023) |
| `US-NV-SB220` | US-NV-SB220 | Nevada SB220 (2019) |
| `US-NY-DFS` | US-NY-DFS | New York Department of Financial Services 23NYCRR Part 500 (2023 Amendment 2) |
| `US-NY-SHIELD` | US-NY-SHIELD | New York SHIELD Act (SB S5575B) (2019) |
| `US-OR-646A` | US-OR-646A | Oregon Consumer Information Protection Act (ORS 646A) (2025) |
| `US-OR-CPA` | US-OR-CPA | Oregon Consumer Privacy Act (SB 619) (2023) |
| `US-SEC-Cyber` | US-SEC-Cyber | SEC Cybersecurity Rule (2023) |
| `US-SOX` | US-SOX | SOX (2002) |
| `US-TN-TIPA` | US-TN-TIPA | Tennessee Information Protection Act (TIPA) (2025) |
| `US-TSA` | US-TSA | TSA Security Directive 1580/82-2022-01 |
| `US-TX-BC521` | US-TX-BC521 | Texas Identity Theft Enforcement and Protection Act (BC521) (2009) |
| `US-TX-CDPA` | US-TX-CDPA | Texas Consumer Data Protection Act (2025) |
| `US-TX-DIR` | US-TX-DIR | Texas DIR Security Control Standards Catalog (v2.2) |
| `US-TX-SB2610` | US-TX-SB2610 | Texas Safe Harbor Law (SB2610) (2025) |
| `US-TX-SB820` | US-TX-SB820 | Texas SB820 (2019) |
| `US-TX-TXRAMP` | US-TX-TXRAMP | TX-RAMP 2.0 - Level 1 |
| `US-VA-CDPA` | US-VA-CDPA | Virginia Consumer Data Protection Act (2023) |
| `US-VT-Act171` | US-VT-Act171 | Vermont Data Broker Registration Act (Act 171 of 2018) |

## New frameworks (81)

`AMERICAS-CANADA-CSAG`, `AMERICAS-CANADA-ITSP-10-171`, `AMERICAS-CANADA-OSFI-B-13`, `APAC-NEW-ZEALAND-HISF-MICROSMALL-2023`, `APAC-NEW-ZEALAND-HISF-MLHSP-2023`, `APAC-NEW-ZEALAND-HISF-SUPPLIERS-2023`, `APAC-NEW-ZEALAND-NZISM-3.6`, `APAC-SINGAPORE-CYBER-HYGIENE-PRACTICE`, `APAC-SINGAPORE-MAS-TRM-2021`, `CIS-CSC-8.1-IG1`, `CIS-CSC-8.1-IG2`, `CIS-CSC-8.1-IG3`, `EMEA-EU-CYBER-RESILIENCY-ACT-ANNEXES`, `EMEA-EU-NIS2-ANNEX`, `EMEA-GERMANY-BANKING-SUPERVISORY-REQUIREMENTS-FOR-`, `EMEA-GERMANY-C5-2020`, `EMEA-ISRAEL-CDMO-1.0`, `EMEA-SAUDI-ARABIA-CSCC-1-2019`, `EMEA-SAUDI-ARABIA-ECC-1-2018`, `EMEA-SAUDI-ARABIA-IOT-CGIOT-1-2024`, `EMEA-SAUDI-ARABIA-OTCC-1-2022`, `EMEA-SAUDI-ARABIA-SACS-002`, `EMEA-SAUDI-ARABIA-SAMA-CSF-1.0`, `EMEA-SPAIN-311-2022`, `EMEA-SPAIN-BOE-A-2022-7191`, `EMEA-SPAIN-CCN-STIC-825`, `EMEA-UK-CAF-4.0`, `EMEA-UK-CAP-1850`, `EMEA-UK-CYBER-ESSENTIALS`, `EMEA-UK-DEFSTAN-05-138`, `EMEA-UK-DEFSTAN-05-138-L0`, `EMEA-UK-DEFSTAN-05-138-L1`, `EMEA-UK-DEFSTAN-05-138-L2`, `EMEA-UK-DEFSTAN-05-138-L3`, `EMEA-UK-DPA`, `GOVRAMP-CORE`, `GOVRAMP-HIGH`, `GOVRAMP-LOW`, `GOVRAMP-LOW-2`, `GOVRAMP-MODERATE`, `IEC-62443-3-3-2013`, `IEC-62443-4-1-2018`, `IEC-62443-4-2-2019`, `NIST-800-161-R1-C-SCRM-BASELINE`, `NIST-800-161-R1-FLOW-DOWN`, `NIST-800-161-R1-LEVEL-1`, `NIST-800-161-R1-LEVEL-2`, `NIST-800-161-R1-LEVEL-3`, `NIST-800-171-R2`, `NIST-800-171A`, `NIST-800-171A-2`, `NIST-800-53-R4`, `NIST-800-53B-R5-HIGH`, `NIST-800-53B-R5-LOW`, `NIST-800-53B-R5-MODERATE`, `NIST-800-53B-R5-PRIVACY`, `NIST-800-82-R3-HIGH-OT-OVERLAY`, `NIST-800-82-R3-LOW-OT-OVERLAY`, `NIST-800-82-R3-MODERATE-OT-OVERLAY`, `NIST-SP-800-66`, `PCI-DSS-4.0.1-SAQ-A`, `PCI-DSS-4.0.1-SAQ-A-EP`, `PCI-DSS-4.0.1-SAQ-B`, `PCI-DSS-4.0.1-SAQ-B-IP`, `PCI-DSS-4.0.1-SAQ-C`, `PCI-DSS-4.0.1-SAQ-C-VT`, `PCI-DSS-4.0.1-SAQ-D-MERCHANT`, `PCI-DSS-4.0.1-SAQ-D-SERVICE-PROVIDER`, `PCI-DSS-4.0.1-SAQ-P2PE`, `UL-2900-2-2-2016`, `US-CMMC-2.0-LEVEL-1-AOS`, `US-CMMC-2.0-LEVEL-2`, `US-CMMC-2.0-LEVEL-3`, `US-DOD-ZERO-TRUST-REFERENCE-ARCHITECTURE-2.0`, `US-FAR-52.204-25-NDAA-SECTION-889`, `US-FAR-52.204-27`, `US-FEDRAMP-R5-HIGH`, `US-FEDRAMP-R5-LI-SAAS`, `US-FEDRAMP-R5-MODERATE`, `US-HIPAA-SECURITY-RULE-NIST-SP-800-66-R2`, `US-TX-TX-RAMP-LEVEL-2`