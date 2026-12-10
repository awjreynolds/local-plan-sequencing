# Shared capacity and the housing timetable

Checked 10 December 2026 against all 58 numbered draft site policies, the Council's printed housing trajectory and the current Infrastructure Delivery Plan (IDP). Policy numbers such as 4.15 identify sites in the B&NES draft Local Plan. The December Council paper proposes modifications, not adopted allocations. The connectivity rerun changes access grades, not service demand or receiving assets.

The wider inventory reveals more simultaneous claims on shared services than the three-site Radstock example. It strengthens the need for a catchment-wide phase test. It does not prove a larger numerical shortfall. The September infrastructure model covers 51 dwelling-scope policies and records 38 explicit allocation-to-asset links, but none assigns wastewater-treatment demand to a confirmed works. Its dated capacity and sequencing outputs have headings only, so no calculated safe occupation limit exists. The totals below are selected printed housing rows, not full catchment demand or treatment loads. [Site chronology](../connectivity-rerun-2026-12-10/site-chronology.md), [asset links](../../outputs/infrastructure/allocation-asset-links.csv), [capacity periods](../../outputs/infrastructure/capacity-periods.csv), [trajectory](../../outputs/council-2026-12-15/printed-trajectory.csv).

The [58-policy site index](../../outputs/council-2026-12-15/shared-capacity-site-index.csv) gives each site's wastewater review area, candidate school links, GP review area and any named shared transport link. It labels area-level links and unassigned services. The [index generator](build_shared_capacity_index.py) reads the published inventory and model links; its wastewater and transport groups are bounded interpretations of the cited IDP, not new provider determinations.

The review sets out 20 grouped examples across four areas: seven for sewage treatment, six for school places, four for GP services and three for shared transport. Each example covers a planning question. Some receiving services still need confirmation. The separate Pensford background entry has no verified numbered-policy link and is outside the count.

When phases rely on the same works, school or surgery, count their demand once before assigning capacity to either. Application homes within an allocation must not be added again. Unassigned site demand is unknown, not zero.

## Sewage treatment

