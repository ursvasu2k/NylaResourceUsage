# ELNetPPS v3.0 (Elmeasure): how the system works, and what users complain about

Research date: 29 Nov 2026. Method note: play.google.com, apps.apple.com and manual-mirror sites could not be fetched directly from this environment, so pages were read through a scraping service (Firecrawl, via Composio). Google Play reviews came from a review API (GetAnyAPI): 146 unique reviews, drawn from the 100 "newest" and the 100 "most relevant" (with overlap). The API returned rating and text, and app version for the "most relevant" set, but **no review dates**. "Verified" below means read on the primary page. "Inference" means my reasoning.

## Q1. Hardware, communication, and where the balance is computed

### Takeaway
ELNetPPS is the resident app on top of Elmeasure's PE5120-P (3-phase) and PE5121-P (1-phase) dual-source (EB+DG) prepaid meters. These are whole-current 10/60 A meters with a built-in latching relay, RS-485 Modbus RTU or LoRa, and a site-level ELNet PPS server or head-end that the app reaches by IP and port. The prepaid credit register sits **in the meter itself**. The meter decrements the credit as energy is used and trips its own relay, so disconnection does not depend on the server or the app being up. Recharges, tariff changes and remote on/off have to be pushed down from the head-end.

### Cited Findings
- **Meter models (verified):** Elmeasure's Prepaid/Postpaid Meters page lists PE 5120-P ("Three Phase Dual Source Prepaid Meter, Class 1.0"; catcodes PE5120P14000, PE5120P1160E, PE5120P11800, PE5120P11000, PE5120P14600, PE5120P1460D, PE5120P11600) and PE 5121-P ("Single Phase Dual Source Prepaid Meter"; catcodes PE5121P11600, PE5121P1160D, PE5121P14600). It also lists PE5121P116P0 as a "Single Phase Dual Source Post Paid Meter" — [Elmeasure prepaid/postpaid meters](https://www.elmeasure.com/utility-revenue-meters/prepaid-postpaid-meters)
- **Specs (verified, same page):**
  - Class 1.0 per IS 13779 / IS 15884 / IEC 62052-11
  - Whole current 10/60 A, true RMS with 1 s update, 4-quadrant power and energy
  - 1-row 6-digit 7-segment LED display, IP51
  - Comms: "LoRa Communication with External Antenna & RS 485", protocol Modbus RTU
  - "Load Control for Power Connect / Disconnect, Over Voltage, Over kVA"
  - The page also claims multi-source (Utility, Genset, Solar: dual and tri-source) and "Remote load control: On-demand connect / disconnect from the head-end system (HES)"
  - Also claimed: auto-disconnection when prepaid credit expires, emailed monthly invoices, and low-credit SMS alerts — [Elmeasure](https://www.elmeasure.com/utility-revenue-meters/prepaid-postpaid-meters)
- **Balance computed on the meter (verified, PE5120/PE5121 user manual UM/SWHM/V3/0115, p.15):** "Meter measures electrical energy consumed and decrements the available credit register in accordance with the energy consumption-KWh or kVAh. The available credit register is incremented as and when payment is made. Meter continuously calculates the balance credit against the consumption. As the balance credit decreases beyond the pre-defined level, a switch (latching relay) is used to disconnect the supply to the load." — [PE5120 manual p.15 (manualshive mirror)](https://manualshive.com/ru/manual/elmeasure/pe5120/2394250?page=15)
- **Overload logic, separate for EB and DG (verified, manual p.15):** a kVA limit can be set separately for EB and DG. If load goes over the limit, the meter disconnects for 1 minute (programmable), reconnects, and checks again. If load is still high it trips for a second, programmable delay, and this repeats with different delays until load drops. Optional per-phase DG enable (R, Y, B, RYB or no DG) "can avoid ACCL to individual houses". The meter also trips the load on over-voltage — [manual p.15](https://manualshive.com/ru/manual/elmeasure/pe5120/2394250?page=15)
- **Configuration (verified, manual p.15–16):**
  - Modbus RTU, 9600 baud default (user-settable 1200–19200)
  - Front-panel SETUP mode with a factory default programming password, and a separate default password for "Wi-Fi reset", so some variants carry a Wi-Fi module
  - The RTC is set from the panel — [manual p.16](https://manualshive.com/ru/manual/elmeasure/pe5120/2394250?page=16)
- **Recharge model (search-snippet only, mirror not directly readable):** "Money based recharging. No separate recharging for EB and DG; Threshold point of kVA separately for EB and DG programmable to the individual customers." The LG+ catalogue mentions optional programmable relay output (up to 2 relays), RS-485 Modbus RTU (RS-232 optional), and display switching by EB/DG input — [manualmachine PE5121 manual](https://manualmachine.com/elmeasure/pe5121/22984845-user-manual) (blocked by a captcha when fetched; text seen only in a search summary)
- **Older generation (2018):** Elmeasure's "3 in 1 Contactless Prepaid Energy Meter" used RF smart cards. The consumer showed the card at the meter for 3 s, and the meter stored units recharged and "disconnects the power supply until the next recharge". It was dual source (EB & DG), Class 1.0, with an "option to integrate process parameters" (water, gas) — [Engineering Review, 10 Oct 2018](https://engmag.in/?p=1090)
- **App connects to a per-site server:** the Play listing says: "Kindly check with your admin to get the IP and Port Number for your meter to get the LIVE data." — [Google Play: ELNetPPS v3.0](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid)
- **Real deployment:** residents are told to enter a public IP address and port (8091) under Settings > Live > IP Address, then log in with the flat number as username and a published common default password, with OTP to the registered mobile — [Aparna Serenity residents' FAQ (Hyderabad)](https://faq.aserenity.workers.dev/). (I am deliberately not reproducing the IP or password here.)
- **Backend lineage:** ELNet is Elmeasure's client-server, PC-based EMS (2014 description). It supports 1–512 meters, up to 8 serial or TCP/IP polling ports, and data acquisition over fibre, Ethernet, RF modems/Ethernet bridges, Ethernet gateways (static IP) and GSM modems. It has a 1–60 min logging interval and Excel/text export — [Engineering Review, Dec 2014](https://www.engmag.in/energy-management-system-elnet-software/)
- **Newer platform:** Elmeasure's residential page now markets "Theiox™ cloud platform" and a "Theiox PPS app" for prepaid/postpaid billing. It also mentions "Smart IO gateways" capturing water pumps and STP runtime, and "society committee reports showing the distribution of common area vs apartment splits" — [Elmeasure Residential Buildings](https://www.elmeasure.com/industries/residential-buildings). Elmeasure's Play developer page lists separate "Theiox", "THEIOX-INSITE" and "Meter ID Writer" apps — [Google Play listing (developer section)](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid)
- **App details:** the Play listing (fetched 29 Nov 2026) shows 2.4 stars, 390 reviews, 1L+ downloads, "Updated on 24 Sept 2026", category Business, and "Data is encrypted in transit". Developer is ELMEASURE (INDIA) PRIVATE LIMITED, KIADB Hardware Park, Bengaluru — [Google Play](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid)
- **App history:** iOS listings exist for ElNet PPS (v1), v1.5, v2.0 and v3.0. Some list the seller as Elecon Measurements Private Limited (Elmeasure's former name). The search summary says v3.0 notes mention adding Razorpay — [App Store v3.0](https://apps.apple.com/us/app/id1538909940), [App Store v2.0](https://apps.apple.com/us/app/id1473555844)

### Inferences
- **Likely architecture:** meters on RS-485 daisy-chains per riser or tower, or a LoRa mesh. These run to a gateway or data concentrator, then to an ELNet PPS / HES server (on-premise or vendor- or facility-hosted) that exposes an API on a public IP:port, then to the app. The app asking for an IP and port means each society, or each facility-management company, runs its own server instance. Uptime, latency and security therefore vary by site. That fits the many "connection error / server down" reviews and one reviewer's "cheap hosting" jibe.
- **Offline behaviour:** the credit register and relay live in the meter, so a flat should keep being metered, and cut at zero balance, even when the server is down. But recharges made while the server or link is down cannot reach the meter. That matches the "recharge pending 2–3 days, no electricity" complaints.
- **Single balance for both sources:** because recharge is money-based, with no separate EB and DG wallets, the meter must hold both an EB and a DG ₹/unit rate and deduct at whichever applies for the active source. If the EB/DG source signal is wrong, the resident is billed at the wrong rate. One review reports the meter "showing on Mains when running on DG".

### Gaps
- No official Elmeasure datasheet found that names the data concentrator or gateway model used with PE5120/5121 in apartments. The datasheet and manual PDFs behind "View Brochures" on elmeasure.com were not retrieved.
- No confirmation of GPRS/4G modules in current meters; only RS-485 and LoRa are listed. Wi-Fi is implied by the manual's "Wi-Fi reset" step.
- Whether "ELNet PPS v3.0" is being superseded by "Theiox PPS" is unclear.

## Q2. Billing logic: tariffs, fixed charges, minimum balance, disconnection, emergency credit, GST, fees

### Takeaway
The facility manager or builder sets the tariffs. Elmeasure's tariff engine supports source-wise ₹/unit rates, slab pricing, and fixed and maintenance charges deducted from the same prepaid balance. Real deployments show the DG rate at about 3.6x the EB rate. They also show a small emergency credit, low-balance SMS thresholds, and "happy hours" with no disconnection overnight. Nothing found shows GST or payment-gateway fees itemised in the app.

### Cited Findings
- **Tariff engine (vendor claim, verified):** "Flexible tariff engine: Fixed & maintenance charges, Slab-wise energy pricing, Source-wise tariffs (Utility vs Genset vs Solar)" — [Elmeasure](https://www.elmeasure.com/utility-revenue-meters/prepaid-postpaid-meters)
- **Fixed charges (Elmeasure-linked SlideShare deck, 2019):** "Prepaid is a plan that deducts usage charges and any fixed charges from account bal[ance]…" — [SlideShare "Prepaid meter"](https://www.slideshare.net/Sridharrao60/prepaid-meter)
- **Real tariff example (verified), Aparna Serenity, Kompally, Hyderabad, managed by Aparna Property Management Services:**
  - Prepaid billing started 05-07-2024, with an emergency credit of ₹200 per meter that is "automatically adjusted on the first recharge"
  - EB is deducted at "Rs. 8.24/- per unit for EB (as per TSSPDCL revised tariff including losses)". DG is "Rs. 30.00/- per unit for DG (will vary depending on load and running hours)"
  - Low-balance alerts go out at ₹500 (first) and ₹100 (final)
  - "Happy hour's facility has been activated between 17:30 hrs to 09:30 hrs to ensure no interruption to power supply in case of zero balance"
  - "This Application is only for tracking… payment medium is not active on this application". Recharges are made at the facility office (9:30–17:30) or by bank transfer plus an emailed screenshot — [Aparna Serenity FAQ](https://faq.aserenity.workers.dev/)
- **Payment gateway:** the Play listing says top-up is via the "Paytm Payment Gateway". The search summary of the iOS v3.0 listing says Razorpay was added — [Google Play](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid); [App Store v3.0](https://apps.apple.com/us/app/id1538909940)
- **Rate-setting is the society's or builder's decision:** "The society still pays the utility, still runs the DG, and still sets the tariff residents are charged… [committee decides] the per-unit rate for grid and DG, and any fixed charges based on sanctioned load… What happens at zero balance: immediate disconnection, a grace period, an emergency credit, or no disconnection at night and on holidays." (Vendor-neutral RWA guide by a competing vendor) — [SmartCommunity guide for RWAs](https://www.smartcommunity.in/blog/prepaid-electricity-metering-guide-for-rwas)
- **Overload handling:** separate kVA limits for EB and DG, with a trip/retry cycle (see Q1) — [manual p.15](https://manualshive.com/ru/manual/elmeasure/pe5120/2394250?page=15)
- **Daily deduction of maintenance via prepaid meter (Gurugram, 2020):** the builder (Unitech, Uniworld Gardens-II) notified owners of a new "automatic deduction from energy meter" under which "maintenance charges would be deducted daily from the balance amount in the prepaid meter". The discom's consumer forum then barred it (see Q6). Meter vendor not named — [Prithvi Estates repost of ET Realty, Nov 2020](https://prithviestates.com/?p=56136)
- **Daily standing charge example:** HERC found Uniworld Gardens II residents billed about ₹6.1/unit against the discom's bulk rate of about ₹5.25/unit. The finding included "a daily standing charge of INR 139 and certain fixed charges linked to prepaid meter operations" — [PropNewsTime on HERC order](https://propnewstime.com/latestnewsstories/MjczMjM=/haryana-commission-directs-unitech-realty-to-refund-excess-electricity-charges-collected-from-residents-in-gurugram-society) (article date not shown; likely 2025)

### Inferences
- The Aparna EB rate is described as "including losses". In other words, the facility manager marks up the discom tariff for distribution losses inside the campus. The DG rate "will vary", so it is set at the manager's discretion and is not tied to a published cost formula (diesel litres × price ÷ kWh generated). This is the main transparency gap a resident can target.
- Fixed and maintenance charges are deducted from the same wallet the app shows as one "Meter Balance". With no per-deduction ledger, a resident cannot tell energy charges from fixed charges. This lines up with the "unexplained deductions" and "charged twice for the same day" reviews.

### Gaps
- No source found for how GST is applied, if at all, to EB or DG recharges in ELNet deployments. No source found for convenience or gateway fees passed to residents.
- No source documents a minimum-balance rule beyond the zero/threshold relay trip and the emergency-credit and happy-hour settings.

## Q3. Open API, Modbus register map, data export

### Takeaway
There is no public resident-facing API for ELNet PPS. The meters speak standard Modbus RTU over RS-485. A third-party logger vendor publishes a partial register map for Elmeasure "Prepaid 1P/3P" covering instantaneous values and EB/DG energy, but not the credit or balance registers. The official manual has a "communication register map for prepaid meter" section (around p.29) that I could not read. The legacy ELNet EMS supported Excel/text export at the server level.

### Cited Findings
- **Partial register map (AGG Software, third party, unverified against Elmeasure):** "Elmeasure (Prepaid 1P, Prepaid 3P)": Modbus RTU, function 3 holding registers, 4xxxx notation, every value a 32-bit float, big-endian, 27 registers:
  - 100 Watts total, 102–106 Watts R/Y/B
  - 116–122 PF avg/R/Y/B
  - 124–130 VA total/R/Y/B
  - 132–138 VLL avg/Vry/Vyb/Vbr, 140–146 VLN avg/R/Y/B
  - 148–154 current total/R/Y/B
  - 156 frequency
  - **158 Wh (or VAh) EB, 166 Wh (or VAh) DG**
  - — [AGG Software Elmeasure map](https://aggsoft.com/serial-data-logger/tutorials/modbus-data-logging/elmeasure-prepaid-1p-prepaid-3p.htm)
- **Same site covers other models:** AGG Software also publishes maps for other Elmeasure meters (Little Genius / Little Genius Plus, MPS8000/MPU5110, Energy Process Monitor, Basic Power Meters, Alpha Plus, Omega) — [AGG Software index](https://www.aggsoft.com/modbus-data-logging/elmeasure.htm)
- **Official map exists:** a search summary says the PE5120/PE5121 manual contains a "communication register map for prepaid meter" (about p.29) — [manualmachine PE5120](https://manualmachine.com/elmeasure/pe5120/21474467-user-manual) (not directly readable)
- **Server-level export:** ELNet EMS data-log module can "export data to excel or text file" — [Engineering Review 2014](https://www.engmag.in/energy-management-system-elnet-software/)
- **Security claims (user reports, unverified):**
  - "ELNetPPS v3.0 have critical security vulnerability through which one can access details of other users and control other users assets. Though all specific details are provided, they don't care in fixing." (1-star)
  - "find the api they use to set meter status… change meter status as paid… no authenticator. no verification." (1-star)
  - — [Google Play reviews](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid)

### Inferences
- A transparency overlay is feasible in principle. EB and DG kWh registers are standard Modbus floats, so an independent logger on the RS-485 bus, or a read-only tap at the gateway, could rebuild daily EB/DG consumption and check it against wallet deductions. The facility manager would have to cooperate, and the polling would need care so it does not clash with the HES master on the same bus.
- If the user security reports are accurate, the API is at least weakly authenticated, and a common default password was published for the whole community. That is a risk to raise with the RWA, not something to exploit.

### Gaps
- The official Modbus map, especially the credit/balance, tariff and relay-status registers, and any LoRa or HES API documentation, were not retrieved.
- No Elmeasure developer portal or open API was found.

## Q4. Water and gas: Elmeasure or other vendors?

### Takeaway
Elmeasure markets its prepaid meters and app as covering electricity, water and gas: "3 in 1", "process parameters", and "Electricity | Water | Gas" on the product page. The app's Trends screen is described as showing "water, gas consumption". I found no evidence of which water or gas meter hardware is used in practice, nor of third-party integrations. Gas especially is often billed by the city gas utility.

### Cited Findings
- **Product page:** "measure and monitor electricity, gas, and water usage", with a "Water | Gas" badge. FAQ: "These meters can measure and manage consumption for electricity, gas, and water, all in one device" — [Elmeasure](https://www.elmeasure.com/utility-revenue-meters/prepaid-postpaid-meters)
- **2018 description:** "3 in 1 Contactless Prepaid Energy Meter were in process parameters such as water, gas etc can be integrated" — [Engineering Review 2018](https://engmag.in/?p=1090)
- **Play listing:** "Trends & Energy: … data for both Grid and DG as well water, gas consumption" — [Google Play](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid)
- **Theiox gateways:** "Smart IO gateways capture water pumps, gym air conditioning, STP runtime" — [Elmeasure Residential](https://www.elmeasure.com/industries/residential-buildings)
- **Aparna Serenity:** the FAQ references "Pipeline gas" and municipal free water (HMWSSB 20 KL scheme) separately. It mentions only electricity under ELNet PPS — [Aparna Serenity FAQ](https://faq.aserenity.workers.dev/)

### Inferences
- "Integrate process parameters" most likely means pulse or analog inputs from third-party water and gas meters wired into the Elmeasure meter or IO gateway. Elmeasure does not appear to make water or gas meters itself (none appear in its product categories). In the resident's community, the gas and water figures may come from separate vendors or manual entry. That needs to be checked locally.

### Gaps
- No documentation found of the water/gas interface (pulse input count, M-Bus, etc.) or of prepaid deduction for water or gas in ELNet.

## Q5. User complaints: Google Play reviews (plus other venues)

### Takeaway
Of 146 unique Play reviews sampled, 110 (75%) are 1-star and 18 (12%) are 5-star. Complaints are dominated by reliability problems: login, connection or server errors and crashes, roughly two-thirds of reviews. Next come missing or blank data, recharges that do not reflect, and poor support. A smaller but pointed group, about 7–10%, alleges unexplained or double deductions, hidden EB/DG charges, a missing DG breakup, or "fraud". I found no ELNet-specific threads on Reddit, consumercomplaints.in, voxya or MouthShut through search.

### Cited Findings
**Sample:** 146 unique reviews from Google Play (newest-100 and most-relevant-100, deduplicated) — [Google Play reviews for com.elmeasure.elnet.pps_droid](https://play.google.com/store/apps/details?id=com.elmeasure.elnet.pps_droid)
- **Ratings:** 1★ 110, 2★ 7, 3★ 7, 4★ 4, 5★ 18. The listing overall shows 2.4★ from 390 reviews.
- **Versions** in the most-relevant set range from 1.0.0 to 3.0.1. The biggest groups are 2.5.5 (22) and 2.9.1 (14), so the complaints span years of releases. One review says: "The latest update of August 11th broke the app completely."
- **No dates:** the review API returned no dates. One review is self-dated: "25/9/2025: [it] is still ridiculous… unable to reset password".

**Category counts.** These are approximate keyword matches over the 146 reviews; a review can fall into several categories.

| Category | Approx. count | Representative quotes |
|---|---|---|
| Login, connection, server down, IP/URL confusion | ~44 | "Always down. You always hear that servers are being upgraded or servers are down"; "Keep asking for url or IP address? Login not working"; "The password gets reset everytime there is an update… doesn't send you the otp" |
| Crashes, "doesn't work half the time" | ~50 | "Out of 10 days it works only for 2-3 days properly"; "Uptime is < 10%"; "Keeps crashing when I click on Dashboard" |
| Wrong, missing or blank data (balance, units, trends) | ~25 | "4 days no readings, then 5th day shows 1 month reading in just 1 day"; "Doesn't show the no of units consumed… I see mismatch in the no of units consumed"; "electricity statistics are not visible for android version, but visible for ios version" |
| Recharge or payment not reflecting, or no in-app payment | ~12 | "if you did any payment and it's always shown pending almost 2-3 days and you will remain without electricity"; "recharge not credited for weeks"; "in app recharge option not enabled" |
| Unexplained or double deductions, hidden EB/DG charges, "fraud" | ~10 | "Unexplained deductions, unexplained consumption"; "silently charging people twice for the same day"; "EB and DG charges are always hidden"; "It will only show the current meter balance No previous history, monthly consumption DG break up nothing… they are participating in fraudulent activities with the residents by not showing the breakup"; "they will looting people with builders… they will increase your unit from there" |
| Wrong source status (EB vs DG) | 1–2 | "showing on Mains when running on DG.... complaint raised on app shows complaint not saved" |
| Support, complaint module broken | ~12 | "Tickets are kept open for months with no update"; "Complaints open for 2 years, no one cares!"; "every time you lodge complaint u will see error 'Complaint not saved'" |
| Power cut tied to zero balance or delayed recharge | ~3 explicit | "despite u paying a huge amount TIMELY will land up without power for hours" |
| Security | 2–3 | See Q3 |
| Features removed | 2 | "The power ON and OFF functionality… is not available in this new version" |
| Positive (5★) | 18 | "Good app I am able view my daily Grid as well as DG units"; "Features like today's, monthly consumption, expected recharge days are interesting. Grid and Gen changeover status is available." |

- **Captive users:** "Don't agree to use it if your shared meter authorities impose it on you"; "I would request my RWA to get another vendor"; "If your builder is using elnet… please consider an alternative".
- **Other venues:** searches for Elmeasure or ELNet prepaid complaints on Reddit (r/bangalore etc.) and consumer-complaint sites found nothing specific — [search results incl. Deccan Herald items unrelated to ELNet](https://www.deccanherald.com/india/karnataka/smart-meters-bjp-lodges-complaint-with-lokayukta-3503449). (This means not found by these searches, not proven absent.)

### Inferences
- The "deductions while away" category could not be confirmed as a distinct theme in the sample. But daily fixed or standing charges (Q2), combined with an app that shows only a running balance, would produce exactly that experience.
- Most anger targets the app and support, yet residents blame the builder or FM jointly ("with builders"). The core transparency failures are no itemised ledger, no EB/DG split of money deducted, and no rate history. These are policy and UI gaps that a replacement system could fix even on the same meters.

### Gaps
- Review dates were not available, so no time trend can be given. The 146 reviews are a subset of the 390 total.
- No Twitter/X, Reddit or consumercomplaints.in material specific to ELNet was found.

## Q6. Media coverage and legal disputes on prepaid meters and overcharging in Indian apartments

### Takeaway
The strongest precedents come from Haryana (Gurugram):
- The discom's consumer forum (2020) barred builders and RWAs from deducting anything other than electricity from prepaid meters.
- DHBVN served notices to 25 societies (2023) for charging about ₹10/unit against ₹6.
- HERC ordered refunds and penalties against Unitech and an RWA (likely 2025).

UP regulators and officials have said the same, that only power charges may be deducted. Recent UP coverage (2026) concerns discom smart prepaid meters, not builder systems. Bengaluru coverage found is about builder dues and BESCOM, not DG overcharging.

### Cited Findings
- **Gurugram, 2020:** DHBVN's Forum for Redressal of Consumer Grievances held that "No one is authorised to make any changes in the individual energy meters put by the RWA to account for any charges other than electricity. It is mandatory for RWA/builder to keep the electricity business entirely separate from any other expenses, charges whatsoever." The complainant alleged the builder's prepaid meters were "recording even the power consumption of common areas and other maintenance charges" — [Prithvi Estates repost of ET Realty, 5 Nov 2020](https://prithviestates.com/?p=56136); original: [ET Realty](https://realty.economictimes.indiatimes.com/news/residential/haryana-dhbvn-prohibits-builders-rwas-to-alter-power-meters-to-charge-other-fees/79054372)
- **Gurugram, Sept 2023:** DHBVN served notices to 25 builders and RWAs in New Gurugram (about 20,000 residents) for "charging Rs 10 per unit instead of Rs 6 per unit". Official: "Builders and RWAs claimed that they were doing so for electrical maintenance, but that cannot be made part of regular electricity bills." The unified billing system for single-point connections had only about 50 of over 300 societies on board — [The Tribune, 14 Sep 2023](https://www.tribuneindia.com/news/haryana/dhbvn-slaps-notices-on-25-societies-for-flouting-norms-544087)
- **HERC order (date not shown; likely 2025):** Unitech Realty and the Uniworld Gardens II RWA were ordered to refund excess charges:
  - Residents paid about ₹6.1/unit against DHBVN's bulk rate of about ₹5.25, plus a ₹139/day standing charge and prepaid-meter fixed charges
  - Alleged retention of about ₹60 lakh, and connection charges of about ₹58,683
  - Bills to be issued per Single Point Supply Regulations 2020, with telescopic tariff applied
  - ₹50,000 penalty, plus ₹6,000/day if not complied with in 30 days
  - — [PropNewsTime](https://propnewstime.com/latestnewsstories/MjczMjM=/haryana-commission-directs-unitech-realty-to-refund-excess-electricity-charges-collected-from-residents-in-gurugram-society)
- **Noida (2017–18, per search summary of CitySpidey; page blocked by a content warning):** a UPPCL engineer said "only electricity charges would be deducted from prepaid electricity meters and not CAM charges". A PVVNL official said the builder may deduct only the power charge — [CitySpidey, Feb 2018](https://cityspideyofficial.blogspot.com/2018/02/can-builders-deduct-other-charges-from.html) (secondary; content not directly verified)
- **Noida/Ghaziabad, Apr 2026 (discom smart prepaid meters, not builder systems):**
  - Inflated bills and abrupt disconnections; supply restored 12 hours to 7 days after recharge
  - "the apps and websites frequently show 'server down.' Sometimes the payment goes through, but the balance doesn't update for hours"
  - UP had more than 8.45 million smart meters, about 7.55 million of them prepaid
  - — [ThePrint, 9 Apr 2026](https://theprint.in/feature/noida-ghaziabad-residents-prepaid-electricity-meter-system/2900340)
- **Bengaluru:** BESCOM cut power to 150 flats at a Gottigere complex over about ₹2 lakh of dues from 30 vacant builder-owned units. This is builder-dues related, not DG/prepaid overcharging — [NewsFirst Prime](https://newsfirstprime.com/bengaluru/bengaluru-apartment-residents-face-day-long-power-cut-over-builders-dues-10959812)
- **Haryana forum advice (lawyer Q&A, low authority):** builders supplying DG power at a higher rate should install dual meters, and residents can send a legal notice and complain to the discom — [LawRato](https://lawrato.com/property-legal-advice/builder-charging-high-electricity-rate-151822)

### Inferences
- The regulatory principle seen in Haryana and UP is the same everywhere it appears. Prepaid meter wallets should carry electricity charges only, at or near the regulated tariff, with maintenance and CAM billed separately. A transparent system should therefore separate wallets or ledgers by charge type, and publish the EB markup ("losses") and the DG cost basis.
- DG rates such as ₹30/unit sit outside discom tariff regulation in most states. The leverage there is disclosure (fuel logs, kWh generated), not a regulator-set cap.

### Gaps
- No Bengaluru, Chennai or Hyderabad regulator orders (KERC, TNERC, TGERC) specific to DG or prepaid overcharging by builders were found in this pass.
- No litigation naming Elmeasure itself was found.
