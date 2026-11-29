# Competing products in India for prepaid/submetering of electricity (EB + DG), water and gas in gated communities

Research date: 29 Nov 2026. Method note: WebFetch could not reach vendor sites from this session (xenius.in, dwellsmart.co.in, nobrokerhood.com failed DNS), so most findings come from search-engine snippets of vendor pages, app-store listings, IndiaMART listings and news. Treat feature claims as vendor marketing unless marked otherwise. App-store star ratings could mostly NOT be read directly; where a rating is given, its source is stated.

---

## 1. Which vendors sell dual-source (EB/DG) prepaid energy meters + apps for Indian apartments, and which are actually seen in apartments?

### Takeaway
The vendors with real evidence of apartment deployments are Elmeasure (ELNet PPS, strong in Bangalore/Chennai), Radius Synergies "Xenius" (NCR), Crystal (NCR, inferred from MyGate integration), DwellSMART (Noida), Qube (Pune and others, co-living/apartments), SmartGridSoft, and Powertrac. The big utility-meter makers (Secure Meters, HPL, Genus) sell dual-register prepaid meter hardware, but I found no resident-facing apps from them; their meters are usually wrapped by an integrator's software. Of all the vendors, Qube makes the most explicit "transparent billing" claims: hourly EB vs DG data, downloadable statements, and billing done inside the meter.

### Cited Findings

