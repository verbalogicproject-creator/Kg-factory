<!-- last-verified: 2026-06-18 -->
> Parent: [docs/research/](.) · Companion: [sag-strategy-monetization-ip-2026-06-18.md](sag-strategy-monetization-ip-2026-06-18.md) · Related: [sag-pain-point-validation-2026-06-18.md](sag-pain-point-validation-2026-06-18.md)

# SAG — Israel Innovation Authority Funding Eligibility & Strategy (June 2026)

```yaml
ai_card:
  id: sag-iia-funding-strategy.2026-06-18
  kind: strategy-research
  status: live
  scope: Israel Innovation Authority programs · eligibility · application requirements · realistic path
  jurisdiction: Israel
  constraints:
    - Solo developer, unincorporated as of research date
    - Consumer toolkit not yet extracted (Hedge 1 from how-to-address-weaknesses.md)
    - No external adoption yet (§4 of how-to-address-weaknesses.md)
    - Three production-deployed Verbalogix sites as prior commercial evidence
  research_date: 2026-06-18
  research_method: 9 targeted web searches + 5 page fetches; all load-bearing claims cited to source
  verification_flag: |
    Israeli regulatory frameworks change. Claims in §1-§3 are grounded in
    publicly available 2025-2026 program pages and practitioner guides. Where
    data is from 2024 or earlier, this is flagged explicitly. Verify all
    structural requirements (grant amounts, royalty rates, eligibility caps)
    directly with the IIA before relying on them for an application decision.
```

---

## Executive Summary

SAG is positioned for IIA funding — but which program and in what order depends on one structural decision Eyal needs to make in the next 30 days.

