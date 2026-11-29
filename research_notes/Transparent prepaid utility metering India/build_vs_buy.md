# Build vs Buy: A Transparent Prepaid Submetering and Billing System (Grid + DG electricity, water, gas) for an Indian Gated Community Running Elmeasure ELNetPPS v3.0

Research date: 29 Nov 2026. Prices are in INR and taken from public listings unless marked "estimate". Some hosts (aggsoft.com, manualmachine.com) did not resolve through WebFetch in this session. aggsoft.com was reached through a scraping proxy. manualmachine.com returned a bot-check page, so the full Elmeasure PE5120 manual could not be read. Note on terms used below: "EB" (Electricity Board) means grid supply and "DG" means diesel-generator backup.

## Overall: can the community build its own software on top of the existing Elmeasure meters, or must it replace hardware or vendor?

### Takeaway
A read-only transparency layer on the existing meters is feasible and cheap. The meters speak Modbus RTU over RS485. A third-party map of their EB and DG energy registers is public. A resident has already reverse-engineered the ELNetPPS v3 app API to pull balance, load and EB/DG energy into Home Assistant. Taking over the prepaid billing and relay control without Elmeasure is a different matter: the balance-deduction and recharge path uses proprietary encryption, and no public documentation for it was found. Doing that would mean either negotiating with Elmeasure or replacing the meters. The pragmatic path is overlay plus contract renegotiation, not a rebuild.

