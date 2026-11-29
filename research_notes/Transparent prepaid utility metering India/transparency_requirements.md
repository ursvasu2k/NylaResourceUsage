# What "Utmost Transparency" Requires in a Multi-Utility Prepaid Submetering System (Indian Gated Community, 100–1000 flats, 2026)

Research method note: Web search worked, but direct page fetches failed for every host tried (legislation.gov.uk, herc.gov.in, beeindia.gov.in, ofgem.gov.uk, manualmachine.com, inventiva.co.in). Those hosts have to be allowed in the session's network settings before the primary texts can be read. So the findings below rest on search-result extracts of primary documents (BIS, HERC, BEE, EU, Ofgem, gesetze-im-internet) plus secondary summaries. Where only a secondary source was available, I say so. Anything marked "Inference" is my own reasoning or arithmetic, not a sourced fact.

Must-have / nice-to-have / overkill tags appear in the Inferences sections. A consolidated checklist sits under the final question's Inferences.

---

## 1. Data granularity: what the meter and head-end must expose (interval data, EB/DG registers, events, recharge ledger)

### Takeaway
Indian smart and prepaid meters built to IS 15959 (DLMS/COSEM Indian companion) already define standard objects for instantaneous values, block load profile (15/30-min), daily load profile, billing profile and event logs with occurrence/restoration codes. A transparent system's main job is to hand that data to residents unmodified, not to invent new data. Dual-source (EB/DG) apartment prepaid meters such as Elmeasure's keep separate EB and DG energy, but the vendor literature I could reach does not document their register map publicly. Ask for it in the RFP.