**The single most important finding:** Tnufa (the IIA's ideation/pre-seed program) explicitly allows individual entrepreneurs to apply *without incorporating a company first*. This is the only IIA program with that property. All other programs — R&D Fund, Startup Fund, Technological Incubators — require an incorporated Israeli company as a threshold prerequisite.

**The honest eligibility picture:** Eyal can apply for Tnufa today as an individual. He cannot apply for any other IIA program without first incorporating a Private Limited Company (Ltd.) in Israel. Incorporation takes 1-3 business days and costs approximately NIS 2,500. It is not a real barrier.

**SAG's fit with IIA priorities:** The IIA is actively prioritizing AI infrastructure, developer tooling, and "AI enabler" plays as of its 2026 National AI Strategy. A substrate primitive that directly addresses 10 of the top-20 documented AI-coding-tool pain points maps cleanly onto what the IIA calls "AI enablers" — the layer that makes other AI applications more efficient and reliable. This is not a forced alignment; it is a genuine match.

**The realistic path:** Apply for Tnufa as an individual immediately (no incorporation needed). Use the 12-month Tnufa period and ~NIS 200K to fund the Session 2 consumer-toolkit extraction and the sibling-project dogfood. Incorporate during Tnufa. Apply for Startup Fund Pre-Seed during month 9-10 of Tnufa (before first commercial revenue). This is the standard two-stage IIA path; Tnufa is explicitly designed as a runway to Startup Fund.

**The gap that matters most for IIA applications:** No external adoption yet (see §5). The IIA does not require external customers to approve Tnufa. It requires demonstrated technological innovation, implementation challenges, and applicant capability. SAG's evidence stack — methodology paper, pain-point validation with direct substrate query, three production-deployed Verbalogix sites, 14+ months of traceable architectural evolution in git — is unusually strong for a Tnufa applicant. The external-adoption gap matters more for Startup Fund (Pre-Seed onward); by that stage, Session 2's sibling-project dogfood should provide partial evidence.

**Realistic chance of Tnufa success:** Moderate-to-good. The published approval rate is 26% (approximately 100 awards per year from ~385 applicants). SAG's technical depth and documented evidence base put it in the upper tier of software/AI applicants. The main risk is the "solo founder, no team" weakness and the no-prior-external-adoption gap — both real, both manageable at the Tnufa stage.

---

## §1 — Program Inventory (2026)

### The main IIA program stack

The IIA offers a layered set of programs designed to be traversed sequentially. The programs most relevant to a software/AI developer-tools play are:

**Tnufa (Ideation Incentive Program)**
Designed for the pre-seed / ideation stage. Grant of up to NIS 200,000 (80% of approved budget, up to NIS 250K total budget) over 12 months. The critical differentiator: individual entrepreneurs may apply without incorporating a company. Entrepreneurs are not required to leave their current employment or establish a company as a condition of support. Royalty repayment: 3% of annual revenues once the project reaches commercial sales. No equity dilution. No matching funds required. Approximately 100 awards per year; published approval rate 26%.

**Startup Fund (Pre-Seed / Seed / Round A)**
Three-tier fund for incorporated Israeli startups. Requires private investor matching:
- Pre-Seed: up to NIS 1.5M grant at 60% rate (matching 40% from private investors); prior funding cap NIS 3M
- Seed: up to NIS 5M at 50% rate; prior funding cap NIS 15M
- Round A: up to NIS 15M at 30% rate; prior funding cap NIS 50M
Bonus of +10% grant rate for women, minorities, and companies in Israel's geographic periphery. Incorporation is a hard prerequisite. IIA does 100 funding rounds/year across the three tiers (NIS 500M total). Royalty repayment at 3-5% of revenues.

**R&D Fund (Generic R&D Track)**
For established incorporated Israeli companies conducting ongoing R&D. Covers 20-50% of approved R&D expenditure (no investor-matching requirement, unlike Startup Fund — the company must fund the remaining 50-80% from its own resources). Companies in development zones get +10%. The R&D Fund is for companies with a track record; it is not appropriate for pre-revenue stage work. Royalty repayment required if the funded R&D reaches commercial sales. Multiplied repayment (3-6x) if the technology is transferred outside of Israel.

**Technological Incubators Program**
Approximately 15 geographically distributed incubators across Israel, each licensed by the IIA. Incubators provide combined public-private investment of up to NIS 5M (~USD 1.5M) for the initial stages of a deep-tech venture. The incubator also provides physical workspace, business mentorship, and administrative support. Entry requires acceptance by an IIA-licensed incubator — this is a competitive selection process run by the incubator operator, not directly by the IIA. Most current incubators focus on hardware-intensive deep tech (medical devices, pharma, agri-tech, renewable energy, bioconvergence). Pure software/AI plays can enter incubators but are less prioritized because the capital needs are lower.

**National AI Program (Phase 2, 2025-2027)**
NIS 500M second-phase allocation, primarily directed at R&D infrastructure (national supercomputer via Nebius, Nvidia B200 accelerator access, advanced research institute, academic scholarships). For companies: the primary near-term mechanism is discounted GPU compute access (voucher model for B200 accelerators). Applications require an incorporated Israeli company; selection criteria emphasize disruptiveness of innovation, economic potential, and team execution capability. The GPU allocation is oriented toward companies training large-scale AI models — a SAG developer-tool play does not need this compute, but the program signals the IIA's AI priority direction.

**Bilateral Programs**
BIRD (Israel-US), ISERD/Horizon Europe, Israel-India, Israel-Singapore, Israel-Japan, Israel-Germany funds. All require an incorporated Israeli company paired with an overseas partner company or research institution. Not appropriate at Eyal's current stage; relevant post-Startup Fund if a US or EU partnership develops.

**What category SAG maps to:**
SAG is an "AI enabler" play in IIA taxonomy — specifically, developer-facing infrastructure that makes AI-assisted development workflows more reliable, state-consistent, and auditable. The IIA's 2026 AI National Strategy explicitly identifies "AI enablers" (the tools that make the broader AI ecosystem work) as a funding priority alongside AI-native applications and Physical AI. A substrate primitive for declared-state AI collaboration fits squarely in this category.

The two programs with genuine fit at Eyal's current stage are **Tnufa** (applicable now, no incorporation needed) and **Startup Fund Pre-Seed** (applicable after incorporation, once Session 2 ships and provides the first external-use evidence).

---

## §2 — Eligibility for a Solo Unincorporated Developer

### The structural requirements matrix

| Requirement | Tnufa | Startup Fund | R&D Fund | Incubators |
|---|---|---|---|---|
| Incorporation required? | No | Yes (hard requirement) | Yes (hard requirement) | Yes (via incubator) |
| Minimum team size | No minimum stated | Not explicitly stated; "team with capabilities to execute" is evaluated criterion | Not stated | Varies by incubator |
| Israeli residence | Yes | Yes (primary R&D in Israel) | Yes (R&D in Israel) | Yes |
| Prior funding cap | Max NIS 500K raised previously (for companies); no cap stated for individuals | Pre-Seed: max NIS 3M raised | Not applicable (ongoing companies) | Varies |
| Prior revenue cap | Max NIS 200K/year (for companies applying) | Not stated | Not applicable | Varies |
| No prior IIA support | Required | Not explicitly; Tnufa alumni can apply | Not applicable | Not applicable |
| Matching funds | None required | 40-70% from private investors | 50-80% self-funded | Via incubator mechanism |

**Where Eyal sits today:**

- *Tnufa:* Eligible as an individual. All stated criteria are met: Israeli, individual entrepreneur, innovative technological concept, no prior IIA support (Verbalogix used no IIA grants based on the information provided). The prior-revenue cap of NIS 200K/year applies only to companies applying, not to individuals. The 14+ months of architectural work in git is provable timeline evidence. **Eligible today, no changes required.**

- *Startup Fund:* Not yet eligible because incorporation is required. Once a Private Ltd. company is registered — 1-3 business days, NIS 2,500 fee — eligibility for Pre-Seed applies provided total prior funding has not exceeded NIS 3M. The Verbalogix production sites are not separate entities with funding rounds; they appear to represent Eyal's personal prior work, not corporate funding that would count against the NIS 3M cap. **Eligible within days of deciding to incorporate.**

- *R&D Fund:* Designed for established companies with ongoing R&D operations and existing revenues. Not appropriate for pre-revenue stage. **Not appropriate at this stage.**

- *Incubators:* Most IIA-licensed incubators focus on hardware deep tech; a software/AI developer tool can enter but is less competitively positioned. Incubator entry is a competitive process and requires the incubator to accept the project. **Viable but lower-probability than direct Tnufa/Startup Fund path.**

**The incorporation question explicitly:**

Incorporation is NOT a prerequisite for Tnufa. It IS a prerequisite for every other program. Incorporation of an Israeli Private Limited Company (Ltd.) takes 1-3 business days, costs NIS 2,497 online (as of 2025 — verify current fee), and requires Articles of Association, director and shareholder declarations, and a registered address. For a solo architect who is an Israeli citizen and resident, this is a procedural step, not a substantive barrier. The question is not "should I incorporate to qualify for IIA" but "when does it make sense to incorporate" — and the answer is: incorporate during or shortly after the Tnufa application process, so that the Startup Fund application window is available when Tnufa completes.

**Critical verification note:** The eligibility details above (especially the prior-revenue cap for company applicants and the prior-funding cap for Startup Fund Pre-Seed) were sourced from practitioner guides and IIA program pages as of 2025-2026. These parameters have been revised before (the Tnufa grant was increased from NIS 100K to NIS 200K). Verify current caps directly with the IIA before filing — the official Hebrew portal at innovationisrael.org.il is the canonical source.

---

## §3 — The Two Specific Programs SAG Should Target

### Program 1: Tnufa (Ideation Incentive Program) — Apply first, now

**What it is:** The IIA's ideation-to-prototype stage grant. Explicitly designed for entrepreneurs who have a validated technical concept but have not yet built an extractable, distributable product. This is SAG's current state: the substrate is proven at three scopes, the methodology is documented, but the extractable consumer toolkit (Session 2) is not yet shipped.

**Eligibility at current state:** Full eligibility as an individual. No incorporation required. No matching funds required.

**Grant amount:** Up to NIS 200,000 (USD ~52,000 at current exchange rates) at 80% grant rate. The remaining 20% must come from the applicant's own funds or from sub-contractors/consultants paid from the budget.

**What the funds can be used for (explicitly):** Building an initial prototype; intellectual property protection (patent filing, trademark registration); market research; drafting a business plan; initial business development; sub-contractors and consultants. Explicitly NOT for: salaries, overhead.

**What this means for SAG:** The Tnufa grant can fund: (a) trademark registration for the renamed substrate (Session 3 output) — attorney + IIA/USPTO fees; (b) patent attorney evaluation and provisional filing if the architecture warrants it; (c) sub-contractor work on the Session 2 consumer toolkit (MCP server, skill, plugin); (d) market research on enterprise AI-tooling buyers. It cannot directly pay Eyal's own labor. This is a real constraint but manageable: the 20% self-contribution (~NIS 50K) is the architect's time.

**Royalty terms:** 3% of annual revenues from the funded project, once commercialized, until the grant is repaid. No equity, no dilution.

**Application timeline:** Applications are accepted on a rolling basis (no fixed deadline). Review and approval takes approximately 2-4 months. Eyal should allow 3 months from application to first disbursement.

**Success rate:** 26% published approval rate (approximately 100 awards per year). This is not a lottery — the selection criteria are evaluable, and a strong application in a priority-sector (AI/software) with documented evidence puts an applicant in the upper quartile.

**What a winning Tnufa application needs to include (based on program evaluation criteria):**
1. Project description: what the substrate is, what it does, why it is technically novel
2. Team information: founder credentials, relevant experience, capability to execute
3. Business plan: target market, commercial hypothesis, how the prototype will be used
4. Project budget: breakdown of the NIS 250K total budget across the permissible categories (prototype, IP, market research, consultants)
5. Evaluation criteria the committee uses: (a) technological innovation and uniqueness, (b) implementation challenges, (c) applicant capabilities, (d) project feasibility, (e) economic growth potential, (f) contribution to the Israeli economy

**How SAG's evidence maps:** Item (a) — strong; SAG is architecturally novel, documented in a methodology paper and three live demonstrations. Item (b) — strong; the pain-point validation explicitly documents the implementation challenges each primitive addresses. Item (c) — strong; top-of-class engineering training plus 14+ months of traceable git history at three scopes. Item (d) — strong; the substrate is already running in kg-factory and three Verbalogix production deployments demonstrate execution. Item (e) — moderate; developer tools market is large but SAG lacks traction data. Item (f) — needs explicit framing; the application should connect SAG to Israel's AI strategy ("AI enabler for the global developer community").

**Weakness:** No third-party validation. The committee will ask: who else has reviewed this technology? The methodology paper's single-architect caveat (see §4 of `how-to-address-weaknesses.md`) is the honest answer. Mitigate by: (a) getting at least one technical peer review of the methodology paper before applying, (b) citing the third-party source validation in the pain-point document (GitHub issues, trade press, Claude Code issues tracker), and (c) framing the Tnufa itself as the vehicle to generate the first external validation.

---

### Program 2: Startup Fund — Pre-Seed (Target after Tnufa, ~month 10-12)

**What it is:** The IIA co-invests alongside a private investor in the startup's Pre-Seed round. The IIA matches private investment at 60% (IIA) / 40% (private), up to NIS 1.5M total investment. No prior funding above NIS 3M.

**Eligibility:** Requires incorporation. Requires a private investor who is co-investing in the round. The IIA does not simply grant money; it participates in a round that also has private capital.

**Grant amount:** IIA provides 60% of the round, up to NIS 900K on a NIS 1.5M round. Private investor provides the remaining 40% (NIS 600K).

**Royalty terms:** 3-5% of revenues until repaid. No equity to the IIA.

**Matching requirement — the critical constraint:** Startup Fund requires that a private investor has already committed to co-invest. This is the hardest requirement for a solo architect with no external adoption yet. Eyal cannot apply to Startup Fund without first securing a private investor (angel, seed fund, or incubator) willing to participate in the round. This is not a bureaucratic hurdle — it is the IIA's way of requiring market validation (an investor's commitment) before deploying public funds.

