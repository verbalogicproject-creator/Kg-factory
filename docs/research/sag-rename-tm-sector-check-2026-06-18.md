<!-- last-verified: 2026-06-18 -->
> Parent: [docs/research/](.) · Related: [sag-strategy-monetization-ip-2026-06-18.md](sag-strategy-monetization-ip-2026-06-18.md) · [docs/methodology/sag-substrate-methodology.md](../methodology/sag-substrate-methodology.md)

# SAG Rename — Trademark & Sector Availability Check (June 2026)

```yaml
ai_card:
  id: sag-rename-tm-sector-check.2026-06-18
  kind: trademark-sector-research
  status: live
  scope: Name availability — Declarum + SAGE — developer-tooling / AI-infrastructure sector
  jurisdiction_primary: Israel (ILPO), secondary EUIPO / WIPO
  candidates: [Declarum, SAGE]
  research_date: 2026-06-18
  research_method: 8 targeted web searches; all load-bearing claims cited to source
  prior_report: sag-strategy-monetization-ip-2026-06-18.md (general TM strategy)
```

---

## Executive Recommendation (≤300 words)

**Use Declarum. Do not use SAGE.**

Declarum has no recoverable web or trademark presence in software, developer tooling, or AI infrastructure. Six searches across English and Spanish, LinkedIn, Crunchbase, and Spanish business directories returned zero instances of any software or tech entity using the name. The likely entity Eyal recalled is either a small Spanish tax/legal gestoria with minimal digital footprint — a completely unrelated sector — or a false memory. Either way, the conflict risk in developer tooling is currently undetectable.

SAGE is the opposite situation. Three distinct entities now occupy the developer-tooling / AI-infrastructure sector simultaneously:

1. **Sage Group plc (Sage Intacct)** — a publicly traded, £10B+ accounting software company that launched an MCP server product ("Sage Intacct AI Gateway") in November 2025 and expanded it in April–May 2026. Their developer platform explicitly targets AI agent builders with the same toolchain vocabulary (MCP, event log, observability, governance). This is the direct-sector collision.

2. **Rubrik SAGE** — "Semantic AI Governance Engine," launched at RSAC March 2026. AI governance / agentic control plane for enterprise. Named "SAGE" as a product acronym by a major cybersecurity public company. Developer tooling adjacent; agent infrastructure squarely overlaps.

3. **SAGE Publishing** and **SAGE Therapeutics** — not sector-relevant, but they widen the trademark crowd, increasing filing risk and potential opposition.

A "SAGE Protocol" or "SAGE Substrate" entry into this space in 2026 would immediately encounter three senior uses in directly adjacent or identical sectors. The conflict risk is high enough to recommend full pivot.

**Verdict:**
- Declarum — Safe to use (no sector occupancy found; register ILPO class 42 promptly).
- SAGE — High conflict risk — recommend pivot.

If Declarum is rejected for non-technical reasons, the recommended alternative is **Factum** (see §3).

---

## §1 — Declarum Analysis

### 1.1 Sector occupancy

No software, developer-tooling, or AI-infrastructure entity using the name "Declarum" was found across the following search surfaces:

- English web search (developer tooling, AI infrastructure focus)
- Spanish-language web search (empresa, software, servicios legales, asesoría fiscal)
- LinkedIn company search
- Crunchbase company search
- domain name signal search (declarum.com / declarum.es)

The closest phonetic matches in tech are **Declara** (a content-curation platform, essentially dormant — declara.com shows only a "launching soon" page), **Declar.ai** (AI customs clearance, unrelated sector), and **Decklaration** (NY digital agency). None of these are "Declarum," and none operate in the event-log / observability / AI protocol space.

The Latin root — *declarare* (to make clear, to declare) — is etymologically appropriate for an event-schema protocol. It is also the root of the Spanish accounting term "declaración fiscal" (tax return), which is why Spanish accounting gestorías tend to use "declara-" prefixed names. That is the most likely source of Eyal's intuition that "something in Spain" uses the name: companies like **Declarando** (declarando.es — tax software for freelancers) and **DeclaraYa** (declaraya.es — accounting advisory) are in the same phonetic neighborhood. Neither uses "Declarum."

### 1.2 Trademark database status

EUIPO's eSearch and WIPO's Global Brand Database both returned CAPTCHA-gated pages during this research session. Direct programmatic access was not possible. However:

- No domain (declarum.com, declarum.es, declarum.io) resolves to an active tech company based on search evidence.
- No LinkedIn or Crunchbase profile for "Declarum" exists.
- OEPM (Spanish Patent Office) search was indirect; no Spanish-language search returned a hit.