### Cited Findings
- IS 15959 Part 2 (smart meter companion specification) groups parameters into instantaneous parameters, block load profile, daily load profile, billing profile, and Indian event reference tables (Tables 5–11). — [BIS document via search extract](https://services.bis.gov.in/tmp/15392_10062024111641_6.pdf); [IS 15959:2011 text](https://law.resource.org/pub/in/bis/S05/is.15959.2011.pdf)
- The block load profile is a profile generic object (interface class 7) at OBIS 1.0.99.1.0.255. Its capture-object list uses the country-specific OBIS 1.0.94.91.4.255. — [BIS Part 3 extract](https://services.bis.gov.in/tmp/1734843378.pdf); [Scribd copy of IS 15959-3](https://www.scribd.com/document/554549420/15959-3)
- The interval (15 vs 30 min) is set by the profile's *capture period* attribute, not by the OBIS code. One forum answer to a user getting 30-min data when 15-min was wanted said to set the capture period on the profile generic object. — [Gurux forum](https://www.gurux.fi/node/33583) (user forum, not the standard)
- Per the Part 3 extract, the load-profile timestamp is at the *end* of the capture period, so the first entry is 00:15 or 00:30. — [BIS Part 3 extract](https://services.bis.gov.in/tmp/1734843378.pdf)
- A 2023 BIS draft amendment adds push services. The block load profile is "periodically notified by smart meter to HES" (head-end system), and a daily load profile push sends the last day's entry. — [BIS draft amendment](https://services.bis.gov.in/tmp/15392_10062024111641_6.pdf)
- In the Indian event tables, odd event codes mean occurrence and even codes mean restoration. Some parameters store the identifier of the most recent event. — [BIS draft amendment extract](https://services.bis.gov.in/tmp/15392_10062024111641_6.pdf)
- Block energy registers (e.g., kVArh quadrant registers) are "meant for billing purpose" and logged at midnight (00 h). — [BIS Part 3 extract](https://services.bis.gov.in/tmp/1734843378.pdf)
- The CEA smart meter technical specification lists prepayment meters under IS 15884 (AC direct-connected static prepayment meters, Class 1 and 2). It cites IS 15959 Parts 1 and 2 for load survey, tamper/event recording and TOU registers. — [CEA Smart Meter Tech Spec, Feb 2020](https://cea.nic.in/old/reports/others/god/dpt/Tech.%20Specification%20of%20Smart%20Meters-%201-Ph%20and%203%20Ph%20-%20Feb%202020.pdf)
- Elmeasure describes ELNet PPS as software that lets customers recharge meters 24x7 through a payment gateway. The app is described as a "Pre-paid service app for recharging Meter which is connected to both Grid and DG supply". — [App Store: ElNetPPS v3.0](https://apps.apple.com/us/app/id1538909940); [App Store: ElNet PPS](https://apps.apple.com/cn/app/elnet-pps/id1254835471)
- From search extracts of Elmeasure's PE5120/PE5121 prepaid meter manual:
  - Recharges are money-based, with no separate recharge for EB and DG.
  - The meter "deducts usage charges and any fixed charges from account balance each day".
  - An optional feature enables individual phases on DG (R, Y, B, RYB or none).
  - The meter is accuracy Class 1.0 and comes in single and three phase.
  — [manualshive PE5120](https://manualshive.com/en/manual/elmeasure/pe5120/2394250?page=3); [manuals.online PE5120](https://manuals.online/elmeasure/measuring-instrument/pe5120/user-manual/1srgp)
- Green Button (US) lets utilities report interval data at 1-min, 15-min, hourly, daily or monthly resolution, if the meter supports it. It separates "Download My Data" (customer file) from "Connect My Data" (OAuth-authorised API for third parties) and is built on NAESB REQ.21 ESPI. — [Green Button Alliance function blocks](https://greenbuttonalliance.org/function-blocks); [Green Button CMD](https://greenbuttondata.org/cmd.html); [Atom & ESPI](https://www.greenbuttonalliance.org:443/atom-and-espi)

### Inferences
- **Must-have:** expose, per flat and per utility:
  - Cumulative EB kWh and DG kWh registers as read from the meter, with read timestamps. Every deduction must be reproducible from deltas of these registers.
  - Daily snapshot (midnight) register values.
  - Recharge ledger (amount, time, gateway transaction ID, balance before/after).
  - Relay connect/disconnect events with reason (zero balance, overload, manual, schedule).
  - EB↔DG changeover events with timestamps.
  These are the minimum set for reconciling a balance.
- **Must-have (low cost):** 30-min or 15-min interval kWh, split EB/DG, kept at least 13 months so residents can compare with the same month last year (the EU/German norm, Q8). In a 100–1000 flat complex, 15-min × 2 sources × 1000 flats ≈ 70 million rows/year. That is trivially small for a normal database.
- **Nice-to-have:** tamper events (magnet, cover open, neutral disturbance), voltage/current/PF instantaneous values, load-limit trip history. These help disputes but are not needed to check charges.
- **RFP ask:** the vendor must publish the meter's register map, whether IS 15959/DLMS or Modbus. It must also say whether the *meter itself* computes the money deduction (balance held in the meter) or the head-end/cloud does. This decides where the authoritative ledger lives and what an auditor checks.
- Green Button's file-download vs API split is the right pattern to borrow. Start with a CSV/JSON download (must-have). An authenticated API for resident tools is nice-to-have. Full ESPI/Atom XML conformance is overkill for an Indian RWA.

### Gaps
- I could not find Elmeasure's public Modbus/DLMS register map or confirm whether the PE5120-class meters expose 15-min load profile, changeover events or a per-deduction log. The manual's "Common Features" section was not reachable.
- I could not get the exact IS 15959 event-code values (Tables 5–11) or the prepayment-specific objects (credit balance, recharge token, etc.) from search extracts. The full BIS text is needed.
- I found no source on whether IS 15884 prepaid meters in apartments must log changeover events.

---

## 2. Charge transparency: itemised deduction ledger, published tariffs, change history

### Takeaway
The clearest Indian rule is Haryana's. Under HERC's single-point supply framework, a group housing society may not charge residents above the domestic tariff. Backup/CAM charges must not be clubbed with the licensee tariff. HERC has flagged societies for levying non-telescopic tariffs, fixed charges, maintenance and service charges inside electricity bills. EU and UK rules add the bill content and notice requirements: actual-consumption basis, price breakdown, comparisons, complaint routes.

### Cited Findings
- HERC Single Point Supply regulations, Reg. 6.6 as summarised: GHS "will not charge its residents at higher rate than the tariff for Domestic Supply", and residents may complain if overcharged. — [HERC Single Point Supply Regulations (Scribd copy)](https://www.scribd.com/document/851600352/HERC-R20200422); [HERC Order O20190110d](https://herc.gov.in/WriteReadData/Orders/O20190110d.pdf)
- HERC has said CAM/backup supply charges should not be clubbed with the licensee's tariff, i.e., grid and backup/common-area charges are billed separately. — [HERC orders via search](https://herc.gov.in/WriteReadData/Orders/O20201009.pdf)
- A 2020 HERC order noted that societies were levying fixed charges, non-telescopic tariff, maintenance and service charges in consumers' bills, which it flagged as violating the regulations. — [HERC Order 9 Oct 2020](https://herc.gov.in/WriteReadData/Orders/O20201009.pdf)
- The DHBVN commercial instructions compendium (to Dec 2024) says the RWA/developer should use the prescribed billing format to collect electricity supply charges and common-area electricity, including DG/backup charges. — [DHBVN Compendium Dec 2024](https://www.dhbvn.org.in/staticContent/new/Commercial/Compendium_December-2024.pdf)
- A Gurugram news explainer (secondary, unverified) reports:
  - DHBVN circular D-23/2022 introduced a separate Unified Billing System.
  - Only about 15% of 300+ Gurugram single-point societies had switched to it as of the last confirmed figure.
  — [Inventiva](https://www.inventiva.co.in/trends/why-gurugram-apartment-electricity-bills-are-higher-than-the-official-tariff/)
- EU EED Articles 9–11 and Annex VII cover metering and billing of individual consumption. Article 10 covers:
  - billing accuracy based on actual consumption;
  - electronic billing;
  - information provided with the bill.
  Annex VII sets minimum bill content. Article 11(1) says metering/billing info is generally free of charge. Article 11(2) sets conditions for passing submetering/sub-billing costs on to users. — [legislation.gov.uk Art.10](https://www.legislation.gov.uk/eudr/2012/27/article/10); [EU Recommendation 2019/1660](https://eur-lex.europa.eu/eli/reco/2019/1660/oj); [UK EED consultation](https://assets.publishing.service.gov.uk/media/5a7ca50fed915d12ab4bc2f1/consultation_eed_articles.pdf)
- Directive (EU) 2018/2002 added Articles 9a–9c, 10a, 11a and Annex VIIa on billing information for heating, cooling and hot water in multi-apartment buildings. — [legislation.gov.uk Annex VIIa](https://www.legislation.gov.uk/eudr/2012/27/annex/VIIa?view=plain); [EU Recommendation 2019/1660](https://eur-lex.europa.eu/eli/reco/2019/1660/oj)
- Ofgem has regulated GB heat networks (the closest UK analogue to a landlord/operator reselling energy inside a building) since 27 Jan 2026. Its framework covers:
  - standards of conduct;
  - a fair-pricing condition with six principles, including cost-reflective pricing;
  - benchmarking against gas and heat-pump alternatives;
  - transparent billing, with minimum billing requirements for metered networks;
  - complaints handling, and Energy Ombudsman redress registration.
  — [Ofgem blog](https://www.ofgem.gov.uk/blog/heat-networks-regulation-coming); [Ofgem consumer protection guidance PDF](https://www.ofgem.gov.uk/sites/default/files/2026-01/Heat-networks-regulation-consumer-protection-guidance.pdf); [Ashfords summary](https://www.ashfords.co.uk/insights/articles/ofgem-s-2026-heat-network-regulatory-framework-key-requirements-consumer-protections-and-compliance-steps)
- A PNGRB notice flagged city gas firms for applying telescopic pricing to domestic PNG consumers, i.e., the regulator polices the *structure* of residential tariffs, not just the level. — [News Arena](https://newsarenaindia.com/economy/oil-regulator-comes-down-heavily-on-city-gas-firms/50973); [Telangana Today](https://telanganatoday.com/pngrb-orders-city-gas-firms-to-charge-uniform-png-rates-for-households)

### Inferences
- **Must-have:** every balance movement is a ledger line. Each line carries:
  - timestamp;
  - utility (EB / DG / water / gas / common-area / fixed / tax / fee);
  - quantity and unit;
  - register start and end values;
  - rate and tariff version ID;
  - amount, and running balance.
  Plain arithmetic `Σ(lines) = opening balance + recharges − closing balance` must hold. This is "reconcilable to meter registers". It is the core of transparency and cheap to build.
- **Must-have:** a published tariff schedule, versioned with effective-from and effective-to dates. Each version shows:
  - EB rate (with DISCOM tariff order reference and telescopic slabs if the DISCOM has them);
  - DG rate and its derivation (Q3);
  - fixed/daily charges;
  - common-area/loss charges (Q4);
  - GST treatment;
  - payment gateway/convenience fees.
  Old versions stay visible permanently.
- **Must-have, regulatory:** check the state's single-point/bulk supply regulation before designing the tariff. In Haryana, charging above domestic tariff, adding non-telescopic slabs, or embedding maintenance in the electricity charge is a regulatory violation, not just a transparency issue. Other states (UP, Karnataka, Maharashtra, Punjab Supply Code 2024 "single point supply to … group housing") have their own versions. See Gaps.
- **Must-have:** EB and DG/CAM charges shown as separate lines, never blended. This follows HERC's no-clubbing position and lets residents check EB against the DISCOM tariff order directly.
- **Nice-to-have:** a monthly statement PDF summarising the ledger in an EU Annex VII-style layout (consumption, price breakdown, comparison, complaint contacts).

### Gaps
- I could not read the full HERC regulation text (fetch blocked), so the regulation numbers rest on search extracts. Regulation years differ across sources (2013, 2020).
- I did not find equivalent DG-rate or overcharging rules for UP (UPERC), Karnataka (KERC), Maharashtra (MERC) or Telangana. The UPERC search returned no DG-cap rule. Each state needs to be checked.
- I could not get the text of Ofgem's heat-network minimum billing requirements or price-change notice periods.

---

## 3. DG cost-per-unit derivation and monthly DG cost reports

### Takeaway
Transparent DG pricing means publishing actual monthly inputs and dividing by DG-meter kWh. The inputs are litres purchased and consumed, invoice price, lubricants/AMC/repairs, operator wages and any allowed capital recovery. In practice Indian residential DG costs land around ₹25–40/kWh, with fuel at 75–80% of lifetime cost. Part-load running sharply raises cost per unit, so the report must show average loading and kWh/litre.

### Cited Findings
- BEE's DG chapter: specific fuel consumption (SFC) fell from about 220 g/kWh in the 1970s to about 160 g/kWh today. — [BEE Energy Audit Guide Book 3 Ch.9](https://beeindia.gov.in/sites/default/files/3Ch9.pdf)
- BEE's DG star-rating schedule rates gensets on SFC in g/kWh (electrical), shown on the label. Its test procedure covers sets up to 19 kW and includes a site adjustment factor. — [BEE DG Set schedule](https://beeindia.gov.in/sites/default/files/DG%20Set%20schedule.pdf)
- BEE energy-audit material calls underloading "the root cause for fuel guzzling in DG Sets", says short runs raise SFC, and gives a monitoring template reporting litres/kWh against average % loading of derated capacity. — [BEE / slides via search](https://www.slideshare.net/slideshow/dg-set-pawan/11966719)
- Energy audit parameters for DG sets include "specific power generation kWh/litre" and average engine and alternator loading. — [EEC-FNCCI](https://eec-fncci.org/page/efficiency)
- Anecdotal field figures (forum, not authoritative):
  - A 100 kW+ set at about 80% load gives roughly 5 kWh/litre.
  - About 50 kW gives about 2 kWh/litre.
  - Below 50% load gives "only 1–1.5 kWh per litre".
  — [Google Groups green-india](https://groups.google.com/g/green-india/c/yz-UzOOvf3s)
- A study of residential societies in Delhi, Haryana, UP and Rajasthan put DG generation cost at Rs 27–33/unit (January 2017). — [Business Standard / IANS 2017](https://www.business-standard.com/article/news-ians/solar-rooftop-50-cheaper-than-diesel-generator-sets-117011000632_1.html)
- Recent industry sources:
  - About ₹28–35/kWh all-in (lubricants, service, capital), and over ₹40 at poor part load.
  - Powerline: "typically Rs 25–40 per kWh".
  - Fuel is 75–80% of total lifetime cost.
  — [Secured Engineers](https://www.securedengineers.com/insights/dg-running-cost-vs-grid-vs-solar/); [Powerline Aug 2026](https://powerline.net.in/2026/08/06/keeping-the-lights-on-growing-demand-for-fuel-efficient-and-reliable-backup-solutions/); [Powerline 2024](https://powerline.net.in/2024/07/30/cost-benefits-key-factors-driving-diesel-genset-uptake/)
- One search extract reported Delhi retail diesel at Rs 95.20/L in July 2026 vs Rs 87.76/L in July 2025. I could not confirm this against an oil-marketing-company source, and the search tool itself flagged date inconsistencies in that result set. — [Powerline Aug 2026](https://powerline.net.in/2026/08/06/keeping-the-lights-on-growing-demand-for-fuel-efficient-and-reliable-backup-solutions/)
- HERC single-point regulations as summarised:
  - The society must install a meter recording total energy generated by the backup generator, tested and sealed by the distribution licensee.
  - Backup charges may be levied either as an annual charge or based on individual backup consumption, and separate backup meters may be provided.
  — [HERC Single Point Supply Regulations (Scribd)](https://www.scribd.com/document/851600352/HERC-R20200422)
- A Gurgaon RWA forum suggestion: bill a blended rate of (total grid charges + diesel cost) ÷ billable units. This is community practice, not a rule, and it conflicts with HERC's no-clubbing position. — [Gurgaon RWA forum](https://groups.google.com/g/gurgaon-rwa-forum/c/ae_hYsrs_fg)

### Inferences
- **Arithmetic, my calculation:** 160 g/kWh ÷ 840 g/L diesel ≈ 5.25 kWh/L is the engine-optimal ceiling. Apartment DGs mostly run at partial load for short outages, so 2.5–3.5 kWh/L is a plausible real-world band. At ₹88–95/L diesel:

  | kWh/L | Fuel-only cost |
  |---|---|
  | 3.5 | ₹25–27/kWh |
  | 3.0 | ₹29–32/kWh |
  | 2.5 | ₹35–38/kWh |

  O&M/AMC/operator costs come on top. This matches the sourced ₹25–40/kWh range.
- **Must-have monthly DG cost report**, published to residents. Contents:
  1. Opening tank stock, litres purchased (invoice no., date, ₹/L), closing stock (dip-stick reading with photo), so litres consumed = opening + purchased − closing.
  2. DG energy meter opening and closing kWh (the HERC-style sealed generation meter).
  3. Running hours (hour-meter) and number of starts.
  4. Derived kWh/litre and average loading (kWh ÷ (hours × rated kW)).
  5. Fuel ₹, lubricants/filters ₹, AMC/repairs ₹, operator wages ₹ (or allocated share), and any capital/replacement reserve ₹ with the RWA resolution approving it.
  6. Total ₹ ÷ DG kWh generated = cost per DG kWh.
  7. Σ flat DG kWh plus common-area DG kWh vs DG meter kWh, showing the DG distribution loss (Q4).
  8. Rate applied next month, and the method for any true-up.
- **Idle/no-load running:** fuel burnt during test runs, warm-up, cool-down and no-load running produces little or no metered kWh but is a real cost. Options:
  - (a) Spread it across DG kWh. This raises ₹/kWh and is invisible unless shown.
  - (b) Treat test runs as a fixed common cost shared by area. This is fairer, since the standby benefit accrues to everyone.
  The report must show test-run hours and litres separately so residents can see which method is used. Persistent low kWh/L (e.g., < 2.5) should trigger a review of DG sizing or loading (BEE: underloading is the root cause of fuel guzzling).
- **Must-have:** a stated forward-rate and true-up policy. Prepaid systems need a rate *before* the month's costs are known. Publish a provisional rate based on a trailing 3-month actual. Then publish a reconciliation of actual vs provisional, with surplus or deficit carried to the next period's rate rather than silently retained.
- **Nice-to-have:** fuel-level sensor on the DG tank with time-series logging, cross-checked against invoices. It is cheap and deters pilferage.
- Watch for a blended EB+DG "per unit" rate. It hides DG cost and, at least in Haryana, conflicts with regulations.

### Gaps
- No manufacturer SFC chart (Cummins, Kirloskar) was retrievable. I could not confirm the commonly cited "3–3.5 kWh/litre" figure from a primary source. It is consistent with BEE's 160 g/kWh only at good loading, after alternator losses.
- I could not verify current 2026 diesel retail prices from IOCL/HPCL. The ₹95.20/L figure comes from one secondary source.
- I found no published regulatory norm for DG ₹/kWh in residential societies, except Haryana's "not above domestic tariff" rule. It is unclear how HERC applies that to DG.

---

## 4. Common area and losses: reconciliation and apportionment

### Takeaway
Transparency here means publishing the monthly energy balance:

`DISCOM main meter kWh + DG meter kWh = Σ flat submeters + Σ common-area meters + losses`

with the loss % and the apportionment method stated. Regulators allow either consumption-based or area/fixed apportionment for common/backup costs. They do not allow those costs to be hidden inside the electricity unit rate.

### Cited Findings
- HERC: backup/CAM charges must be kept separate from the licensee tariff. Backup supply may be charged annually or by individual consumption, and a total-generation meter is required. — [HERC Single Point Supply Regulations (Scribd)](https://www.scribd.com/document/851600352/HERC-R20200422); [HERC Order 2020](https://herc.gov.in/WriteReadData/Orders/O20201009.pdf)
- DHBVN's prescribed billing format covers electricity supply charges and common-area electricity, including DG/backup. — [DHBVN Compendium Dec 2024](https://www.dhbvn.org.in/staticContent/new/Commercial/Compendium_December-2024.pdf)
- EU Recommendation 2019/1660 gives guidance on cost allocation in multi-apartment buildings, including the split between consumption-based and fixed shares. — [EUR-Lex Reco 2019/1660](https://eur-lex.europa.eu/eli/reco/2019/1660/oj)
- German Heizkostenverordnung requirements:
  - Missing consumption-based billing gives tenants a 15% reduction right.
  - Missing monthly consumption information (where remote-readable meters exist) gives a further 3% reduction right.
  - Missing remote-readable equipment gives another 3%.
  — [Minol HKVO summary](https://www.minol.de/en/heizkostenabrechnung/heizkostenverordnung/); [ista blog](https://www.ista.com/de/blog/heizen-abrechnen/fernablesung-eingebaut-dann-ist-die-monatliche-verbrauchsinformation-pflicht/) (vendor sources)
- Ofgem's heat-network fair pricing guidance includes "cost-reflective pricing", meaning charges should reflect a customer's usage or the strain they place on the network. — [Ofgem heat networks](https://www.ofgem.gov.uk/blog/heat-networks-regulation-coming); [Ashfords](https://www.ashfords.co.uk/insights/articles/ofgem-s-2026-heat-network-regulatory-framework-key-requirements-consumer-protections-and-compliance-steps)

### Inferences
- **Must-have monthly energy balance**, published per source:
  - **EB:** DISCOM main meter kWh vs (Σ flat EB kWh + Σ common-area EB kWh), giving unaccounted kWh and %.
  - **DG:** DG generation meter kWh vs (Σ flat DG kWh + common-area DG kWh), giving unaccounted kWh and %.
  - Also EB kVAh vs kWh, because some DISCOMs bill single-point supply in kVAh. The Uttarakhand-style RTS-1 single point rate is quoted per kVAh ([tariff extract](https://cdnbbsr.s3waas.gov.in/s3cf05968255451bdefe3c5bc64d550517/uploads/2025/04/20250429257151865.pdf)). A poor power factor then creates a ₹ gap even with zero kWh loss, and that must be shown.
- **Loss norm, inference with no sourced norm found:** inside one campus with modern cabling, technical losses (transformer if HT-fed, plus LT cables) are typically a few percent. A persistent unaccounted figure well above that points to unmetered loads, faulty or bypassed meters, or theft, and deserves investigation, not quiet socialisation. Publish the trend line.
- **Apportionment methods for common-area energy and unaccounted energy:**
  - By super/carpet area: standard for CAM and aligned with maintenance charges. Good for lifts, lighting, pumps and clubhouse.
  - Equal per flat: simple, but unfair to small units.
  - Pro-rata by consumption: defensible only for genuine distribution losses.
  The RWA should adopt the method by resolution and print it on the tariff sheet. **Must-have:** the method is published and the same month's inputs (kWh, ₹, area table) are downloadable so any resident can recompute their share.
- **Must-have:** submeter common-area loads separately (lifts, pumps, STP/WTP, street lights, clubhouse, EV chargers) so "common area" is not a residual. Where the HERC-style regime applies, recover common-area charges through CAM, not the per-unit rate.
- **Overkill:** feeder-level real-time loss analytics with ML theft detection. A monthly balance plus a check on any tower or feeder with unusual loss is enough at 100–1000 flats.

### Gaps
- I found no Indian regulatory or BEE norm for acceptable intra-campus distribution loss % in residential societies.
- I found no Indian source specifying a preferred apportionment basis (area vs equal vs consumption) for common-area electricity. RWA bye-laws and state apartment ownership acts (e.g., Karnataka Apartment Ownership Act, UP Apartment Act) likely govern this but were not researched.

---

## 5. Integrity: append-only logs, hash chaining, maker-checker, sign-off, audit

### Takeaway
A hash-chained, append-only ledger with signed entries, plus periodic external anchoring of the chain head, gives the tamper evidence residents need. Blockchain adds value only when several mutually distrusting parties must co-operate a ledger. For one RWA and one vendor it is overkill. Process controls matter more than cryptography: maker-checker on tariff changes, committee resolutions, published change logs and independent audit.

### Cited Findings
- A hash-chained audit log and a blockchain audit log use the same primitive. Altering any old record breaks every later hash. The idea predates blockchain (Haber and Stornetta). — [Ledgerline blog](https://ledgerline.pages.dev/blog/why-hash-chain-not-blockchain/); [DEV Community](https://dev.to/toul10/database-logs-vs-on-chain-audit-trails-what-blockchain-actually-buys-a-contract-workflow-1ekc)
- Secure append-only logs rely on a trusted log operator, which a threat model may distrust. A ledger "does not require a public blockchain". It can be a signed log within an organisation, periodically anchored to a transparency service. — [SoK: Log Based Transparency Enhancing Technologies](https://arxiv.org/pdf/2305.01378); [arXiv 2602.10916](https://arxiv.org/pdf/2602.10916)
- Proof-of-work chains may be insufficient for audit-log applications with high transaction rates. — [BlockAudit, arXiv 1907.10484](https://arxiv.org/pdf/1907.10484)
- Practical hardening: append-only tables, WORM storage, signed log lines, third-party timestamping. A hash chain proves records were not changed after writing. It does not prove they were correct when written, or that nothing was omitted before logging. — [DEV Community](https://dev.to/toul10/database-logs-vs-on-chain-audit-trails-what-blockchain-actually-buys-a-contract-workflow-1ekc); [Ledgerline](https://ledgerline.pages.dev/blog/why-hash-chain-not-blockchain/)
- HERC requires the backup generation meter to be "duly tested and sealed by the Distribution Licensee". This is an independent physical integrity control. — [HERC Single Point Supply Regulations (Scribd)](https://www.scribd.com/document/851600352/HERC-R20200422)

### Inferences
- **Must-have:**
  - **Append-only ledger.** Corrections are reversal plus re-post entries, never edits.
  - **Tariff changes need maker-checker.** The facility manager or vendor proposes, and at least two RWA committee members approve in the system. The change cites the meeting resolution number and is posted to residents before the effective date (see Q6).
  - **Full admin audit trail.** Who changed what, when, from where. Covers tariff, meter-to-flat mapping, manual balance adjustments, relay overrides and meter replacements, including final and initial register reads of old and new meters.
  - **Annual independent audit** of the billing ledger vs DISCOM bills, diesel invoices and meter reads, folded into the society's statutory accounts audit. Also periodic spot checks of submeters with a reference meter.
- **Nice-to-have, cheap:** hash-chain each ledger line (SHA-256 of previous hash + line). Publish the daily chain-head hash to residents, e.g., on the notice board or by WhatsApp/email, or to a free public timestamp service. Any later silent edit becomes provable. The cost is a few lines of code.
- **Overkill:** a private or public blockchain or a "blockchain billing" pitch. Hash chaining with external anchoring delivers the same tamper evidence for a single operator, without gas fees, latency or extra operations.
- **Physical integrity, must-have:**
  - Sealed meters with seal numbers recorded per flat.
  - Meter accuracy class stated (Class 1.0 for Elmeasure PE5120 per the manual extract).
  - A resident's right to request a meter test, with a documented procedure and cost rule (e.g., free if the meter is found outside class limits).
  - DISCOM-sealed DG generation meter where state rules require it.

### Gaps
- I found no Indian guidance (ICAI, BEE or state regulator) on audit standards specifically for RWA sub-billing systems.
- I found no source on how RWAs typically structure maker-checker or committee sign-off. The recommendation above is general control practice (inference).

---

## 6. Resident-facing features: export/API, bill simulation, alerts, disputes, tariff-change notice, prepaid protections

### Takeaway
The best-practice set from EU, Germany, the UK and the US Green Button:
- frequent consumption information with historical comparison, delivered actively;
- self-service data download;
- clear complaint and redress routes;
- prepaid-specific protections against unplanned disconnection (emergency credit, "friendly hours" when no disconnection occurs).
None is technically hard, and several (alerts, friendly hours, data export) are probably the highest-value items for an Indian prepaid system.

### Cited Findings
- HeizkostenV §6a requires monthly consumption information wherever remote-readable devices are installed. Sources describe it as covering:
  - consumption in kWh;
  - comparison with the previous month and the same month of the previous year.
  It can go via portal, app or email, but must be actively communicated. — [gesetze-im-internet §6a](https://www.gesetze-im-internet.de/heizkostenv/__6a.html); [ista blog](https://www.ista.com/de/blog/heizen-abrechnen/fernablesung-eingebaut-dann-ist-die-monatliche-verbrauchsinformation-pflicht/); [Howoge](https://www.howoge.de/en/magazin/interim-consumption-information.html)
- Under HKVO, non-remote-readable meters and allocators must generally be retrofitted or replaced by 31 Dec 2026. — [Minol](https://www.minol.de/en/blog/heizkostenverordnung-2026-frist-zur-umruestung-endet/); [innobu](https://www.innobu.com/en/articles/heating-costs-ordinance-remote-reading-2026.html)
- Ofgem prepayment protections (December 2020 licence changes), as summarised:
  - Suppliers must offer emergency credit (a fixed, repayable credit when the meter runs low or out).
  - They must offer "friendly hours" credit overnight (typically 6pm–9am), at weekends and on public holidays.
  - They must offer extra support credit to vulnerable customers.
  - They must monitor prepayment usage to detect self-disconnection.
  — [Ofgem press release](https://www.ofgem.gov.uk/press-release/ofgem-strengthens-protections-customers-struggling-energy-bills-winter); [Citizens Advice](https://www.citizensadvice.org.uk/consumer/energy/energy-supply/your-energy-meter/decide-if-a-prepayment-meter-is-right-for-you/); [Ofgem self-disconnection decision](https://www.ofgem.gov.uk/system/files/docs/2020/10/self-disconnection_and_self-rationing_decision.pdf)
- Ofgem heat-network rules require complaints-handling standards and registration with the Energy Ombudsman redress scheme. — [Ofgem blog](https://www.ofgem.gov.uk/blog/heat-networks-regulation-coming); [Pinsent Masons](https://www.pinsentmasons.com/en-gb/out-law/guides/consumer-protection-rules-heat-networks)
- HERC's regulation lets residents complain if charged above domestic tariff. — [HERC Single Point Supply Regulations (Scribd)](https://www.scribd.com/document/851600352/HERC-R20200422)
- Green Button separates customer file download from authorised third-party API access. — [Green Button function blocks](https://greenbuttonalliance.org/function-blocks)
- EU EED Art. 10 covers electronic billing information and information provided with the bill. Art. 11(1) says billing information is generally free of charge. — [legislation.gov.uk Art.10](https://www.legislation.gov.uk/eudr/2012/27/article/10); [EU Reco 2019/1660](https://eur-lex.europa.eu/eli/reco/2019/1660/oj)

### Inferences
**Must-have:**
- **Statement and ledger download (CSV/XLSX/PDF)** for any date range. It includes register reads, interval data and every deduction line, and is free (EED Art. 11 principle).
- **Recompute-my-bill view.** For any day, show register start/end, kWh × rate (EB and DG separately), fixed charge/day, CAM share and taxes, adding up to the deduction.
- **Alerts:**
  - low balance at configurable thresholds;
  - deduction on a flat marked vacant (consumption above a standby threshold, or fixed charges only);
  - consumption spike vs the flat's own 30-day baseline;
  - DG running started/stopped;
  - relay disconnect, with reason.
- **Tariff-change notice.** Advance notice period (suggest ≥ 15–30 days; inference, no Indian rule found) by app, email and notice board, with old vs new and the approving resolution.
- **Dispute workflow.** Ticket ID, category (wrong rate, wrong reading, meter fault, unauthorised deduction), acknowledgement SLA (e.g., 48 h) and resolution SLA (e.g., 15 days), plus an escalation path: facility manager → RWA committee → the state's DISCOM grievance forum (CGRF) or regulator where single-point rules apply. Disputed amounts are frozen, not disconnected over.
- **No-disconnection windows and emergency credit,** borrowing Ofgem's principle. No relay cut at night, Sundays or holidays, plus a small repayable emergency credit. This directly addresses the main harm of prepaid systems. Configurable in most prepaid head-ends (inference; Elmeasure specifics unconfirmed).
- **Monthly summary pushed to residents** (HKVO §6a principle): consumption by utility, comparison with last month and the same month last year, and ₹ by component.

**Nice-to-have:**
- Bill simulator: "what if the tariff changes to X" or "what if DG runs N hours".
- Read-only API token per resident.
- Society-wide anonymised benchmarking (your flat vs median of similar-size flats).

**Overkill for 100–1000 flats:** full Green Button/ESPI XML certification, OAuth third-party data-sharing marketplaces, real-time (< 1 min) streaming to the app.

### Gaps
- I found no Indian regulation setting minimum notice before an RWA changes sub-billing tariffs, or dispute SLAs for RWA-run billing.
- I could not confirm whether ELNetPPS supports friendly-hour or no-disconnection windows, vacancy flags or data export.
- Ofgem's current notice periods for heat-network price changes were not retrievable.

---

## 7. Water and gas: metering, cost apportionment, unit conversion

### Takeaway
Water transparency needs a monthly water cost pool:
- municipal bulk bill;
- tanker invoices (litres and ₹);
- borewell pumping electricity and maintenance;
- WTP/STP operations;
divided by metered kL, with the unmetered or common share stated. Tanker prices are volatile and seasonal, so this must be published monthly. For gas, residents need the supplier's per-SCM rate, any minimum-charge rule, and for reticulated LPG the kg↔m³ conversion basis, which I could not find standardised.

### Cited Findings
- Water costs reported for Indian apartments, mostly 2013–2020 articles:
  - Bengaluru tankers: 5,000 L at Rs 550–600 (≈ Rs 110–120/kL, my arithmetic) — [Citizen Matters](https://citizenmatters.in/articles/view/5120-one-apartment-wastes-water-another-pays)
  - 12,000 L tankers rose from under Rs 1,500 to up to Rs 2,850 in a scarcity spike — [Deccan Herald](https://www.deccanherald.com/amp/story/india%2Fkarnataka%2Fbengaluru%2Fbengaluru-water-crisis-scarcity-worsens-tanker-prices-surge-up-to-rs-2850-2913143)
  - Mumbai tankers: minimum Rs 200/kL — [Citizen Matters Mumbai](https://citizenmatters.in/how-much-do-mumbaikars-pay-for-water-28014)
  - One reported apartment bulk tariff of Rs 22/kL (city/date not confirmed) — [Citizen Matters Bengaluru Cauvery](https://citizenmatters.in/why-outer-bengaluru-apartments-not-taking-new-cauvery-water-connection-60625)
- A Chennai apartment pooled all water costs (tankers, municipal, borewell and pump electricity, STP, salaries) to roughly 4 paise/litre. Another had an internal charge of Rs 100/kL. — [Citizen Matters Chennai](https://citizenmatters.in/chennai-omr-water-meters-tanker-lorry-30730); [SlideShare case study](https://es.slideshare.net/apartmentadda/water-meters-tariff-case-study-of-165)
- Some complexes still split tanker bills equally despite different consumption. Metering is presented as the fix. — [Citizen Matters Chennai](https://citizenmatters.in/chennai-omr-water-meters-tanker-lorry-30730)
- Reported per-flat water submetering cost: about Rs 10,000–15,000, Rs 13,000–14,000 (early 2017), or up to Rs 28,000 per apartment (vendor quote). — [NoBroker](https://www.nobroker.in/blog/water-meter-installation); [India Water Portal](https://www.indiawaterportal.org/questions/we-want-install-individual-water-meters-flats-bangalore-where-can-we-get-it-any)
- Community water cost estimates should include borewell capex, pumping and maintenance. — [Urban Waters](https://urbanwaters.in/?p=679)
- PNG billing details:
  - Consumption = end reading − start reading, in SCM.
  - BGL listed Rs 53/SCM from 1 Jan 2024.
  - Under 4 SCM in a 2-month cycle incurs a minimum charge of 4 SCM.
  — [BGL PNG FAQs](https://www.bglgas.com/downloads/PNG-FAQS.pdf); [PNGRB FAQ](https://www.pngrb.gov.in/pdf/faqs/pngFAQs/DpngFAQs.pdf); [IOAGPL tariff card](https://ioagpl.com/wp-content/uploads/2021/10/IOAGPL_PNG-Dom-Tariff-Card_01.04.2023-3.pdf)
- BGL's FAQ gives densities of about 1.5 kg/m³ for LPG and 0.7 kg/m³ for PNG. The LPG figure looks low compared with typical LPG vapour densities of about 2 kg/m³ and needs supplier confirmation. — [BGL PNG FAQs](https://www.bglgas.com/downloads/PNG-FAQS.pdf)
- PNGRB has acted against city gas firms over domestic pricing structure (telescopic pricing) and ordered uniform domestic PNG rates. — [Telangana Today](https://telanganatoday.com/pngrb-orders-city-gas-firms-to-charge-uniform-png-rates-for-households); [News Arena](https://newsarenaindia.com/economy/oil-regulator-comes-down-heavily-on-city-gas-firms/50973)

### Inferences
- **Water, must-have:**
  - Per-flat meter reads (AMR pulse or ultrasonic), exposing cumulative kL and read timestamp in the same ledger.
  - Monthly water cost-pool statement, listing for each source the volume in kL and the ₹: municipal (bill reference), tankers (count, litres, vendor invoice numbers, ₹/kL), borewell (pump kWh × EB rate, plus repairs), WTP/STP (chemicals, power, staff).
  - Total ₹ ÷ total metered kL gives the blended ₹/kL. Unmetered/common use (gardens, pool, washing) and losses (inlet meter kL − Σ flat kL) are shown and apportioned by the published method.
  - Inlet meters on each source (municipal inlet, tanker inlet/sump, borewell outlet) are needed to make this balance possible. Without them the pool is unverifiable.
- **Water, nice-to-have:** a slab or volumetric-plus-base structure to discourage waste. It must be adopted by resolution and published. Also leak alerts: continuous flow at night above a threshold.
- **Water caution:** mechanical multi-jet meters at low apartment pressures and with intermittent supply can mis-read (air passage). This is why ultrasonic meters are often preferred. This is an inference, not found in sources here; verify with vendor or independent testing.
- **Gas, must-have:**
  - Show the supplier tariff (₹/SCM or ₹/kg) with an effective date, plus the society's markup or handling charges, if any, as a separate line.
  - For **reticulated LPG** billed per m³ from bulk LPG bought per kg, publish the conversion factor (kg per m³ at metering conditions), its source (supplier certificate or gas composition), and the resulting ₹/m³ = ₹/kg × kg/m³ + handling.
  - Monthly bulk-tank balance: kg purchased vs Σ flat m³ × factor gives gas loss %.
- **Gas, inference:** if gas comes directly from a city gas distributor with its own per-flat meters and bills, the RWA system should just display or link that bill, not re-bill it. Re-billing adds opacity.

### Gaps
- No authoritative source found for the reticulated LPG kg↔m³ conversion used in Indian apartment billing, or a regulatory norm (PESO/PNGRB) for it. The BGL density figure appears inconsistent with physical properties.
- No current 2026 tanker water price data or state rules on apartment water sub-billing.
- No BIS standard (e.g., IS 779 water meters) content was retrieved to confirm accuracy classes for apartment submeters.

---

## 8. Reference implementations and standards worth borrowing, and a consolidated must-have vs overkill checklist

### Takeaway
Borrow from each source:
- **Green Button:** "download my data" by default.
- **EU EED Annex VII/VIIa and HeizkostenV §6a:** frequent consumption info with year-on-year comparison, actively delivered, plus a legal reduction right when consumption-based billing or information is missing.
- **Ofgem prepayment and heat-network rules:** emergency credit, friendly hours, self-disconnection monitoring, fair cost-reflective pricing, independent redress.
- **HERC single-point rules:** a cap at domestic tariff, no clubbing of backup/CAM with energy charges, and a sealed DG generation meter.
- **IS 15959:** the data model.
Everything else is execution.

### Cited Findings
- Green Button: interval data at 1/15/60-min, daily, monthly; file download plus OAuth API; ESPI schema v4.0, with v3.3 widely deployed. — [Green Button function blocks](https://greenbuttonalliance.org/function-blocks); [GBA CMD datasheet](https://assets-002.noviams.com/novi-file-uploads/gba/pdfs/latest_news/2020-04_Green_Button_CMD_and_Certification_Data_Sheet.pdf)
- EU EED Arts. 9–11 + Annex VII (billing information and costs) and Arts. 9a–9c, 10a, 11a + Annex VIIa (multi-apartment heat/cooling/DHW submetering and billing). — [EU Reco 2019/1660](https://eur-lex.europa.eu/eli/reco/2019/1660/oj); [legislation.gov.uk Annex VII](https://www.legislation.gov.uk/eudr/2012/27/annex/VII/data.pdf)
- HeizkostenV §6a: monthly consumption information with remote-readable meters. Reduction rights of 15% (no consumption-based billing), 3% (no monthly info), 3% (no remote-readable equipment). — [gesetze-im-internet §6a](https://www.gesetze-im-internet.de/heizkostenv/__6a.html); [Minol](https://www.minol.de/en/heizkostenabrechnung/heizkostenverordnung/)
- Ofgem heat networks (from 27 Jan 2026): fair pricing (six principles incl. cost-reflective), price benchmarking, transparent billing minimums, complaints standards, Energy Ombudsman. — [Ofgem](https://www.ofgem.gov.uk/blog/heat-networks-regulation-coming); [GOV.UK press release](https://www.gov.uk/government/news/heat-network-customers-to-be-shielded-from-unfair-price-hikes); [Clyde & Co](https://www.clydeco.com/en/insights/2025/12/turning-up-the-heat-on-heat-networks-new-regulatio)
- The UK Heat Network (Metering and Billing) Regulations are a separate, earlier submetering/billing regime transposing EED. — [GOV.UK heat networks metering and billing](https://www.gov.uk/guidance/heat-networks)
- Ofgem prepayment: emergency credit, friendly-hours credit, support credit, self-disconnection monitoring. — [Ofgem press release](https://www.ofgem.gov.uk/press-release/ofgem-strengthens-protections-customers-struggling-energy-bills-winter)
- HERC: domestic-tariff cap (Reg. 6.6), no clubbing of CAM/backup with licensee tariff, sealed backup generation meter, annual or consumption-based backup charging. — [HERC Single Point Supply Regulations (Scribd)](https://www.scribd.com/document/851600352/HERC-R20200422); [HERC 2020 Order](https://herc.gov.in/WriteReadData/Orders/O20201009.pdf)

### Inferences

**Consolidated RFP checklist (M = must-have, N = nice-to-have, X = overkill or avoid)**

*Metering and data*
- M: Per-flat EB and DG cumulative kWh registers, read and stored with timestamps. Daily midnight snapshots.
- M: 15- or 30-min interval kWh split EB/DG, kept ≥ 13 months (24 preferred).
- M: Event log covering relay connect/disconnect with reason, EB↔DG changeover, power fail/restore, meter replacement with final and initial reads.
- M: Vendor publishes the meter register/OBIS or Modbus map and states where the balance is computed (meter vs cloud).
- M: Sealed main and DG generation meters. Common-area loads separately submetered.
- M (water): Per-flat AMR water meters plus inlet meters on every source.
- N: Tamper and power-quality events, voltage/PF data.
- X: Sub-minute streaming. Per-appliance disaggregation.

*Charges and tariffs*
- M: Line-item ledger per deduction (quantity, register delta, rate, tariff version, amount, running balance) that sums exactly to the balance.
- M: Versioned tariff schedule with effective dates, approval references and permanent history. EB, DG, fixed, CAM, tax and fees as separate lines.
- M: Compliance check against the state single-point/bulk supply regulation (e.g., HERC cap at domestic tariff, telescopic slabs, no clubbing).
- M: Monthly DG cost report (litres, invoices, kWh generated, kWh/L, loading, O&M, ₹/kWh, test-run litres, true-up).
- M: Monthly energy and water balance with loss %, and a published apportionment method with downloadable inputs.
- N: Bill simulator. Benchmarking against similar flats.

*Integrity and governance*
- M: Append-only ledger with reversal-only corrections. Full admin audit trail.
- M: Maker-checker plus RWA committee resolution for tariff, method and mapping changes. Advance resident notice.
- M: Annual independent audit of billing vs DISCOM bills, diesel invoices and meter reads. A resident right to a meter test.
- N (cheap): Hash-chained ledger lines with the daily chain head published or timestamped externally.
- X: Blockchain or tokenised billing.

*Resident experience and protection*
- M: Free CSV/PDF export of reads, interval data and ledger.
- M: Alerts for low balance, vacancy-period deduction, spikes, DG start/stop and disconnect.
- M: No-disconnection windows (night, Sunday, holidays) plus small repayable emergency credit.
- M: Dispute workflow with ticket ID, SLAs, freeze on the disputed amount, and escalation to RWA and then the regulator/CGRF where applicable.
- M: Monthly push summary with month-on-month and year-on-year comparison.
- N: Read-only API per resident.
- X: Full Green Button/ESPI certification for a single campus.

- **Where effort should go:** the hard part is not technology. Elmeasure-class systems almost certainly already hold the registers. The gaps are governance and disclosure: publishing the DG cost pool, the energy balance, tariff versions and a reconcilable ledger. A resident can ask for these as an RWA resolution even before any system change.
- **Overengineering to call out:** blockchain, ML anomaly engines, custom IoT gateways replacing a working vendor head-end, and real-time dashboards for everything. A monthly published report pack (DG cost, energy balance, water pool, tariff changes) plus a downloadable per-flat ledger delivers most of the transparency value for 100–1000 flats.

### Gaps
- No Indian equivalent of Green Button or HKVO §6a (a mandated resident data-access right) was found for RWA-run sub-billing.
- Primary-text verification of EED Annex VII/VIIa bill-content items, Ofgem's heat-network billing minimums, and the full HERC regulation was not possible because page fetches were blocked. Those hosts need allowing in the session's network settings before the summaries above can be quoted from the primary texts.
- I found no academic papers specifically on Indian apartment submetering disputes. The search budget was spent on regulatory and standards sources.