**What changes by the time Startup Fund is applicable (month 10-12 of Tnufa):**
- Session 2 consumer toolkit shipped and MCP server on marketplace
- Sibling-project dogfood completed (first external-project evidence)
- Possible early MCP server revenue or consulting revenue
- Public blog post / HN Show HN published (external signal)
- Possible conversations with seed investors based on technical credibility

**Timeline for application:** Startup Fund applications are rolling. Apply when both (a) incorporation is done and (b) a private co-investor is committed. Targeting month 10-12 of Tnufa means applying approximately 18-24 months from now, conditioned on investor commitment.

**Realistic probability:** Cannot be assessed now — it is contingent on whether a private investor commits. The IIA co-investment is not the bottleneck; finding the investor is.

---

### Program 3 (Conditional): National AI Program — Compute Vouchers

**What it is:** As part of the Phase 2 AI Program, the IIA is distributing discounted GPU compute (Nvidia B200 accelerators via Nebius) to Israeli companies. A voucher model allows companies to apply for access without paying full market rates.

**Fit for SAG:** Marginal. SAG is a substrate primitive, not a model-training play. The B200 accelerator program is oriented toward companies training or fine-tuning large AI models. SAG's compute needs are minimal (SQLite + Python backend; the architecture is explicitly designed to run on Android/Termux). **Do not prioritize this track.**