**1. Radstock WRC: Haydon, North Radstock and Writhlington (4.6, 4.4, 4.5).** The Council also lists Westfield 4.7, an employment allocation. The three printed housing rows total 117 + 951 + 300 = 1,368 homes. The 300 at Writhlington is the B&NES component of an around 1,020-home cross-boundary site; the other component and wider catchment demand are not included in 1,368. The printed rows reach 151 cumulatively by 2032/33 and 297 by 2033/34. Wessex Water’s 2018 business plan put the proposed upgrade at 3,025 population equivalent (PE), a measure of sewage load for the whole catchment. Its housing forecast used about 2.25 residents per home. Applying the same assumption to these three sites gives 1,368 × 2.25 = 3,078 residents, or about 3,100 at full occupation. The current IDP gives no figure for spare treatment capacity after existing use and other commitments. The size of the further upgrade therefore remains unknown. [Wessex Water PR19 business plan, WSX02, Annex O, printed pp130–131](https://corporate.wessexwater.co.uk/media/z5vans4r/0806a-claim-wsx02-sewage-treatment-works-capacity-programme.pdf#page=131). The IDP says substantial further capacity is unplanned and unbudgeted, and land purchase might be needed. A direct Writhlington sewer might bypass a constrained central network section without adding treatment headroom.

**2. Paulton WRC: Farrington Gurney South, Paulton, West Clutton and North of Temple Cloud (4.11 to 4.15, 5.9, 5.11).** Seven named trajectory rows total 1,322 homes. They reach 92 by 2032/33 and 357 by 2033/34. Paulton works serves Paulton, High Littleton, Clutton, Farrington Gurney and Temple Cloud. About 600 population equivalent of theoretical spare capacity excludes unforeseen trade growth. Village association does not verify each plot's connection. Test the receiving sewers, committed demand, trade growth and each phase together. The population-equivalent figure is not a dwelling cap.

**3. Hedgehogs and West Bishop Sutton (5.13, 5.14).** Chew Stoke works also receives Bristol Airport flows and is approaching capacity. The two allocations overlap in 2032/33, with 254 homes forecast cumulatively by that year-end and 380 overall. Confirm connection points, airport demand and treatment capacity before releasing later phases.

**4. East Timsbury and Peasedown (5.7, 4.1 to 4.3).** Cam Valley has limited capacity. South Peasedown’s route to Cam Valley or Shoscombe needs investigation. The Council lists Bath Business Park under Shoscombe. The Council lists East Timsbury under Cam Valley. West Timsbury’s receiving works still needs confirmation. Keep these alternative connections separate until Wessex Water confirms the route.

**5. Keynsham WRC: Keynsham and Saltford (3.1 to 3.8).** AMP7 improvements added capacity, but the IDP says growth beyond the cumulative headroom would need further currently unplanned works. North Keynsham alone has 1,450 printed completions starting 2033/34; proposed MOD64 states a minimum of 1,450, not a ceiling. Confirm which parcels drain here and allocate the headroom once across all connected sites.

**6. Avonmouth WRC: Hicks Gate and Whitchurch (3.9, 3.13, 3.14).** Their three printed B&NES housing rows total 1,934 + 952 + 261 = 3,147 homes. North Whitchurch 3.12 is a school site, not another housing row. The IDP prefers Avonmouth for Whitchurch and expects a works expansion around March 2028. Bristol and neighbouring growth also use the works. Check actual connections and remaining capacity after cross-boundary commitments before treating the expansion as headroom for all three sites.

**7. Saltford WRC: Bath sites (2.1 to 2.14 as a review area).** The IDP names Bath sites but does not assign each mixed-use policy to a sewer. Its AMP7 capacity figure of 10,983 is total population served over 2025 to 2040, not spare capacity. Test actual connections and residual capacity after all catchment growth. Do not sum conditional, component and unquantified housing as a single Bath total.

**Background only. Stanton Drew WRC and Pensford.** The IDP reports some capacity and expects a small Pensford development to fit, subject to review. No numbered-policy match is established for the named Publow Lane site. Keep it in the catchment background without inventing a policy link or a shortfall.

These receiving works and qualifications come from [IDP Table 10 and network commentary, physical pp42 to 44](https://haveyoursay.bathnes.gov.uk/localplan/documents/DraftBNES_Local_Plan_IDP_Final.pdf#page=42). The [sewer map screen](../../outputs/infrastructure/water-wastewater-catchments.csv) is a locator, not a confirmed connection or capacity assessment.

## School places

**8. East and West Timsbury (5.7, 5.6).** The two allocations total about 410 homes. The plan proposes expanding St Mary’s primary school. The education response for West says its contribution alone would fall short. Assess both phases by year group and identify the term when funded places will open.

**9. Hicks Gate and Whitchurch (3.9, 3.12 to 3.14).** The plan proposes a secondary school at North Whitchurch serving Hicks Gate and the Whitchurch allocations, with 150 places per year group plus a sixth form. For East and South-west Whitchurch, the plan also identifies primary provision at East Whitchurch. Match first intakes and interim places to occupations on both sides of each school catchment.

**10. Keynsham and Saltford (3.1 to 3.8).** The site index in this appendix groups these sites provisionally for secondary school places. The plan identifies expansion at Lift Broadlands. Confirm receiving schools and capacity by year group before assigning those places to individual phases.

**11. North Radstock, Writhlington and the wider secondary review (4.4, 4.5, 4.1, 4.3, 4.6, 5.6, 5.7).** Trinity Primary at North Radstock and St Mary's Writhlington each have a proposed one-form-entry expansion. Land safeguards do not establish funded places. The model provisionally groups seven sites for Writhlington secondary, with an illustrative 520.6 pupils. The IDP projects no new Somer Valley secondary project on current forecasts, subject to review. Test actual school destinations, cross-boundary flows and cohort years before asserting a shortage.

**12. Farrington Gurney South and West Clutton (4.15, 5.9).** The IDP proposes a new primary school at Farrington Gurney and safeguards land at Clutton. They are separate projects with possible wider catchments. Neither is a funded, dated capacity increase in the model.

**13. Keynsham primary provision (3.1, 3.5 to 3.8).** The model’s other candidate groups include North Keynsham and West Saltford primary provision (3.1, 3.6 to 3.8) and a separate South West Keynsham primary requirement (3.5). Its four-site pool of 970.3 to 1,047.8 illustrative pupils is not demand at one school. Split the pool when catchment shares are established. [IDP education Tables 1 and 2, physical pp7 to 9](https://haveyoursay.bathnes.gov.uk/localplan/documents/DraftBNES_Local_Plan_IDP_Final.pdf#page=7), [asset capacity register](../../outputs/infrastructure/asset-capacity.csv). The proposed projects and default pupil yields are not dated school-place forecasts.

## GP surgeries and appointments

**14. East and West Timsbury (5.7, 5.6).** My shared-capacity review identifies St Mary’s Surgery and the proposed East Timsbury health facility as a possible shared solution. MOD158 calls for early engagement with the NHS. Confirm where new patients will register, who will fund and staff the premises, and when appointments will be available.

**15. Keynsham and the Three Valleys area.** The Council reports existing premises deficits in both primary care networks. Consider North and South West Keynsham together within the Keynsham review, and Somer Valley and rural growth within the Three Valleys review. A network covers several practices. Use patient registrations and staffed appointment capacity before assigning a particular surgery or a housing limit.

**16. Bath and cross-boundary growth.** The IDP reports premises deficits across all six B&NES primary care networks: four in Bath, one in Keynsham and Three Valleys in Somer Valley/rural areas. Review Bath policies 2.1 to 2.14 across the four Bath networks rather than assigning one surgery per site. Hicks Gate and Whitchurch require coordination with the neighbouring ICB. These are review areas, not verified practice catchments.

**17. Hedgehogs and West Bishop Sutton (5.13, 5.14).** Proposed MOD170 and MOD173 offer contribution or provision routes at Hedgehogs and West Bishop Sutton, without a funded building, staffed service or opening date. [IDP primary care, physical pp12 to 18](https://haveyoursay.bathnes.gov.uk/localplan/documents/DraftBNES_Local_Plan_IDP_Final.pdf#page=12), [health catchments](../../outputs/infrastructure/health-catchments.csv), [proposed modifications](https://democracy.bathnes.gov.uk/documents/s94979/Attachment%201%20-%20Modifications%20to%20Draft%20Local%20Plan.pdf).

## Shared transport links with identifiable sites

**18. North Keynsham (3.1).** The site depends on a strategic road and railway crossing, with contributions expected from other Keynsham and Saltford sites.

**19. Hicks Gate and Whitchurch (3.9, 3.13, 3.14).** The sites share school access and cross-boundary movement needs.

**20. West and East Timsbury (5.6, 5.7).** The sites share the A39/Timsbury Road junction and Service 100 context. Evidence on the 54-home East and 170-home West applications does not clear the 410-home plan scenario.

Transport needs a route-by-route demand, design, funding and operating test; a connectivity grade does not measure junction or service capacity. [Transport dependencies](../../outputs/infrastructure/transport-dependencies.csv), [December Council papers](https://democracy.bathnes.gov.uk/ieListDocuments.aspx?CId=272&MId=7130).

## What the wider review changes

The shared-service question extends beyond Radstock. Paulton, Cam Valley/Shoscombe and Chew Stoke have reported constraints; Keynsham, Avonmouth and Saltford add large multi-site or cross-boundary tests. School projects and GP networks add different overlapping phase demands. The evidence does not support one district shortfall number or a claim that every first home must await an upgrade. For each receiving asset, the Council and provider should publish the sites and demand shares, existing load, background commitments, compatible headroom, funded intervention, operating date, first dependent occupation and fallback if late. Keep unresolved receiving routes visible. A policy safeguard or Section 106 payment is distinct from operational capacity. [December Council papers](https://democracy.bathnes.gov.uk/ieListDocuments.aspx?CId=272&MId=7130).