Recommended action: before filing, run a manual check on OEPM at [https://www.oepm.es/en/](https://www.oepm.es/en/) and EUIPO eSearch at [https://euipo.europa.eu/eSearch/](https://euipo.europa.eu/eSearch/) for the exact string "DECLARUM" in classes 42 (software services) and 38 (communication services). This is a 15-minute check that should precede any ILPO filing.

### 1.3 Conflict assessment

**No substantial trademark or branding conflict detected in the developer-tooling sector.**

Hedge: the absence of web evidence is not the same as a clear register. A small gestoria in Barcelona could hold an OEPM registration in a financial services class (class 36) without any web presence. That registration would not conflict with a class 42 software filing in Israel, but could complicate an EU expansion. Verify directly before EU filing.

### 1.4 Recommendation

**Safe to use.** Register ILPO class 42 as the first move. Verify OEPM/EUIPO for exact string before any EU filing.

---

## §2 — SAGE Analysis

### 2.1 Sector occupancy

Three entities now occupy "SAGE" in developer tooling, AI infrastructure, and directly adjacent sectors:

**Entity 1: Sage Group plc / Sage Intacct**
- FTSE 100 accounting and ERP software company (~£10B market cap).
- Launched **Sage Intacct AI Gateway** with an **MCP server** in November 2025.
- Expanded to **Sage Agent Builder** and an **AI Developer Platform** in April 2026.
- Their developer platform documentation uses the vocabulary: MCP server, AI agent orchestration, REST APIs, role-based governance, developer-partner ecosystem.
- Press release (April 2026): "Sage unveiled new AI development tools including Sage Agent Builder and the AI Gateway… give partners a more structured way to design, test and deploy AI-powered experiences."
- Source: [https://www.sage.com/en-us/news/press-releases/2026/04/sage-expands-developer-platform-with-new-ai-tools-and-commercial-models/](https://www.sage.com/en-us/news/press-releases/2026/04/sage-expands-developer-platform-with-new-ai-tools-and-commercial-models/)
- Source: [https://www.sage.com/en-us/sage-business-cloud/intacct/product-capabilities/platform/ai-gateway/](https://www.sage.com/en-us/sage-business-cloud/intacct/product-capabilities/platform/ai-gateway/)

**Entity 2: Rubrik SAGE (Semantic AI Governance Engine)**
- Launched at RSAC 2026, March 23, 2026, by Rubrik (NYSE: RBRK, ~$7B+ market cap cybersecurity company).
- "SAGE" is Rubrik's product name for its AI agent governance control plane — real-time semantic policy enforcement for autonomous agents.
- Technical scope: agent behavior control, policy intent parsing, audit and remediation. Overlaps with SAG's audit, gate, and event-log roles.
- In June 2026, Rubrik shipped Agent Cloud for Anthropic's Claude Code, expanding into the exact developer-tooling / AI-agent infrastructure space.
- Source: [https://www.rubrik.com/company/newsroom/press-releases/26/rubrik-rolls-out-industrys-first-semantic-ai-governance-engine](https://www.rubrik.com/company/newsroom/press-releases/26/rubrik-rolls-out-industrys-first-semantic-ai-governance-engine)
- Source: [https://www.techzine.eu/blogs/security/140259/rubrik-sage-using-ai-to-govern-agentic-workforces/](https://www.techzine.eu/blogs/security/140259/rubrik-sage-using-ai-to-govern-agentic-workforces/)
- Source: [https://securityboulevard.com/2026/03/rubrik-launches-sage-to-govern-ai-agents-in-real-time/](https://securityboulevard.com/2026/03/rubrik-launches-sage-to-govern-ai-agents-in-real-time/)

**Entity 3: SAGE Publishing**
- Major academic publisher (SAGE Publications). Not sector-relevant, but has long-held class 41 (education/publishing) and class 42 marks in multiple jurisdictions. Adds to trademark crowd even if not a direct competitor.

### 2.2 Conflict assessment

**Substantial trademark and branding conflict. High risk.**

The critical collision is dual:

- **Sage Group** is a public company with a live MCP server product and an AI developer platform that is positioning itself as infrastructure for AI agent builders. The vocabulary overlap with SAG's surface (MCP, event log, agent governance, developer platform) is not accidental — it reflects the same substrate problem. A "SAGE Protocol" in 2026 would be immediately confused with Sage Intacct's AI Gateway by any developer who has seen either announcement.

- **Rubrik SAGE** is a directly competing acronym in AI agent infrastructure, announced 90 days ago. Rubrik has resources to defend it. The product's technical description (real-time agent governance, audit, semantic policy) maps almost point-for-point to SAG's audit, gate, and event-schema roles.

These are not metaphorical conflicts. They are same-sector, same-technical-vocabulary, same-developer-audience conflicts that would generate market confusion, make search and discovery difficult, and expose ILPO or EUIPO trademark applications to opposition.

**"SAGE Protocol" or "SAGE Substrate" as qualifiers do not resolve this.** Sage Group is already calling their product an "AI Gateway" and a "developer platform" — the qualifiers converge, not diverge.

### 2.3 Recommendation

**High conflict risk — recommend pivot.** Do not use SAGE or any "SAGE + qualifier" construction.

---

## §3 — Overall Recommendation + Alternative

### Winner: Declarum

- No sector occupancy found.
- Latin root fits the protocol's semantics (to declare, to make explicit).
- Orthographically distinctive — no close-enough tech competitor found on any search surface.
- Action: verify OEPM/EUIPO manually (15 min), then file ILPO class 42.

### Alternative if Declarum is ruled out: Factum

If the OEPM/EUIPO manual check surfaces an unexpected conflict for Declarum, the recommended fallback is **Factum**.

- Latin root: *factum* (a thing done, a fact-record). Directly expresses SAG's core value: it records facts, not interpretations — the load-bearing architectural distinction from the methodology paper.
- Sector occupancy: "Factum" has some legal technology use (Factum Inc. is a legal-document automation company in Canada, [https://factum.ca](https://factum.ca)), but no presence in developer tooling, AI infrastructure, or observability substrates was found in a spot check.
- Qualifier construction: "Factum Protocol" or "Factum Substrate" works idiomatically and is orthographically clean.
- Caveat: do a full sector search on Factum before committing — this entry is a spot-check recommendation, not a fully verified clear.

---

## Sources

- [Sage expands developer platform with new AI tools — Sage press release (April 2026)](https://www.sage.com/en-us/news/press-releases/2026/04/sage-expands-developer-platform-with-new-ai-tools-and-commercial-models/)
- [Sage Intacct AI Gateway — MCP Server and AI Integration product page](https://www.sage.com/en-us/sage-business-cloud/intacct/product-capabilities/platform/ai-gateway/)
- [Sage Launches AI Developer Solutions (November 2025) — CPA Practice Advisor](https://www.cpapracticeadvisor.com/2025/11/05/sage-launches-ai-developer-solutions-next-stage-in-sages-platform-journey/172363/)
- [Sage deepens collaboration with AWS to fast-track agentic AI — Amazon press center (April 2026)](https://press.aboutamazon.com/aws/2026/4/sage-deepens-collaboration-with-aws-to-fast-track-agentic-ai-for-small-and-mid-sized-businesses)
- [Sage Intacct adds AI Gateway — comparethecloud.net (May 2026)](https://www.comparethecloud.net/news/sage-intacct-adds-ai-gateway-3-way-ap-matching-and-saas-analytics-overhaul-in-may-2026-release)
- [Rubrik Rolls Out Industry's First Semantic AI Governance Engine — Rubrik press release (March 2026)](https://www.rubrik.com/company/newsroom/press-releases/26/rubrik-rolls-out-industrys-first-semantic-ai-governance-engine)
- [Rubrik SAGE: Semantic Agent Control That Scales for the Enterprise — Rubrik blog](https://www.rubrik.com/blog/company/26/3/rubrik-sage-semantic-agent-control-that-scales-for-the-enterprise)
- [Rubrik SAGE enables semantic governance for enterprise AI agents — Help Net Security (March 2026)](https://www.helpnetsecurity.com/2026/03/23/rubrik-semantic-ai-governance-engine-sage/)
- [Rubrik Launches SAGE to Govern AI Agents in Real Time — Security Boulevard](https://securityboulevard.com/2026/03/rubrik-launches-sage-to-govern-ai-agents-in-real-time/)
- [Rubrik turns platform into AI agent, ships Agent Cloud for Claude — SiliconANGLE (June 2026)](https://siliconangle.com/2026/06/09/rubrik-brings-agent-cloud-claude-launches-rubrik-ai-automate-recovery/)
- [Rubrik SAGE: using AI to govern agentic workforces — Techzine Global](https://www.techzine.eu/blogs/security/140259/rubrik-sage-using-ai-to-govern-agentic-workforces/)
- [Spanish Patent and Trademark Office (OEPM)](https://www.oepm.es/en/)
- [EUIPO eSearch plus — trademark database](https://euipo.europa.eu/eSearch/)
- [Declarando — Spanish tax software (phonetic neighbor, unrelated sector)](https://declarando.es/)
- [DeclaraYa — Spanish accounting advisory (phonetic neighbor, unrelated sector)](https://declaraya.es/)