**Why it's listed:** The AI Program signals IIA commitment to the AI-tooling ecosystem. When applying to Tnufa, explicitly connecting SAG to the national AI strategy goals (AI enabler, developer efficiency, enterprise AI reliability) is the right framing — even if the compute voucher track itself is not the target.

---

### Program 4 (Future reference): Bilateral Programs

**BIRD (Israel-US Binational R&D Foundation):** Co-funds joint R&D projects between Israeli and US companies. Grants up to $1M (50/50 split). Requires a US partner company with parallel commercial development interests. Relevant if a US-based AI company (Anthropic, Cursor, Cognition) is interested in integrating SAG. Not actionable now; actionable post-Startup Fund if a US partnership develops.

---

## §4 — Application Requirements and SAG's Evidence Map

### What a Tnufa application concretely requires

Based on the program description and practitioner documentation, the application includes:

**1. Project description**
- Technical description of the innovation
- Why it is technologically novel (not incremental improvement on existing tools)
- What the implementation challenges are
- What the prototype/proof-of-concept will look like at end of the 12-month period

*SAG's mapping:* The methodology paper (PART 2 of `docs/methodology/sag-substrate-methodology.md`) is close to the required technical description — it explains the substrate primitive, cites primary sources, names three live demonstrations. It needs to be rephrased for a non-specialist IIA evaluator and condensed to 2-3 pages. The pain-point validation survey is the "why it is novel" section: 10/20 directly-solved pain points in a documented developer-tool pain landscape, verified against running code. This is unusually strong technical evidence.