**Elmeasure (incumbent, for reference)**
- The ELNet PPS app is described as "a mobile app for recharging pre-paid electricity meters which are connected to both Grid and DG supply". It shows separate EB and DG readings and supports top-ups via Paytm. The Android listing shows about 361 reviews; the star rating was not visible in the snippet — [Google Play ELNetPPS v3.0](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid&hl=en_IN)
- Reviews say it is "highly insecure" and that meter data is unreliable — [Google Play ELNetPPS v3.0](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid&hl=en_IN)
- iOS reviews: setup requires entering IP addresses, the app "never updates the actual reading", users can't set high-usage alerts, and there is no push notification when the source switches between DG and Grid. Three versions of the same app exist, with different publisher names (Elecon Measurements Pvt Ltd / Elmeasure India Pvt Ltd) — [App Store ElNet PPS v2.0](https://apps.apple.com/in/app/elnet-pps-v2-0/id1473555844); [App Store ElNetPPS v3.0](https://apps.apple.com/ec/app/elnetpps-v3-0/id1538909940)
- Listed app features: recharge history, complaints, consumption trend, real-time load, device status — [App Store ElNet PPS](https://apps.apple.com/in/app/elnet-pps/id1254835471)
- The Elmeasure meter spec has two separate energy registers (EB and DG), separate load limits and trip points for each, and "intimation on ELNet whether it is working on EB or DG" — [NoBrokerHood blog, recharge smart meter](https://www.nobrokerhood.com/blog/how-to-recharge-smart-meter/) (snippet)
- A Chennai IndiaMART listing (Geesys, an Elmeasure-linked seller) shows a contactless prepaid meter that trips EB/DG at set points and is recharged with an encrypted smart card. Listed at about ₹3,950/unit (IndiaMART, date not shown) — [IndiaMART Chennai listing](https://www.indiamart.com/proddetail/prepaid-energy-meter-15253453491.html)
- Elmeasure prepaid meter listings range from about ₹6,000/piece (Greater Noida seller) to ₹12,000/piece (Mumbai seller, 3-phase model PE 5120). An Elmeasure dual-source kWh meter LG 2599(DS) is about ₹6,300. These are approximate IndiaMART prices; some listings were updated mid-2026 — [IndiaMART prepayment meters](https://m.indiamart.com/impcat/prepayment-electricity-meter.html); [IndiaMART dual-source meters](https://m.indiamart.com/impcat/dual-source-energy-meter.html)

**Radius Synergies International – "Xenius" (Ghaziabad/NCR)**
- Product page: prepaid electric metering where consumers "monitor their usage in real time on XENIUS mobile app (iOS and Android)" and get "real time alerts for energy source switch (utility to DG and vice versa)" — [Xenius prepaid metering](https://xenius.in/prepaid-electric-metering/)
- The Xenius SEMS Plus app (com.xenius.pro) offers a balance and meter overview, coupon recharge, and usage history split by grid and alternate source. There is also a separate "DG METERING" app for DG prepaid services — [Google Play Xenius SEMS Plus](https://play.google.com/store/apps/details?id=com.xenius.pro&hl=en); [Google Play DG METERING](https://play.google.com/store/apps/details?gl=US&hl=en_US&id=com.xenius.dg)
- One user review complains about a fixed charge that seems too high and asks for access to past bills (so line-item bill history appears limited). The star rating was not visible in the snippet — [Google Play Xenius SEMS Plus](https://play.google.com/store/apps/details?id=com.xenius.pro&hl=en)

**Crystal (NCR)** — MyGate's prepaid-meter feature supports recharge and viewing meter details, "including EC and DG charges", for Crystal, Elmeasure and Radius (Xenius) meters — [MyGate blog: prepaid meter](https://mygate.com/blog/feature-in-focus/prepaid-meter-2/)

**DwellSMART (Noida)**
- Prepaid meters record energy from both the Electricity Board and DG backup. The "Wave+" platform reportedly works with meters from Havells, Enertrak, Sunstar, L&T, Techno and others. When the balance falls below a configurable threshold, the software sends a disconnect signal. The 3-phase residential meter is listed at about ₹5,000/piece (IndiaMART, Noida; date not shown) — [DwellSMART site](https://dwellsmart.co.in/); [IndiaMART DwellSMART](https://www.indiamart.com/proddetail/prepaid-energy-meter-14986333830.html)
- Inference: because DwellSMART's software works with meters from several brands, it may be a way to change the software/app without ripping out the meters. Whether that includes Elmeasure meters is not confirmed.

**Qube (Plutodale Ventures; Pune case study)** — the most explicit "transparent billing" marketing found
- GreenHeights Apartments (Pune, 180 flats) case study: "100% transparent billing", "99.8% DG billing accuracy with automatic tariff switching", hourly EB vs DG usage visible to residents, downloadable statements (vendor-reported) — [Qube GreenHeights case study](https://qube.eco/case-studies/greenheights-apartments-transparent-billing)
- Investor deck: "Billing occurs within the meter itself. So even if the network disconnects, the meter continues to bill the tenant as per their consumption" — [Qube deck PDF](https://www.qube.eco/deck/Qube%20-%20Plutodale%20Ventures%20Private%20Limited.pdf)
- The portal shows balance in ₹ and units, a low-balance warning, daily consumption rate and estimated days remaining. Tenants are notified when DG kicks in, including the per-unit cost — [Qube self-service portal blog](https://qube.eco/blog/self-service-recharge-portal-tenants); [Qube prepaid benefits blog](https://qube.eco/blog/benefits-prepaid-recharge-options-tenants)
- Other deployments (vendor-reported): KOTS (1,500+ flats) with automatic DG-mode detection; Settl (70+ co-living buildings), where tenant portals show live usage, DG breakdown and recharge history. There is also an "API-driven energy platform" case study (FF21) — [Qube case studies](https://qube.eco/case-studies); [Qube FF21 API case](https://qube.eco/case-studies/ff21-api-driven-energy-platform)
- The Qube Tenant iOS app is free and aimed at PG/hostel tenants — [App Store Qube Tenant](https://apps.apple.com/us/app/-/id6745231460)

**SmartGridSoft**
- The Android app offers dual-source (EB/DG) balance tracking, recharge via UPI, cards and netbanking, and low-balance push alerts — [SmartGridSoft download page](https://smartgridsoft.in/home/download)
- The iOS app combines meter status with notice board, visitor management and complaints. Rated **2.3/5 from 8 ratings** (App Store snippet) — [App Store Smart GridSoft](https://apps.apple.com/us/app/smart-gridsoft/id6444630355)

**Powertrac India** — the dual-source prepaid meter measures EB and DG separately and "switches and logs power source automatically" — [Powertrac prepaid meters](https://powertracindia.com/prepaid-meter/)

**Electrical Controls & Switchgears (ECS, New Delhi)** — sells an EB/DG dual-source mains meter and prepaid meters on IndiaMART (hardware trader) — [IndiaMART ECS](https://www.indiamart.com/electricalcontrolswitchgears/dual-source-dg-mains-meter.html); [ECS prepaid meters](https://www.electricalcontrols.co.in/prepaid-energy-meters.html)

**OEM hardware (no resident app found)**
- Secure Meters Liberty 370 (dual-register): a 3-phase switched meter that records mains and DG separately and detects the source without extra wiring. It has pay-as-you-go or accounting mode and load limits per source. Listed applications include gated societies and residential apartments — [Secure Meters Liberty 370](https://www.securemeters.com/product/smart-prepayment-electricity/liberty-370-dual-register/)
- HPL keypad prepaid meter: single- or dual-source (Mains/DG), 10–60 A, 1-ph and 3-ph, with catalogue codes PSDB/PTDB. HPL's smart prepaid meter adds an RS-485 MODBUS port "for BMS and prepaid applications" and a DLMS optical port, which is relevant to open data access — [HPL keypad prepaid](https://www.hplindia.com/product/meters/keypad-based-prepaid-energy-meter/); [HPL RS-485 smart prepaid](https://www.hplindia.com/product/meters/smart-prepaid-metering-solution-with-rs-485-communication/)
- Genus "Dual Prepayment Solution": one meter records grid and DG separately and deducts "according to the current source tariff and instant load". It includes keypad meters plus a web-based central vending server (sold via IndiaMART, Jaipur) — [IndiaMART Genus dual prepayment](https://www.indiamart.com/proddetail/dual-prepayment-solution-22194587130.html)

**Bangalore/Hyderabad/Chennai supplier listings** — the IndiaMART city directories show Bengaluru prepaid-meter sellers such as Zenmeter Solutions Pvt Ltd and Syratron Technologies Pvt Ltd, Hyderabad installers such as Sree Suhan Electricals, and Chennai's Prism Industrial Solutions (directory snippets only, no product detail) — [IndiaMART Bengaluru prepaid meter](https://dir.indiamart.com/bengaluru/prepaid-meter.html); [IndiaMART Hyderabad prepaid meter](https://dir.indiamart.com/hyderabad/prepaid-meter.html)

**Adoption pain points in the market (relevant to choosing)**
- Noida/Ghaziabad residents report inflated billing, sudden disconnections without notice, and negative balances even after paying (this is mainly about UPPCL discom prepaid smart meters, not private submetering vendors) — [ThePrint, Noida/Ghaziabad prepaid meters](https://theprint.in/feature/noida-ghaziabad-residents-prepaid-electricity-meter-system/2900340/)
- RG Residency, Noida: residents objected to the AOA recovering maintenance charges through prepaid meters, citing UPERC guidelines that maintenance can't be deducted from prepaid meters. A similar 2019 practice was ordered withdrawn by the City Magistrate — [Apartment Times, RG Residency](https://apartmenttimes.in/rg-residency-residents-allege-high-handedness-by-aoa-over-maintenance-charges-deducted-from-electricity-meters/)
- Society DG tariffs often run ₹22–₹28+/unit depending on diesel price and generator capacity (NoBroker guide, per Qube search snippet) — [NoBrokerHood blog](https://www.nobrokerhood.com/blog/how-to-recharge-smart-meter/)
- A Hyderabad discom-recharge app (Bijlee Buddy) has reviews such as "after recharging, 5 hours passed still power is cut" — [App Store BijleeBuddy](https://apps.apple.com/in/app/bijleebuddy/id6466329534)

### Inferences
- In practice, residents compare software layers (app, ledger, alerts) more than meters. Several platforms (DwellSMART Wave+, MyGate, possibly Qube) sit on top of third-party meters, so a society might keep its Elmeasure hardware and switch only the billing and app layer, if the meters expose Modbus/RS-485 data.
- On paper, Qube is the closest match to "utmost transparency": hourly EB/DG data, downloadable statements, in-meter billing, and DG-start notifications with per-unit cost. All of these claims are self-reported.
- Elmeasure's own app reviews point to weaknesses on exactly the transparency points that matter (stale readings, no source-switch alert, fragmented apps). Push for these items in any RFP: an EB/DG switch push alert, a downloadable per-day ledger, and fixed-charge line items.

### Gaps
- No usable evidence was found for many names in the brief: Linkwell, Kalki Communication, Saket/Sanket, Trinity, Nucleus, Smart Joules and Zenatix (both commercial/HVAC-focused), "Pyronix", "Elecssol", "iMeter", "Unicorn", "Accuvolt", "Caliber", Kirloskar, BCH, Neptune, "EnergyBots", "PowerPay", "Meterwise", Kimbal and Enertrak (Enertrak appears only as a meter brand that DwellSMART supports). Some of these names may not exist as apartment prepaid vendors.
- Google Play star ratings for ELNetPPS v3.0 (the brief says ~2.4), Xenius SEMS Plus, DwellSMART and Qube could not be read. Check them directly on Play.
- No published per-flat monthly SaaS fees or recharge transaction fees for any electricity vendor. Pricing is quote-based.
- Hard counts of which vendor dominates in Bangalore, Hyderabad, Chennai or Pune apartments are unavailable; market-share data was not found.

---

## 2. Water submetering vendors (and gas metering)

### Takeaway
Bangalore has an active smart water metering market: WEGoT, KFX, UrbanCivic, SWIMM and others, driven by the BWSSB mandate for per-flat meters since May 2020. Pricing is published more often than for electricity, roughly ₹45–120 per meter per month or ₹149–299 per flat per month. For gas, piped natural gas (IGL/MGL etc.) is billed directly by the distributor, and IGL is building smart/prepaid meter capacity. Reticulated LPG in apartments uses society-managed prepaid IC-card or AMR meters from small vendors.

### Cited Findings

**Water**
- BWSSB has required individual internal water meters for flats in apartments since May 2020. Retrofit in older buildings is hard: Sobha Daffodils has 3–4 inlets per flat, each needing a meter. One vendor said installation is extra, at about ₹500–1,000 per meter — [Citizen Matters, smart water meters adoption](https://citizenmatters.in/apartment-smart-water-meters-adoption/)
- WEGoT (founded 2015): an IoT sensor plus "VenAqua" software tracks real-time flow and bills each flat for its own consumption. It claims to cut demand by more than 50% (co-founder claim, unverified). It also offers leak alerts and remote tap shut-off via the app — [e27 on WEGoT](https://e27.co/this-smartmeter-alerts-you-when-theres-water-leakage-in-your-apartment-and-enables-you-to-close-the-tap-remotely-too-20160729/); [Analytics India Mag](https://analyticsindiamag.com/iot-based-meter-helps-bengaluru-residents-reduce-water-wastage/)
- The WEGoT 3.0 app is free and "helps track and monitor house wise water consumption". No rating was visible — [App Store WEGoT 3.0](https://apps.apple.com/in/app/wegot-3-0/id1460774252)
- The Bangalore Apartments' Federation (BAF) primer lists vendors billing a monthly fee per meter (about ₹45–120/meter/month, maintenance included) or a flat fee per apartment (about ₹149–299/month regardless of meter count). Some vendors offer per-litre models — [BAF Water Meters Primer](https://www.baf.org.in/admin/article_resources/1ff1de774005f8da13f42943881c655f16245953107573/BAF_WaterMeters_Primer.pdf)
- KFX Circuits and Systems (Bengaluru): ₹5,000 per inlet one-time plus ₹50 per inlet per month for data handling and billing. Supports up to 240 inlets per building (IndiaMART, date not shown) — [IndiaMART KFX](https://www.indiamart.com/proddetail/smart-water-metering-solution-for-apartment-complexes-10831375612.html)
- UrbanCivic: ₹7,999 ultrasonic wireless meter. The resident app shows billed consumption per inlet and compares usage with neighbours — [UrbanCivic](https://urbancivic.in/)
- SWIMM: a backend that automates monthly or quarterly e-billing. Associations can choose their own billing software, which signals a degree of openness — [SWIMM](https://www.iswimm.in/swimm)
- Neerix (Hyderabad): smart water metering and billing for communities, with one platform fee per home instead of per meter — [Neerix](https://neerix.in/)
- Watermeters.io (Hyderabad) claims a 20–40% reduction in community consumption (vendor claim) — [watermeters.io](https://www.watermeters.io/)
- A Deccan Herald report cites about 35% savings for apartment complexes with smart meters — [Deccan Herald](https://www.deccanherald.com/amp/story/india%2Fkarnataka%2Fbengaluru%2Fsmart-meters-save-the-last-drop-in-flats-this-summer-728092.html)

**Gas – piped natural gas (city gas distributors)**
- IGL opened a smart gas meter plant with Genesis Gas Solutions, with capacity for about 1 million smart and prepaid meters a year; production was expected from October 2025. I found no confirmed household rollout figures — [PSU Watch](https://psuwatch.com/newsupdates/puri-inaugurates-igls-new-office-and-smart-gas-meter-plant-highlights-indias-clean-energy-strides)
- IGL has 30.7+ lakh PNG households and MGL 32+ lakh. A March 2026 notification under the Essential Commodities Act pushes urban households with PNG access to switch from LPG — [ThePrint, PNG incentives](https://theprint.in/economy/free-gas-to-waivers-govt-owned-gas-firms-roll-out-incentives-to-push-households-from-lpg-to-png/2880571/)
- A vendor blog claims a Gurugram society automated IGL meter reading (removing 3 FTE readers). It quotes about ₹5–14 lakh for a 500-meter LoRaWAN/BLE mesh retrofit (vendor claim, unverified) — [AkranIQ blog](https://akraniq.com/blog/convert-png-gas-meter-smart-meter-lpwan-wifi-bluetooth-mesh)
- Polaris Grids markets a "Nebula" smart gas meter for India — [Polaris Grids](http://www.polarisgrids.com/nebula-smart-gas-meter/)

**Gas – reticulated LPG in apartments (society-managed)**
- Model: a common gas bank with a meter per flat. The managing committee orders refills, activates connections and collects payments. Meters can be prepaid (IC card) or postpaid — [MyGate blog, reticulated gas](https://mygate.com/blog/housing-society/reticulated-piped-gas-systems/); [ADDA blog (2011)](https://adda.io/blog/2011/01/piped-gas-system-in-apartments/)
- K-Impex Flow (New Delhi) offers conventional meters, IC-card prepaid gas meters, and prepaid/postpaid AMR meters with billing management — [IndiaMART K-Impex prepaid gas meter](https://www.indiamart.com/k-impex-flow/prepaid-gas-meter.html)
- Bangalore installers include ProGasTech and Sohum Autogas (system installers) — [ProGasTech](https://progastech.in/reticulated-gas-system-bangalore.html); [Sohum](https://www.sohumautogas.com/lpg-reticulated-system/)
- GST on piped LPG may depend on whether the society acts as a "pure agent". This is a forum opinion, not a ruling — [TaxTMI forum](https://www.taxtmi.com/forum/issue?id=117870)

### Inferences
- Water metering is the most price-transparent category (published per-meter and per-flat SaaS ranges). It is a good benchmark when asking electricity vendors for per-flat fees.
- For PNG flats, the distributor's own meter and bill are the authoritative record, so the society's role is mostly limited to reticulated LPG.

### Gaps
- No evidence was found for SmartTerra, "Watergenie"/Smarter Homes, Fluid Robotics or Kent as apartment water-submetering vendors. They need targeted searches or direct contact.
- WEGoT's current pricing, homes served and app rating were not found (no Play rating visible).
- No named "Super Gas/Total/Pure Gas" prepaid-meter products for apartments were found. MGL/GAIL/Torrent smart prepaid rollout figures were not found.

---

## 3. Apartment management platforms with utility-billing modules (ApnaComplex, ADDA, NoBrokerHood, MyGate, etc.)

### Takeaway
MyGate has the most documented prepaid-meter integration: recharge, recharge reports, and EB/DG charge views for Crystal, Elmeasure and Radius/Xenius meters. NoBrokerHood claims smart-meter integration and folds variable water, electricity and gas charges into maintenance invoices. For ADDA and ApnaComplex I found only generic billing and accounting, with no named meter integrations.

### Cited Findings
- MyGate: residents can recharge and view meter details, including EC and DG charges, for Crystal, Elmeasure and Radius meters. Cash or cheque payments go to the management committee — [MyGate prepaid meter blog](https://mygate.com/blog/feature-in-focus/prepaid-meter-2/)
- MyGate admin can download a "Prepaid Meter Recharge Report" (meter no., house no., payment mode, amount) by date range — [MyGate admin FAQ](https://adminfaq.mygate.com/articles/130935-how-can-i-download-prepaid-meter-recharge-report)
- An older MyGate power-backup billing guide describes a minimum recharge of ₹500 and charging for consumption after the meter runs out — [Scribd, MyGate power backup billing guide](https://www.scribd.com/document/727707891/af34d802222953706614524c08002005b453f082c05ae064052b2c5692ba9442-1)
- NoBrokerHood: its utility billing software claims to fold variable water, electricity and gas readings into the monthly maintenance invoice, with "smart meter integration" (vendor claim) — [NoBrokerHood utility billing](https://www.nobrokerhood.com/solutions/utility-billing-software)
- A Team-BHP user reported (2023, anecdotal) that their society's prepaid electricity vendor could not be integrated with NoBrokerHood — [Team-BHP society apps thread](https://www.team-bhp.com/forum/shifting-gears/266681-mygate-vs-apnacomplex-vs-nobroker-vs-other-society-management-apps.html)
- ApnaComplex plans start from about ₹499/month depending on unit count. NoBrokerHood is freemium with unpublished subscription pricing. ADDA pricing was unconfirmed (2026 third-party comparison) — [CodingClave MyGate alternatives 2026](https://codingclave.com/blog/mygate-alternatives-india-2026)
- MyGate publishes double-entry accounting guidance for societies (general ledger capability) — [MyGate blog, double-entry accounting](https://mygate.com/blog/housing-society/double-entry-accounting-housing-societies/)
- SmartGridSoft's own app bundles meter status with visitor management, notice board and complaints, so it is a meter vendor moving into society-app territory — [App Store Smart GridSoft](https://apps.apple.com/us/app/smart-gridsoft/id6444630355)

### Inferences
- Since MyGate already supports Elmeasure meters, a society unhappy with the ELNetPPS app could switch the resident-facing recharge and visibility layer to MyGate without changing meters. It is unclear whether MyGate exposes interval data or per-deduction ledgers, beyond recharges and EB/DG charges.
- The society apps mainly show recharges and invoices. None was found to offer per-interval consumption data export or open APIs for residents.

### Gaps
- No evidence on Nivaata, "Society Notes", "SocietyConnect" or Kalpataru utility modules.
- Whether ADDA or ApnaComplex integrate any specific prepaid meter vendor is unconfirmed.
- MyGate/NoBrokerHood transaction fees on recharges (convenience fees) were not found.

---

## 4. Feature comparison on transparency, commercial model, and vendors explicitly marketing "transparent billing" or raw data access

### Takeaway
Only Qube explicitly markets "100% transparent billing", with hourly EB/DG data and downloadable statements. Xenius and SmartGridSoft market source-switch alerts and low-balance alerts. For raw data access, the realistic route is meters with open Modbus/RS-485 or DLMS ports (HPL, Secure), or platforms that work with multiple meter brands (DwellSMART). No vendor was found offering residents an open API. Per-meter hardware is roughly ₹4,000–12,000 (IndiaMART). Electricity SaaS fees are unpublished; water SaaS benchmarks are ₹45–299/month.

### Cited Findings
Comparison matrix (Y = vendor claims it, ? = not found, N = evidence it is lacking):

| Vendor | EB/DG separate registers | Source-switch alert | Interval/hourly data to resident | Downloadable statement/ledger | In-meter balance (works offline) | Open data (API/Modbus) | Price evidence |
|---|---|---|---|---|---|---|---|
| Elmeasure ELNetPPS | Y | N (reviews) | ? (consumption trend, real-time load) | ? (recharge history) | Y (smart card, set points; inferred from Chennai listing) | ? | ₹3,950–12,000/meter IndiaMART |
| Xenius (Radius) | Y | Y | ? (usage history by source) | N/? (review asks for past bills) | ? | ? | ? |
| Qube | Y (auto DG detect) | Y (with per-unit cost) | Y (hourly EB vs DG, GreenHeights) | Y (downloadable statements) | Y (billing inside meter) | ? (API-driven case study) | ? |
| DwellSMART Wave+ | Y | ? | ? | ? | ? | Multi-brand meters | ~₹5,000/meter |
| SmartGridSoft | Y | ? | ? | ? | ? | ? | ? ; iOS 2.3/5 (8 ratings) |
| Powertrac | Y (auto log of source) | ? | ? | ? | ? | ? | ? |
| HPL meters | Y | – (hardware) | – | – | Y (keypad prepaid) | Y (RS-485 Modbus, DLMS) | ? |
| Secure Liberty 370 | Y | – | – | – | Y (pay-as-you-go) | ? | ? |
| Genus dual prepayment | Y (source-tariff deduction) | – | – | web vending server | Y (keypad) | ? | ? |

Sources for each cell: [ELNet Play](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid&hl=en_IN), [ELNet v2 App Store](https://apps.apple.com/in/app/elnet-pps-v2-0/id1473555844), [IndiaMART Chennai](https://www.indiamart.com/proddetail/prepaid-energy-meter-15253453491.html), [IndiaMART prepayment meters](https://m.indiamart.com/impcat/prepayment-electricity-meter.html); [Xenius](https://xenius.in/prepaid-electric-metering/), [Xenius SEMS Plus](https://play.google.com/store/apps/details?id=com.xenius.pro&hl=en); [Qube GreenHeights](https://qube.eco/case-studies/greenheights-apartments-transparent-billing), [Qube deck](https://www.qube.eco/deck/Qube%20-%20Plutodale%20Ventures%20Private%20Limited.pdf), [Qube FF21](https://qube.eco/case-studies/ff21-api-driven-energy-platform); [DwellSMART](https://dwellsmart.co.in/), [IndiaMART DwellSMART](https://www.indiamart.com/proddetail/prepaid-energy-meter-14986333830.html); [SmartGridSoft](https://smartgridsoft.in/home/download), [App Store Smart GridSoft](https://apps.apple.com/us/app/smart-gridsoft/id6444630355); [Powertrac](https://powertracindia.com/prepaid-meter/); [HPL RS-485](https://www.hplindia.com/product/meters/smart-prepaid-metering-solution-with-rs-485-communication/); [Secure Liberty 370](https://www.securemeters.com/product/smart-prepayment-electricity/liberty-370-dual-register/); [Genus](https://www.indiamart.com/proddetail/dual-prepayment-solution-22194587130.html)

- Buyer-guide checklist items surfaced: whether the meter accepts tokens from other vendors or only a proprietary platform (lock-in risk), and the battery-backup risk ("died after 18 months, lost all history"). The sourcing of these guides is unclear, so treat as anecdotal — [Alibaba buying guide](https://smartbuy.alibaba.com/buyingguides/prepaid-electric-meter)
- Regulatory leverage on transparency (UP example): residents cited UPERC guidance that maintenance charges cannot be deducted from prepaid meters, and a City Magistrate ordered such deductions withdrawn in 2019 — [Apartment Times](https://apartmenttimes.in/rg-residency-residents-allege-high-handedness-by-aoa-over-maintenance-charges-deducted-from-electricity-meters/)

### Inferences
- For "utmost transparency", the resident's RFP should require: a per-deduction ledger (date/time, source EB/DG, kWh, rate, fixed charge, taxes), hourly or 15-min interval data with CSV export, an EB↔DG switch push alert, a published tariff screen, an in-meter balance display, and Modbus/RS-485 or DLMS access for an independent audit. Qube matches the most of these on paper. HPL/Secure hardware plus an open platform is the DIY route.
- Electricity vendors don't publish SaaS fees. Water vendors' published ranges (₹45–120 per meter/month; ₹149–299 per flat/month) are a reasonable benchmark when negotiating.

### Gaps
- No vendor found that gives residents raw data or API access as a documented feature.
- No independent, non-vendor reviews of Qube, DwellSMART or Xenius in residential apartments.
- Recharge convenience/transaction fees for all vendors are unknown.
- Fixed-charge or "common area" deduction practices per vendor are undocumented.