### Cited Findings
- Elmeasure's prepaid meters can be networked over RS485 and GSM/GPRS, and recharge data is sent over a secured channel with "Elmeasure encryption" on top — [Elmeasure PE5120 manual (search snippet)](https://manualmachine.com/elmeasure/pe5120/21474467-user-manual); [Elmeasure prepaid brochure on Slideshare](https://www.slideshare.net/Sridharrao60/prepaid-meter)
- A custom Home Assistant integration, published in Jul–Aug 2026, reverse-engineered the API that the ElNetPPS v3 and MyGate apps use. It exposes account balance, live power, supply source (EB/DG), EB/DG/solar energy readings, daily usage and account/meter info. It is unofficial and not endorsed by Elmeasure — [HA community post, 30 Aug 2026](https://community.home-assistant.io/t/elmeasure-prepaid-electricity-meter-integration-for-home-assistant/1023237); [GitHub dreadedlama/elmeasure README](https://github.com/dreadedlama/elmeasure)
- The integration asks the user for an "Elmeasure API Base URL" and gives `http://10.0.1.2:1234` as the example format, which is a private LAN address — [GitHub dreadedlama/elmeasure README](https://github.com/dreadedlama/elmeasure)
- No official public ELNet API or bulk-export documentation was found in searches.
- **User-reported (this community, not independently verified):** the ELNetPPS app has a "server" setting under MyAccount that takes an IP:port or a URL. This community's value is a bare public IP on port 8091, with no domain name. No probing or connection was made to this server as part of this research — [user-provided context via coordinator, Nov 2026]
### Inferences
- **Per-site deployment.** The private-IP example in the GitHub README, together with this community's app setting (a bare public IP:8091 entered per account), strongly suggests that ELNet PPS is deployed as **one server instance per site**, not a single multi-tenant Elmeasure cloud. That instance is either an on-premises PC or server in the community (for example in the FM/BMS room, polling meters over RS485 or GSM) port-forwarded to a public IP, or a vendor-hosted VPS dedicated to the site. Public documentation does not confirm which.
- **Where the data likely lives.** If it is a per-site instance, the authoritative ledger (balances, recharges, tariffs, 15-minute kWh logs) sits in that instance's database. Its engine is unknown; Windows/SQL Server is common for Indian BMS software, but that is a guess.
- **Who controls it.** Whether the facility manager (FM) or RWA controls the server depends on whether it physically sits on community premises and power. If the box is on-prem and community-owned, the RWA has strong practical and contractual leverage to demand a read-only DB user, a nightly export or a documented API: "It is our machine, on our network, holding our residents' data." If it is a vendor VPS, access depends entirely on the contract.
- **First steps.** Ask the FM, in writing: (1) where the 8091 server physically runs and who owns the hardware; (2) who holds admin credentials; (3) the DB engine and backup arrangements; (4) whether Elmeasure accesses it remotely, and how.
- **Security implication.** A bare IP with no domain almost certainly means no publicly trusted TLS certificate, since those are normally issued for domain names. The app therefore probably talks over **plain HTTP**, which is consistent with the `http://` scheme in the reverse-engineered integration's README. If so, resident usernames, passwords, session tokens and balance/consumption data cross the internet unencrypted and could be intercepted on public Wi-Fi or by any on-path network. An internet-exposed admin or billing server on a non-standard port is also a target for credential-stuffing and exploitation of unpatched software. This is not verified, and no testing was done; the community should ask Elmeasure to confirm.
- **Remedies to request from Elmeasure:** TLS on a proper domain, or at minimum a self-signed certificate pinned in the app; not exposing the server directly to the internet (VPN or reverse proxy with TLS and rate limiting); patching and audit responsibilities written into the AMC. A security audit clause belongs in the transparency renegotiation.
- **Implication for the overlay build.** Any community poller should not add a new attack surface. Run it inside the LAN next to the ELNet server, read-only, and never expose its credentials. It must not be built by scanning or probing the vendor server without written authorisation, because that could breach the AMC and raise legal issues under the IT Act.
- Building a resident-facing transparency app is a weekend-to-weeks project. Building a replacement prepaid billing system is a multi-month, safety-critical project, and it probably needs new meters or vendor cooperation.

### Gaps
- It is not confirmed whether this community's ELNetPPS v3.0 server (user-reported as a bare public IP on port 8091) is an on-prem box or a vendor-hosted VPS. Nor is it confirmed whether it uses TLS. No public Elmeasure documentation on ELNet server architecture, ports or database was found.
- It is not confirmed whether Elmeasure meters accept third-party recharge or relay commands. No public spec for the encrypted recharge protocol was found.

## Data access to existing Elmeasure meters: protocols, register maps, cloud API, bus contention, and where the prepaid logic lives

### Takeaway
The meters use Modbus RTU over RS485, holding registers, 32-bit big-endian floats. A third-party map of 27 registers (V, A, W, PF, VA, frequency, Wh EB, Wh DG) is public, but it lists no balance or relay registers. Prepaid logic is split between meter and server. The meter has two latching relays, separate EB/DG energy registers and separate EB/DG load limits. The software (ELNet PPS) runs the tariffs, fixed and maintenance charges, daily deductions, grace thresholds and holiday/night cutoff prevention. The EB-or-DG source is selected through meter-to-PC communication. Modbus RTU allows only one master, so a community gateway cannot poll the same RS485 bus alongside ELNet without an arbitrator or a protocol-aware splitter.

### Cited Findings
- AggSoft's map for "Elmeasure Prepaid 1P, Prepaid 3P" lists Modbus RTU, 4xxxx addressing, function 3 (holding registers), big-endian, every value a 32-bit float, 27 registers. Offsets: 100–106 Watts total/R/Y/B; 116–122 PF; 124–130 VA; 132–146 voltages; 148–154 currents; 156 frequency; **158 = Wh EB (or VAh EB)**; **166 = Wh DG (or VAh DG)**. No balance, credit, relay-state or tariff registers appear in the map — [AggSoft Elmeasure Modbus maps](https://www.aggsoft.com/modbus-data-logging/elmeasure.htm)
- The PE5120/PE5121 manual's table of contents includes an RS485 communication section, an "RS485 with Aggregator" option and a communication register map. Its contents could not be read — [manualmachine PE5120 (search snippet)](https://manualmachine.com/elmeasure/pe5120/21474467-user-manual)
- On-meter features listed in the Elmeasure brochure: 2 separate energy registers for EB and DG ("EB or DG source is selected by data communication between meter and PC"); separate DG/EB load limits for tripping; two latch relays for connect/disconnect; buzzer on low credit or overload; anti-tamper "as per Indian standards"; direct measurement up to 100 A (3-phase); optional gas and water meter integration; remote display unit — [Elmeasure prepaid brochure](https://www.slideshare.net/Sridharrao60/prepaid-meter)
- Software-side features in the same brochure: monthly fixed charges by kVA/kW; maintenance charges by area or fixed; "Prepaid is a plan that deducts usage charges and any fixed charges from account balance each day"; 2 SMS/email alerts before tripping; holiday and night-time cutoff prevention; EB/DG grace thresholds; kW/kWh logging every 15 minutes; wrong-recharge reversal entries — [Elmeasure prepaid brochure](https://www.slideshare.net/Sridharrao60/prepaid-meter)
- Modbus RTU is single-master. Two masters on one RS-485 segment corrupt frames (bad CRCs, timeouts, possible bus lockup). Options are hardware bus arbitrators (ICP DAS tSH-725, ADFweb HD67146, Calta PLC09), a protocol-aware gateway that splits the bus (for example Anybus X-gateway AB7899), or migration to Modbus TCP. These come from vendor blogs, so treat the specifics with caution — [Industrial Monitor Direct: multi-master collisions](https://industrialmonitordirect.com/blogs/knowledgebase/resolving-modbus-rtu-multi-master-collisions-with-bus-arbitrators); [HMS community](https://support.hms-networks.com/hc/en-us/community/posts/15313379839506-Modbus-RTU-with-SCADA-master-connected)
- ELNetPPS v3.0 app (Elmeasure India / seller Elecon Measurements Pvt Ltd) shows recharge history, complaints, consumption trend, real-time load and device status. Its release notes include "Implemented Razorpay" (v5.6, Feb) and "PhonePe has been implemented" (v5.2, Jan 2025). One review reports inconsistent trends, missing days and a non-working complaint tab — [App Store ElNetPPS v3.0](https://apps.apple.com/us/app/id1538909940)
- Other reviews mention unannounced login charges, credentials stopping working, and confusion from 3 versions of the app being listed — [App Store ElNet PPS listings (search summary)](https://apps.apple.com/in/app/elnet-pps/id1254835471)

### Inferences
- **Where the balance lives.** The brochure describes the software as deducting charges from the balance "each day" and selecting the EB/DG source over meter-to-PC communication. That suggests the authoritative ledger (balance, tariffs, fixed charges) lives in ELNet. The meter enforces load limits and relays, and probably holds a local credit or disconnect state pushed by the server. This is not confirmed. In practice, a server or communication failure may either freeze deductions or trigger disconnections, depending on firmware. Ask Elmeasure explicitly.
- **Read-only access paths, least to most intrusive:**
  (a) the app/cloud API (already reverse-engineered, gives per-flat data with each resident's own credentials);
  (b) an official export or read-only DB view from the ELNet server;
  (c) a Modbus TCP/RTU read through a vendor-sanctioned gateway or aggregator;
  (d) a bus arbitrator on the RS485 trunk.
  Option (d) risks disrupting billing communication and probably breaches the AMC, so do not do it unilaterally.
- Reading registers 158 and 166 every 15 minutes per meter would independently verify EB and DG kWh. That covers most of what residents dispute (units consumed versus money deducted).
- The AggSoft map is third-party. Confirm register addresses against Elmeasure's own communication manual before relying on them.

### Gaps
- There is no public register map for balance, recharge, relay status, tariff or load-limit registers, and no public spec for the "Elmeasure encryption" recharge path.
- It is unknown whether the community's AMC contract claims ownership of consumption data or forbids third-party access. The actual contract needs reviewing.
- The default RS485 baud rate and parity for Elmeasure prepaid meters could not be read (the full manual was inaccessible).

## Architecture options for an overlay or from-scratch system

### Takeaway
There are three tiers. (1) An overlay "audit" dashboard reads existing data (API or Modbus) into a time-series DB and shows residents raw units, tariff and deductions. Building and running it is cheap and low risk. (2) A parallel audit metering network uses new Modbus meters per flat, cheap RS485-to-Ethernet/MQTT gateways (about ₹2,000–3,000 each), an open-source IoT platform, a DB and a ledger. (3) A full replacement adds prepaid ledger, payment gateway and relay control, which turns the community into a safety-critical utility operator.

### Cited Findings
- Waveshare RS485-to-Ethernet Modbus/MQTT gateways retail in India at roughly ₹2,000–3,000. Examples: Hubtronics RS485 to ETH (B) ₹2,298 incl. GST; Robocraze PoE version ₹2,039 incl. GST (PoE-C ₹2,399); Evelta ₹2,395 ex-GST for 1–9 units falling to ₹2,155.50 at 50+; Evelta WiFi+Ethernet Modbus gateway ₹2,885 ex-GST. A non-Waveshare industrial "RS485 Modbus RTU Ethernet IoT Gateway" lists at ₹15,999 on IndiaMART. Snapshot listings, late 2026 — [Hubtronics](https://hubtronics.in/wvshare/rs485-to-eth-b-waveshare?page=70); [Robocraze](https://robocraze.com/products/waveshare-rs485-to-rj45-ethernet-industrial-serial-server-with-poe-functionoptional); [Evelta](https://evelta.com/rs485-to-ethernet-converter); [IndiaMART](https://m.indiamart.com/proddetail/rs485-modbus-rtu-ethernet-iot-gateway-2855664887688.html)
- LoRaWAN on owned infrastructure typically has no per-device connectivity charge, unlike per-SIM cellular (NB-IoT/4G) — [Tata Communications water metering](https://iot.tatacommunications.com/product/water-metering)
- Razorpay (standard): 2% platform fee + 18% GST (effective 2.36%), no setup fee or AMC. New merchants activated on or after 1 Jul 2026 get 0% platform fee for up to ₹5 lakh GMV or 90 days — [Razorpay blog: 0% offer 2026](https://razorpay.com/blog/razorpay-0-percent-platform-fee-offer-90-days-new-merchants-2026/); [Razorpay pricing explained](https://razorpay.com/blog/razorpay-payment-gateway-pricing-explained/)
- UPI MDR changed on 15 Oct 2026. Person-to-merchant UPI payments above ₹2,000 carry 0.4% MDR, capped at ₹300 for transactions of ₹75,000 or more. Payments of ₹2,000 or less stay at zero MDR. Some sectors pay a flat ₹5. Reports differ on small-merchant treatment. The government notified this on 14 Sep 2026 and NPCI issued its circular on 15 Sep 2026 — [Business Today, 15 Sep 2026](https://www.businesstoday.in/personal-finance/story/upi-mdr-of-0-4-on-transactions-above-rs2000-from-october-15-what-you-need-to-know-555709-2026-09-15); [YourStory, Sep 2026](https://yourstory.com/2026/09/govt-sets-04-fee-on-upi-merchant-payments-above-rs-2000-caps-charge-at-rs-300); [Policy Edge](https://www.policyedge.in/p/india-sets-04-upi-merchant-fee-above-2000). Note that one Razorpay post written before this change still says UPI P2M is zero MDR — [Razorpay UPI MDR explainer](https://razorpay.com/blog/upi-mdr-for-merchants-in-payment-gateway-explained/)

### Inferences
- **Recommended Tier-1 architecture (estimate):**
  - Poller: Python or Node-RED, using the reverse-engineered API or an official export.
  - Message bus: MQTT (Mosquitto).
  - Storage: TimescaleDB or InfluxDB.
  - Ledger: Postgres, with an append-only ledger table that is hash-chained (each entry carries the hash of the previous one) or published daily.
  - Front end: Grafana or a simple web/PWA showing per-flat EB kWh, DG kWh, tariff applied, fixed charges and the balance delta per day.
  - Reconciliation job: flags any day where money deducted ≠ (EB kWh × EB rate + DG kWh × DG rate + fixed).

  This needs no relay control and no payment handling, so a bug cannot cut anyone's power.
- **Tier-2 trick:** EB/DG changeover usually happens at tower or community level. A single audit meter per flat, plus one source-status signal per tower (a DG-running contact into a gateway digital input), is enough to split EB and DG consumption by timestamp. Dual-source meters per flat are not needed for auditing. Unverified, and it depends on the site's wiring.
- **Tier-3 requirements:** prepaid relay control must fail safe. Relays latch "on" when communication is lost. There must be grace credit, no disconnections at night or on holidays (as Elmeasure already implements), and a human-approved disconnection queue.
- **Payment design:** recharges are typically ₹1,000–5,000. From 15 Oct 2026, UPI recharges above ₹2,000 attract 0.4% MDR on top of any PG platform fee. Razorpay's standard 2% platform fee would dominate costs. For a community running its own PG account, negotiate rates or use direct UPI QR/collect into the RWA account to minimise fees. This is an inference; check current MDR rules for RWAs and utilities. Bharat BillPay onboarding as a biller is probably overkill for a single community (not researched in depth).

### Gaps
- No verified Indian price was found for NB-IoT or 4G prepaid submeters, or for LoRaWAN electricity submeters.
- Cashfree, PayU and Bharat BillPay biller onboarding costs for an RWA were not researched.

## Open-source building blocks: fit and gaps for prepaid utility billing

### Takeaway
The data-acquisition and visualisation stack is mature and free: Modbus pollers, Node-RED, MQTT, Home Assistant, ThingsBoard CE, InfluxDB/TimescaleDB, Grafana, ChirpStack. Proven open-source prepaid utility billing (a ledger with tariffs, EB/DG split, fixed charges, grace and disconnection workflow) does not exist off the shelf. Lago (AGPLv3) offers usage-based billing with prepaid credits and wallets, but it is built for SaaS and would need adapting. Expect to write the tariff and ledger logic yourself.

### Cited Findings
- Lago is open source under AGPLv3 and can be self-hosted. Its open-source edition includes usage metering, prepaid credits and wallet top-ups. Some features (for example automatic dunning) are Premium only — [Lago GitHub](https://GitHub.com/getlago/lago); [Lago README](https://raw.githubusercontent.com/getlago/lago/main/README.md); [Orb blog on Lago pricing (third-party)](https://www.withorb.com/blog/lago-pricing)
- Home Assistant already has a working (unofficial) Elmeasure integration that exposes balance, EB/DG energy and supply source — [GitHub dreadedlama/elmeasure](https://github.com/dreadedlama/elmeasure)
- Generic Modbus logging of Elmeasure prepaid registers is possible with off-the-shelf tools (AggSoft's commercial logger, browser-based reading over a USB-RS485 adapter) — [AggSoft](https://www.aggsoft.com/modbus-data-logging/elmeasure.htm)

### Inferences
These come from background knowledge and were not verified in this session. Re-check licences before committing.
- ThingsBoard Community Edition is Apache-2.0, has Modbus/MQTT gateways, dashboards, a rule engine and multi-tenant "customer" accounts. It is a good fit for per-flat dashboards. Billing is not included.
- OpenEMS is an energy-management system for batteries, PV and EV charging. It is a poor fit for multi-tenant billing.
- emoncms/OpenEnergyMonitor is good for single-home monitoring and CT clamps. It is weak on multi-tenant billing.
- Node-RED is Apache-2.0 and ideal for Modbus-to-MQTT glue.
- ChirpStack is MIT-licensed and fits only if LoRaWAN water or electricity meters are adopted.
- Gurux DLMS libraries are GPL with a commercial option. They are relevant only if DLMS/COSEM meters (for example IS 16444 smart meters) are bought. Elmeasure prepaid meters appear to use Modbus, not DLMS.
- Kill Bill is Apache-2.0 subscription billing. It is heavyweight for this purpose.
- Odoo has invoicing but no prepaid-meter module of note.
- "OpenUtility": no credible project of that name was found.
- A small custom Postgres ledger (roughly 10 tables) is likely simpler than bending Lago or Kill Bill to EB/DG tariffs with daily fixed charges.
- AGPL (Lago, Grafana) is fine for internal or community use, but any modifications offered to users over a network must be published. That aligns well with a transparency goal.

### Gaps
- No open-source project was found that is built specifically for Indian apartment prepaid EB/DG billing. There may be small GitHub projects that searches did not surface.

## Hardware costs in India (2025–2026), and per-flat installed cost range

### Takeaway
List prices, late 2026:
- Modbus single-phase submeter (Eastron SDM120-Modbus): about ₹4,200–5,000.
- Dual-source EB/DG prepaid meter: about ₹4,130–7,500 for typical listings, up to ₹17,500.
- Non-prepaid dual-source meter: about ₹3,450–4,500.
- RS485-to-Ethernet gateway: about ₹2,000–3,000, shared across roughly 16–32 meters.
- LoRaWAN smart water meter: about ₹15,000 (25 mm) on IndiaMART.
- Basic water meters: ₹600–3,000.
- Non-LoRa smart water meters: about ₹4,000–5,000 plus ₹500–1,000 installation.

Estimated installed cost per flat, electricity only, before GST and labour (estimate):
- Parallel audit meter: about ₹5,000–8,000.
- Full prepaid replacement: about ₹7,000–12,000.

### Cited Findings
- Eastron SDM120CT-Modbus (single phase, 50A/0.1V CT): ₹4,200/piece, Spectrum Technology, Ambala (IndiaMART). A separate SDM120 listing shows ₹5,000 but its specs say 4–20 mA, so verify the variant — [IndiaMART digital energy meter category](https://m.indiamart.com/impcat/digital-energy-meter.html); [Aajjo listing](https://www.aajjo.com/product/lcd-single-phase-two-wire-din-rail-energy-meter-model-namenumber-sdm120-in-ambala-spectrum-technology)
- The SDM120-Modbus is a single-phase 2-wire 120/230 V meter with RS485 Modbus — [Eastron SDM120 datasheet](https://cdn.shopify.com/s/files/1/0418/3749/4423/files/Eastron_SDM120_Sereis_Electricity_Meters_Datasheet.pdf)
- An Eastron SDM630 Modbus V2 is listed on IndiaMART. The price was not captured in the snippet — [IndiaMART SDM630](https://m.indiamart.com/proddetail/sdm630-modbus-v2-multi-function-power-analyser-20395205191.html)
- ABB India's online shop lists M1M Modbus meters. Prices were not captured — [ABB shop M1M 12 Modbus](https://shop.in.abb.com/1syg207581r4051/m1m-12-modbus-multi-function-meter.html)
- Dual-source prepaid meters on IndiaMART: ₹6,500 (Dual Source Pre-Payment Meter); ₹6,750 (ECS prepaid dual-source); ₹7,500 (60 A three-phase prepaid dual source); ₹4,130 (prepaid dual source, 3-phase); ₹17,500 (ECS dual source EB/DG mains meter). Non-prepaid dual source: Schneider EM6438 about ₹3,500–4,500; HPL dual-source ₹3,450. These are seller listings, not quotes — [IndiaMART prepayment electricity meter](https://m.indiamart.com/impcat/prepayment-electricity-meter.html); [IndiaMART dual source energy meter](https://m.indiamart.com/impcat/dual-source-energy-meter.html); [Electrical Controls & Switchgears](https://m.indiamart.com/electricalcontrolswitchgears/dual-source-dg-mains-meter.html)
- Water meters:
  - LoRaWAN smart water meter, ₹15,000/piece (25 mm, residential); 50–80 mm ₹20,000 (IndiaMART, Mutech Automation) — [IndiaMART Mutech](https://m.indiamart.com/mutech-automation/water-meter.html)
  - Chinese manufacturer blog: DN15 LoRaWAN ultrasonic meter $30–200 depending on volume and duties (marketing content) — [FB-Meter blog](https://www.fb-meter.com/News/Industry-News/DN15-Residential-LoRaWAN-Ultrasonic-Water-Meter-Price-in-India.html)
  - Typical apartment water meter ₹600–3,000; smart meters ₹3,999–4,999 plus ₹500–1,000 installation — [NoBrokerHood water meters](https://www.nobrokerhood.com/blog/water-meters-in-apartments/); [NoBrokerHood water meter for apartment](https://www.nobrokerhood.com/blog/water-meter-for-apartment/)
- One Bengaluru society reported a 40% drop in water consumption after metering, with bills falling from about ₹1,250 to ₹800 per apartment per month — [Analytics India Mag](https://analyticsindiamag.com/iot-based-meter-helps-bengaluru-residents-reduce-water-wastage/)
- Kamstrup case study: Amisha Apartments, Mumbai, moved from a flat rate to per-apartment water billing, billed quarterly — [Kamstrup](https://kamstrup.com/en-en/customer-references/submetering/amisha-apartments)

### Inferences
These are estimates, before GST.
- **Parallel audit meter per flat:** SDM120 at ₹4,200 + DIN enclosure/MCB/wiring and electrician labour at about ₹800–2,500 + gateway share at about ₹100–200 (₹2,300 per 16–32 meters) ≈ **₹5,100–7,000 per flat**. For about 300 flats, roughly ₹15–21 lakh.
- **Full prepaid replacement:** dual-source prepaid meter at about ₹4,100–7,500 + installation + gateways, or GSM modules ≈ **₹6,000–10,000+ per flat**. Add water metering at ₹1,500–15,000 per inlet (many flats have 2–4 inlets, which multiplies the cost).
- Water is often the costlier part because of multiple inlets per flat. Pulse-output mechanical meters with a shared reader are cheaper than LoRaWAN ultrasonic meters.
- Replacing working, already-paid-for Elmeasure meters to gain transparency is likely poor value compared with an overlay plus a contract change.

### Gaps
- No captured prices for Selec, Schneider (non-dual), L&T/Larsen single-phase Modbus meters, SDM630, NB-IoT electricity meters, or gas meters (PNG submetering is normally the gas utility's own meter, not RWA-owned). Treat these as quote-required.
- No verified installation labour rates.

## Software build effort, ongoing ops costs, and comparison to vendor SaaS fees

### Takeaway
Estimates only; no published Indian benchmarks were found.
- Read-only transparency dashboard: about 1 developer, 4–8 weeks part-time.
- Audit-metering system with ledger reconciliation: about 2 people, 3–4 months.
- Production prepaid billing with payments and relay control: 3–5 people, 6–12 months, plus 24×7 on-call afterwards.

Ops costs are dominated by payment fees (Razorpay standard 2% + GST; UPI 0.4% MDR above ₹2,000 since 15 Oct 2026) and by people, not hosting. No published per-flat SaaS fee for Elmeasure or similar vendors was found.

### Cited Findings
- Razorpay standard domestic pricing is 2% + 18% GST, effectively 2.36% — [Razorpay pricing explained](https://razorpay.com/blog/razorpay-payment-gateway-pricing-explained/)
- UPI P2M above ₹2,000 carries 0.4% MDR from 15 Oct 2026, capped at ₹300 from ₹75,000 — [Business Today](https://www.businesstoday.in/personal-finance/story/upi-mdr-of-0-4-on-transactions-above-rs2000-from-october-15-what-you-need-to-know-555709-2026-09-15)
- MyGate says it has partnered with meter vendors including Crystal, Elmeasure and Radius for prepaid meter recharge — [MyGate blog: prepaid meter](https://mygate.com/blog/feature-in-focus/prepaid-meter-2/)
- Vendor brochures describe "monthly fixed charges" and "maintenance charges based on area or fixed" as configurable billing items. These are tariff items the community sets, not the vendor's SaaS fee — [Elmeasure brochure](https://www.slideshare.net/Sridharrao60/prepaid-meter)
- No source gave a per-flat monthly vendor/AMC fee for EB/DG prepaid systems — [search summary; NoBroker forum](https://nobroker.in/forum/can-i-install-prepaid-electricity-meter-for-tenant)

### Inferences
These are estimates; validate with quotes.
- **Effort, MVP (read-only):** API poller, TimescaleDB, Grafana or simple web app, and a daily reconciliation report. 1 senior developer, roughly 100–200 hours. Cost about zero if volunteered, or about ₹1–3 lakh if contracted.
- **Effort, production prepaid:** device layer (Modbus/GSM, retries, firmware quirks); tariff engine (EB/DG rates, slabs, fixed charges, DG fuel pass-through); double-entry ledger; payment integration with reconciliation, refunds and failed-payment handling; relay workflow with safeguards; resident app (Android/iOS/PWA); admin console; audit logs; backups; DPDP-compliant data handling. Roughly 3–5 people × 6–12 months ≈ 18–60 person-months. At Indian contract rates of about ₹1–2 lakh per person-month, that is about ₹20–100 lakh. This is well beyond a volunteer project.
- **Monthly ops (Tier 1–2):** a small VPS or managed Postgres at roughly ₹2,000–8,000/month; SMS (DLT-registered) at roughly ₹0.15–0.30 per SMS; domain and backups minor. These are typical market ranges and were not verified in this session.
- **Payment cost example:** a 300-flat community recharging an average of ₹3,000/month is about ₹9 lakh/month. At an effective 2.36% that is about ₹21,000/month, or ₹2.5 lakh/year, in PG fees. Whoever holds the PG account (vendor or RWA) bears this or passes it on. Ask Elmeasure whether a convenience fee is charged to residents.

### Gaps
- No verified AMC or SaaS per-flat fees for Elmeasure, Crystal, Radius or other Indian vendors. These need to be pulled from the community's contract or from vendor quotes.
- No Indian case studies of RWAs that built their own prepaid billing were found.

## Risks: reliability, liability, BIS/legal metrology, data security, long-term operation, governance

### Takeaway
The biggest risks of a self-built system are wrongful disconnection from software bugs, billing disputes that land on volunteer developers, and volunteer burnout. Meters used for billing should be BIS-certified (IS 13779 for AC static watt-hour meters is a mandatory-certification standard). Hobbyist DIN-rail meters may not carry BIS marks. Legal clarity on RWA submeter billing comes mostly from commercial blogs; no regulatory text was found in this research.

### Cited Findings
- IS 13779:2020 (AC static watt-hour meters, Class 1 and 2) is listed by BIS with mandatory certification. It replaced IS 13779:1999 — [BIS IS 13779 details](https://www.services.bis.gov.in/php/BIS_2.0/bisconnect/knowyourstandards/Indian_standards/isdetails/MjU2MjI=); [BIS implementation guidelines](https://services.bis.gov.in/tmp/Guidelines_for_implementation_IS_13779_merged_I7iN_2021-04-01.pdf)
- IS 16444 (Part 1):2015 covers direct-connected AC smart meters. BIS has a scheme of inspection and testing for it (Dec 2018) — [BIS CMD3 SIT](https://services.bis.gov.in/tmp/CMD3_SIT_Revised_04122018.pdf); [IS 16444](https://services.bis.gov.in/tmp/IS_16444_24012018.pdf)
- Commercial sources state that submetering is legal in India. These are not regulatory texts — [SolarSquare: sub meter price](https://www.solarsquare.in/blog/sub-meter-price/?amp=1); [NoBroker: electric sub meter](https://www.nobroker.in/blog/electric-sub-meter)
- Elmeasure states its meters have anti-tamper features "as per Indian standards" — [Elmeasure brochure](https://www.slideshare.net/Sridharrao60/prepaid-meter)
- Reverse-engineered integrations are unsupported and may break if the vendor changes its backend — [GitHub dreadedlama/elmeasure](https://github.com/dreadedlama/elmeasure)
- Vendor software quality is itself a risk: review reports include missing trend days and a broken complaint tab — [App Store ElNetPPS v3.0](https://apps.apple.com/us/app/id1538909940)

### Inferences
- **Reliability.** Any self-built relay control must default to "power on" when software or communication fails. Disconnection should never be triggered by a single automated path. Keep Elmeasure's existing safeguards (night/holiday cutoff prevention, grace thresholds) as requirements. A read-only overlay carries none of this risk.
- **Liability.** If the RWA runs billing itself, it becomes the party residents dispute with. That brings consumer-forum exposure and handling of funds in the RWA account, which has GST and accounting implications. Get advice from a CA and a lawyer; state electricity rules on RWA single-point supply and DG charge pass-through are covered by other researchers.
- **Metrology.** For billing-grade data, prefer BIS IS 13779-certified meters. Eastron SDM120 imports may lack BIS certification (not verified). They are fine for an "audit / indicative" role, but risky as the primary billing meter in a dispute.
- **Data security and privacy.** Per-flat 15-minute load profiles reveal occupancy patterns. Collecting and storing them needs consent, access control and a retention policy (India's DPDP Act regime; not researched here). The reverse-engineered API uses each resident's own credentials. A community-wide poller would need either all residents' consent or official vendor access.
- **Who operates it long term.** Single-volunteer systems fail when that person moves out. Mitigations:
  - keep scope read-only;
  - open-source the code;
  - document it;
  - require at least 2 maintainers;
  - budget a paid AMC with a local IT firm if Tier 2–3 is pursued.
- **RWA governance.** Transparency tooling should be approved by the managing committee or general body. Contract changes with Elmeasure must go through the RWA, not individual residents.

### Gaps
- Not verified whether Elmeasure's prepaid models, or Eastron SDM120s sold in India, carry BIS IS 13779 certification.
- Not researched: whether the Legal Metrology (Packaged Commodities / Weights & Measures) rules require stamping or verification of submeters used by RWAs. The state-level regulation of RWA resale of electricity and DG billing is covered by other researchers.

## Hybrid options: keep the vendor, demand data or a read-only API, deploy a parallel audit dashboard, negotiate transparency clauses

### Takeaway
The best risk-to-benefit path is hybrid. Keep Elmeasure for metering, relays and recharge. Contractually demand (a) a monthly or daily per-flat export of EB kWh, DG kWh, tariffs applied, fixed charges and every deduction and recharge, and (b) a documented read-only API, or sanctioned Modbus TCP read access through their aggregator. Meanwhile, build a resident-run audit dashboard on that data. Independent check meters on a sample of flats (or at tower DG and EB feeders) can verify totals without touching the vendor's bus.

### Cited Findings
- Official ELNet already logs kW/kWh every 15 minutes and records EB/DG kWh, balance and wrong-recharge reversals. The data the community needs already exists in the vendor system — [Elmeasure brochure](https://www.slideshare.net/Sridharrao60/prepaid-meter)
- Residents can already pull balance, live power, supply source and EB/DG energy through the app API (unofficially) — [GitHub dreadedlama/elmeasure](https://github.com/dreadedlama/elmeasure)
- Elmeasure meters expose EB and DG Wh as Modbus holding registers (offsets 158 and 166), which a sanctioned read-only poll could capture — [AggSoft map](https://www.aggsoft.com/modbus-data-logging/elmeasure.htm)
- Multi-master RS485 requires arbitration hardware or a bus splitter. Adding a second poller to the vendor's bus without coordination will cause communication failures — [Industrial Monitor Direct](https://industrialmonitordirect.com/blogs/knowledgebase/resolving-modbus-rs-485-multi-master-bus-contention)

### Inferences
- **Transparency clauses to negotiate** (draft list):
  1. Community owns all consumption, recharge and ledger data. Vendor must supply it in CSV/JSON on request and on contract exit.
  2. A documented read-only REST API, or a DB read replica, with an SLA. If the per-site ELNet server (user-reported at public IP:8091) is on community premises, ask for a read-only DB account or a nightly export to an RWA-controlled location.
2a. Security: TLS on the resident app/API endpoint, no direct internet exposure of the billing server, patching and audit duties, and breach notification.
  3. Published tariff configuration: EB rate, DG rate, fixed and maintenance charges, and the date of every change, visible to residents.
  4. Per-flat daily statement: opening balance + recharges − (EB kWh × rate) − (DG kWh × rate) − fixed = closing balance.
  5. Audit right: annual meter accuracy testing on a sample, and access to raw 15-minute logs.
  6. A disconnection policy with notice and grace credit, plus logs of every relay operation.
  7. Disclosure of payment gateway fees or convenience fees.
  8. Exit and portability: Modbus register map and recharge-protocol documentation, or escrow, so the community is not locked in if the vendor exits.
- **Audit metering options, from cheapest up:**
  - Tower-level EB and DG feeder meters, plus the DG fuel log. This verifies that Σ(flat DG kWh) is consistent with DG generation and that the DG tariff is a fair pass-through of fuel and maintenance cost. It is often the main source of disputes.
  - Sample check meters (an SDM120 in series on 5–10% of flats).
  - Full parallel metering.
  - Non-intrusive CT clamps (for example emonPi-style) are indicative only and not billing-grade.
  - Reading the meter display by camera/OCR is possible but fragile.
  - No evidence was found of a usable optical port on Elmeasure prepaid meters.
- **Phasing:**
  1. Month 0–1: use the API integration for willing residents, plus a reconciliation spreadsheet or dashboard.
  2. Month 1–3: RWA negotiates an official export or API and the transparency clauses.
  3. Month 3–6: install tower-level EB/DG audit meters.
  4. Consider full replacement only at contract renewal or meter end-of-life, and then through an RFP that requires open data and documented protocols.

### Gaps
- No public examples were found of Indian RWAs successfully negotiating API access from Elmeasure or similar vendors.
- No information was found on Elmeasure's willingness or pricing for data-export or API add-ons. This needs a direct enquiry.