**2. Team information**
- Founder CV / background
- Relevant technical and business experience
- Capability to execute the proposed project

*SAG's mapping:* Top-of-class engineering training (national school for practical engineers) is the foundation. Three production deployments across unrelated domains (football, voice OS, jewelry) under the Verbalogix brand demonstrate execution capability outside a classroom. The git history of kg-factory, Football-AI, and the hive-mind substrate traces 14+ months of continuous architectural work — this is a developer CV in code. The weakness is no co-founder and no business background (no sales, no revenue, no external clients for SAG specifically). Address this in the application by framing the Tnufa period as the time to build the first external evidence and consult with a business advisor.

**3. Business plan**
- Target market and customer
- Commercial hypothesis: how this becomes a product that generates revenue
- Initial go-to-market approach

*SAG's mapping:* The prior strategy report (`sag-strategy-monetization-ip-2026-06-18.md`) covers this: open-core SaaS targeting Claude Code users + enterprise AI development teams, MCP server marketplace distribution, consulting bridge revenue, 3-year ARR projection. The business plan section of the Tnufa application should draw on this directly. The market framing should cite the Israeli connection explicitly: Israel has 1,500+ deep-tech companies (per IIA 2025 report) that increasingly use AI coding tools — SAG is a substrate those companies' development teams would use. Israeli developer community as a reference market is a strong IIA-eligible framing.

**4. Project budget**
- Breakdown across permissible categories (prototype development, IP protection, market research, sub-contractors, consultants)
- Cannot include personal salary or overhead

*SAG's mapping:* Permissible budget items that directly serve SAG's roadmap:
- Sub-contractor: developer time for MCP server packaging (Session 2 consumer toolkit), estimated NIS 40-60K
- IP protection: trademark filing (Israeli + US), estimated NIS 5-10K; patent attorney consultation, estimated NIS 5-15K
- Market research: developer survey on SAG pain-point validation replication (option 1 from `how-to-address-weaknesses.md` §3), estimated NIS 10-20K
- Consultants: business advisor for Startup Fund preparation, estimated NIS 20-30K
- Total: approximately NIS 80-135K of directly mappable budget items within the NIS 200K grant ceiling

**5. What the application does NOT need (at Tnufa stage):**
- External customers or adoption evidence (not required)
- Co-founder or team members (individuals can apply)
- Prior patents or registered IP (not required, though the application benefits from discussing IP strategy)
- Investor commitments (not required; this is the Startup Fund requirement)
- Financial statements (the applicant is an individual, not an operating company)

### What changes for Startup Fund Pre-Seed

The Startup Fund application requires everything in Tnufa plus:
- Proof of incorporation (Israeli Ltd.)
- Evidence of a private co-investor committed to the round
- Financial projections at the company level (revenue, burn rate, milestones)
- Demonstrable traction (users, downloads, letters of intent, MCP server adoption data)

By the time Startup Fund becomes applicable (assuming Tnufa is approved and executed), SAG should have: the extracted consumer toolkit shipped, at least initial MCP marketplace adoption data, and the sibling-project dogfood demonstrating the substrate outside kg-factory. That evidence base is the minimum viable traction for a Pre-Seed round. It is thin by venture standards but real.

---

## §5 — Realistic Chance of Success and Next 60-90 Days

### Eligibility verdict

- **Tnufa:** Eligible today as an individual. No blocking structural barriers.
- **Startup Fund Pre-Seed:** Eligible within days of incorporating. Blocked on investor commitment, not IIA criteria.
- **R&D Fund:** Not appropriate at this stage (pre-revenue, no company).
- **Incubators:** Viable but less targeted than the direct Tnufa → Startup Fund path.

### Application strength assessment

**Where SAG is strong (relative to a typical Tnufa applicant):**
- Unusual technical depth: three-scope cross-domain validation at three orders of magnitude, all in working code, all traceable in git
- Evidence base is self-verifying: the pain-point validation ran a direct substrate query to audit its own claims — this is a scientific discipline most Tnufa applications at the ideation stage cannot demonstrate
- Prior execution evidence: three Verbalogix.com production deployments across unrelated domains prove the architect can build and ship, not just design
- Israeli context: the Verbalogix deployments are Israeli-built products; the methodology paper and substrate code were built on Israeli infrastructure (Termux on Android); the connection to Israel's AI development community is genuine
- National AI strategy alignment: SAG as an "AI enabler" for the developer ecosystem is explicitly on-signal for the IIA's stated 2026 priorities

**Where SAG is weak (these need to be addressed honestly in the application):**
- **No external adoption yet.** Nobody outside the architect has installed the substrate. This is the most significant weakness for any IIA evaluation. At Tnufa stage, it is not a disqualifier — Tnufa funds work *before* external validation. But the application needs to frame this honestly: the Tnufa period is the path to first external evidence.
- **Solo founder, no team.** The IIA evaluates "applicant capabilities" including business capabilities. A single technical founder with no business co-founder or advisor is weaker on this criterion. Mitigate by: identifying and crediting a named business advisor in the application; being specific about what business development activity the grant will fund.
- **No revenue from SAG specifically.** The Verbalogix sites generate revenue (assumed; three live production sites), but that revenue is from the carrier (domain-specific products), not the cargo (the SAG substrate). The IIA distinguishes between prior commercial experience (positive signal) and current product revenue (neutral at Tnufa stage).
- **Consumer toolkit not shipped.** The grant narrative is "prototype is not yet complete" — which is precisely what Tnufa funds. Frame it that way: the substrate primitives are proven at three scopes; the distributable product (consumer toolkit + MCP server) is the prototype Tnufa will fund.

### Realistic probability of Tnufa success

Without per-sector breakdown data (which the IIA does not publish), the best estimate is the published aggregate rate: 26% of applications receive funding. Conditional on a well-prepared application in a priority sector (AI/software, explicitly noted in EKW practitioner guide as "suitable for the NIS 200K level"), the effective rate is probably higher. The 100 annual awards are not evenly distributed — quality of application matters significantly.

A rough assessment of SAG's position in the distribution: the technical depth and documented evidence base are top-quartile for a Tnufa applicant. The solo-founder + no-external-adoption weaknesses put it below the top 10%. A realistic range is 35-50% probability of Tnufa approval, conditioned on a well-constructed application. This is a judgment estimate, not a measured rate — treat it as directionally useful, not precise.

**IIA does not publish per-program success rates beyond the aggregate Tnufa figure of 26%.** For Startup Fund and other programs, no published approval rates were found. Do not rely on extrapolated figures.

### Concrete next 60-90 days to maximize success

**Days 1-7 (before the Tnufa application):**
1. *Incorporate an Israeli Private Ltd. company.* Cost NIS 2,500, 1-3 days. This is not required for Tnufa but doing it now means the Startup Fund window opens immediately after Tnufa. The company need not have any activity — it exists on paper to satisfy future IIA prerequisites.
2. *Get one technical peer review of the methodology paper (PART 2).* The IIA application benefits from at least one named external technical reviewer who has read the substrate architecture and can attest that the approach is technically novel. This does not need to be a formal academic review; it can be a senior engineer from the Israeli developer community who reads the paper and writes a brief technical endorsement.
3. *Draft the Tnufa application in Hebrew.* The IIA's primary application portal is Hebrew. The application consists of the project description, team info, business plan, and budget as described in §4. The content exists in the methodology paper and strategy report; it needs to be translated and reformatted.

**Days 8-30 (submit and follow-up):**
4. *Submit the Tnufa application.* Rolling deadline; submit as soon as the materials are ready.
5. *Publish the "what SAG solves" technical post.* This is both marketing and evidence-building (see strategy report §5, Step 3). If the post generates any external engagement before the IIA review is complete, it can be cited as external validation in a follow-up communication.
6. *Add FSL-2.0 license to the substrate files.* As recommended in the strategy report. This demonstrates IP management discipline — an IIA evaluator seeing a licensed, versioned codebase reads more professional than an unlicensed private repo.

**Days 30-60 (while waiting for Tnufa decision):**
7. *Begin Session 2 regardless of IIA status.* The consumer-toolkit extraction is the work that closes Hedge 1 from `how-to-address-weaknesses.md`. It is the right next step whether or not Tnufa is approved. If Tnufa approves, the grant funds the sub-contractor and IP costs. If it doesn't, the work proceeds on Eyal's own time.
8. *Identify a Startup Fund pathway.* Start conversations with one or two Israeli angel investors or seed funds who fund AI developer tools. This is not a fundraising pitch yet — it is a technical conversation. The goal is to have a named investor who has seen the technology and is interested, so that when Startup Fund Pre-Seed becomes the next application, the co-investor requirement is close to satisfied.

**Days 60-90:**
9. *Assess Tnufa approval status and adjust.* If approved: execute the 12-month Tnufa plan (Session 2 + trademark + market research + business advisor). If not approved: treat the rejection feedback (if provided) as the IIA's technical audit; revise and reapply, or proceed directly to Startup Fund once an investor commitment is secured.
10. *Trademark application.* File the Israeli trademark application for the renamed substrate (Session 3 output) as soon as the name is chosen and cleared. ILS 800-1,200 in official fees.

### Should Eyal incorporate, and what kind of entity?

Yes, in parallel with or immediately following the Tnufa application. The entity is a **Private Company Limited by Shares (Chevra Bet / חברה בע"מ)** — the standard Israeli startup vehicle. This is the entity type that qualifies for Startup Fund, R&D Fund, preferred enterprise tax rates, and all future IIA programs. It is also the entity type that can hold the FSL-licensed substrate as an IP asset. Cost: NIS 2,500. Time: 1-3 business days. No minimum capital requirement. One shareholder and one director is the minimum — Eyal is both.

The company should own the substrate IP (via IP assignment agreement from Eyal personally to the company, a short legal document an Israeli attorney can prepare for a few hundred USD). This IP ownership transfer is what makes future grant applications, licensing, and investor conversations cleaner.

---

## §6 — Honest Bounds and Verification Recommendations

### What is well-established and unlikely to have changed

1. **Tnufa allows individual applicants without incorporation.** This has been the program's design since inception (2018) and is confirmed by multiple 2025-2026 sources. Verify one more time at the IIA portal before submitting, but this is a durable structural feature.
2. **All programs beyond Tnufa require an incorporated Israeli company.** This is a structural property of Israeli R&D law, not a program policy that changes frequently.
3. **Royalty repayment (not equity dilution) is the IIA repayment model.** Confirmed by multiple sources across programs. 3-5% of revenues until repaid.
4. **Tnufa approval rate is approximately 26%, ~100 awards/year.** Published in the IIA's own report data.

### What may have changed and must be verified directly with the IIA

1. **Grant amounts and budget caps.** The Tnufa grant was raised from NIS 100K to NIS 200K (with NIS 250K total budget) at some point before 2025. This could be raised again. Current caps: verify at innovationisrael.org.il.
2. **Eligibility caps for company applicants.** The NIS 200K/year revenue cap and NIS 500K prior-funding cap for companies applying to Tnufa are sourced from one practitioner guide (outstand.pro); they are credible but not confirmed against the current IIA Hebrew portal. Verify before filing.
3. **Startup Fund Pre-Seed cap at NIS 3M prior funding.** Sourced from 2025 practitioner data; verify current figure directly.
4. **Whether IIA now accepts online applications in English.** Historically, the primary portal is Hebrew. If English applications are accepted for any program, this changes the accessibility for an English-writing architect.
5. **AI-specific track existence.** As of June 2026, the National AI Program is primarily a compute-infrastructure play (supercomputer, GPU vouchers), not a grant program open to individual AI developer-tool founders. This could change as the National AI Directorate (approved May 17, 2026) launches new programs. Monitor aiisrael.org.il and innovationisrael.org.il for call-for-proposal announcements.

### The single-architect / no-external-adoption gap and IIA funding

The `how-to-address-weaknesses.md` §4 names this as the load-bearing open question for external claims. For IIA purposes, the specific impact is:

- **At Tnufa stage:** The IIA funds work *before* external validation. The absence of external adopters is expected and not a disqualifier. The committee is evaluating the *potential* — the substrate's architecture, the founder's capability, and the commercial hypothesis. SAG's architecture and the founder's capability are strong. The commercial hypothesis is coherent. The Tnufa stage is exactly the right funding mechanism for closing this gap.
- **At Startup Fund stage:** The IIA requires a co-investing private investor. That investor will ask the external-adoption question. By Startup Fund time (targeting 12+ months from now), at minimum the consumer toolkit should be shipped and some external-project evidence should exist. That changes the answer from "nobody has used it" to "we have N users of the MCP server and one documented external project deployment."

### The recommendation about professional help

Preparing a Tnufa application in Hebrew, framing the technical narrative for an IIA committee, and navigating the portal is a standard service offered by Israeli technology consultants (Targo Consulting, MAOF, and others work specifically on IIA grants). Fee ranges for Tnufa application assistance run approximately NIS 5,000-15,000. This expense is:
- Permissible within the Tnufa budget (sub-contractors/consultants category)
- Potentially worth it for the application quality improvement on the "business plan" and "economic contribution to Israel" sections where a technical founder without business-writing experience is weakest

The technical sections (substrate description, implementation challenges, applicant capabilities) Eyal can write better than any consultant. The business/commercial sections benefit from professional help. The Hebrew translation requires it unless Eyal writes Hebrew fluently for formal contexts.

---

## Sources

### §1 — Program inventory

- [IIA Programs index — English Innovation Site](https://innovationisrael.org.il/en/programs/)
- [Ideation (Tnufa) Incentive Program — IIA official page](https://innovationisrael.org.il/en/programs/ideation-tnufa-incentive-program/)
- [Startup Fund — IIA official page](https://innovationisrael.org.il/en/programs/startup-fund/)
- [Israel Startup Funding 2026 — Pertama Partners](https://www.pertamapartners.com/funding/israel-startup-funding-guide-2026)
- [What government grants are available for Israeli startups — ERB](https://www.erb.co.il/en/what-government-grants-and-innovation-incentives-are-available-for-israeli-startups-e-g-from-the-israel-innovation-authority/)
- [Israel's 2026 National AI Strategy — VC Cafe](https://www.vccafe.com/2026/05/07/israels-ai-2026-strategy/)
- [Israel Launches Second Phase of National AI Program — IIA press release](https://innovationisrael.org.il/en/press_release/second-phase-ai-program/)
- [National Program for Artificial Intelligence — IIA PDF](https://innovationisrael.org.il/wp-content/uploads/2025/05/AI-National-Program-en-14.5.25.pdf)
- [Israel Innovation Authority — Wikipedia](https://en.wikipedia.org/wiki/Israel_Innovation_Authority)
- [IIA Programs — Mor Research Applications](https://mor-research.com/iia-programs/)

### §2 — Eligibility

- [What To Know About Submitting Tnufa Grant Application — outstand.pro](https://outstand.pro/tnufa-program-startup-fund-iia/)
- [The "Tnufa" (Momentum) Route at IIA — EKW Law Firm](https://ekw.co.il/en/the-tnufa-momentum-route-at-the-israel-innovation-authority-a-growth-engine-for-entrepreneurs-and-startups-at-the-beginning-of-their-careers/)
- [R&D Fund — IIA official page](https://innovationisrael.org.il/en/programs/rd-fund/)
- [Startup Fund — IIA official page](https://innovationisrael.org.il/en/programs/startup-fund/)
- [Israel Innovation Authority — IDEATION Incentive Program (OECD STIP)](https://stip.oecd.org/stip/interactive-dashboards/policy-initiatives/2023/data/policyInitiatives/5301)

### §3 — Programs targeted

- [Ideation (Tnufa) Incentive Program — IIA official page](https://innovationisrael.org.il/en/programs/ideation-tnufa-incentive-program/)
- [Tnufa — Targo Consulting](https://targo-consulting.com/financing-solutions/grants-for-technological-projects/)
- [Israel Innovation Authority Grants — IIA annual report](https://innovationisrael.org.il/en/report/israel-innovation-authority-grants/)
- [IIA Fast-Track Funding Program — IVC Online](https://www.ivc-online.com/Google-Card?id=A28443EE-39E0-EE11-B813-00505695CD29)

### §4 — Application requirements

- [The "Tnufa" (Momentum) Route — EKW](https://ekw.co.il/en/the-tnufa-momentum-route-at-the-israel-innovation-authority-a-growth-engine-for-entrepreneurs-and-startups-at-the-beginning-of-their-careers/)
- [What To Know About Submitting Tnufa — outstand.pro](https://outstand.pro/tnufa-program-startup-fund-iia/)
- [Israel Startup Funding 2026 — Pertama Partners](https://www.pertamapartners.com/funding/israel-startup-funding-guide-2026)

### §5 — Realistic chances and next steps

- [How to Start a Business in Israel 2026 — Startup Nation Central](https://startupnationcentral.org/hub/blog/how-to-start-a-business-in-israel/)
- [Register a Company in Israel — formations.co.il](https://www.formations.co.il/post/fullguide)
- [Register a company — Israeli Corporations Authority](https://www.gov.il/en/service/company_registration)
- [How to open a startup in Israel 2025 — Welcome Israel](https://welcome-israel.com/blog/how-to-open-a-startup-in-israel)
- [Israel Innovation Authority 2025 State of High-Tech Report](https://innovationisrael.org.il/en/report/the-state-of-high-tech-2025/)
- [Israeli government approves transformative stimulus package — Science|Business](https://sciencebusiness.net/network-updates/israeli-government-approves-transformative-stimulus-package-boost-high-tech)

---

## Provenance

Written 2026-06-18 by a Claude Sonnet 4.6 session. Context: four prior documents read (SAG methodology paper PART 2, pain-point validation survey, weaknesses audit, IP/monetization strategy). Research: 9 targeted web searches + 5 page fetches across the IIA program surface. All load-bearing claims are cited to a source URL or explicitly flagged as requiring direct IIA verification. The honest-bounds section (§6) applies the pre-publication checklist from `how-to-address-weaknesses.md §5` to this document's own claims.
