# Site chronology and boundary crosswalk for the connectivity rerun

Checked 10 December 2026. This is a crosswalk of **published map features**, not a reconstruction of the historic DfT upload. The user’s later workbook status does not date when a site entered the plan.

## Publication stages and status

| Stage | Dated source | What the source establishes |
| --- | --- | --- |
| 2025 Options | [Options archive map](https://bathnesplaces.co.uk/localplan/index.php?contentid=77), which loads [closed2.kmz](https://bathnesplaces.co.uk/localplan/files/closed2.kmz). Retained copy: `research/grade-reconstruction-2026-10-24/boundaries/closed2.kmz`, SHA-256 `1ef9fedb8c25868fa0289db59243377abede2838ad867d7c57cd5132ed46d652`. Server Last-Modified 14 November 2025. Council options consultation ran 3 October to 14 November 2025. | 65 named site-option features plus one district outline. These are options, not adopted allocations. Last-Modified does not prove a specific feature’s publication day or the geometry sent to DfT for grading. |
| Regulation 19 | [Council consultation portal](https://haveyoursay.bathnes.gov.uk/localplan/) says consultation ran 18 September to 30 October 2026. Its [sitesv100.kmz](https://haveyoursay.bathnes.gov.uk/localplan/files/sitesv100.kmz), retained at `references/consultation-2026-09-18/sitesv100.kmz`, SHA-256 `cc5b3a4e87fbee43063caf8f6f528bcccd0fd9f6ae3c2cdb681413b1853766cb`. Typed policy inventory: `data/consultation-2026-09-18/published-allocation-inventory.json`. | 58 numbered policies, 57 mapped polygons. Policy 4.10 has no numbered polygon in this KMZ. The 9 October site-assessment appendix is later evidence about the published draft, not an adopted map change. |
| Latest located Council material by check day | [Full Council report for 15 December](https://democracy.bathnes.gov.uk/documents/s94978/Full%20Council%20Report%20LP%20Submission.pdf), retained `references/council/2026-12-08/report.pdf`, physical pp1–2, recommends submission and a schedule of proposed modifications. [Attachment 1](https://democracy.bathnes.gov.uk/documents/s94979/Attachment%201%20-%20Modifications%20to%20Draft%20Local%20Plan.pdf), retained `references/council/2026-12-08/mods.pdf`, physical pp21–23 and 66. The live consultation portal still identifies the September draft and October appendix on 10 December. | MOD61–65 propose North Keynsham policy/graphic/access wording, including a new red-line illustration, without publishing a replacement numbered site KMZ. MOD197–198 propose policies-map changes for Bath’s settlement boundary and a safeguarded waste facility, not a numbered allocation polygon. These are proposals for the forthcoming decision and examination, not adopted changes. No adoption or replacement allocation geometry is established by these records. |

The Council’s [Site Identification Topic Paper](https://haveyoursay.bathnes.gov.uk/localplan/files/Site%20Identification%20for%20Allocation%20Topic%20Paper%20-%20ACCESSIBLE.pdf), retained `references/council/2026-12-08/ident.pdf`, physical pp6–7 and 9–10, says the 2025 call for sites added HELAA submissions, and detailed assessment later fixed allocation extents. It does not date each individual site from its absence in a grade table. A site outside the archived options KMZ is “no polygon match in this map”, not proof that the land was first identified in 2026.

## District comparison of the published polygons

I parsed both retained KML sources, preserved multipart polygons and holes, transformed coordinates to British National Grid (EPSG:27700), and measured intersections in square metres. An old feature is “unmatched” below if it intersects no numbered September polygon by at least 1 m² with at least 1% of either polygon. Zero and point/line contacts do not count. A split or merger describes map geometry, not a Council decision label. The September source’s 57 polygons include ten exact geometric equals to old option features, 35 overlapping but non-identical polygons, and twelve with no positive old-map overlap.

Six 2025 features overlap more than one September policy: `Bathford and Batheaston` became parts of 5.1, 5.2 and 5.3; `West Keynsham` overlaps 3.4 and 3.5; `Bishop Sutton West` overlaps 5.14 and 5.15; `Timsbury` overlaps 5.6 and 5.7; `Farrington Road North and South` maps to separate 4.11 and 4.12 polygons; `The Production Quarter` overlaps 2.7 and 2.13. These relationships should be treated as split or redefined candidate extents. The Timsbury archived feature has four components and its small eastern component is not the whole eastern option shown in the 2025 Options Figure 75, physical p375. See `research/grade-reconstruction-2026-10-24/findings-boundaries.md`.

Current policies with no positive polygon overlap in the archived options map are 2.6 Lower Bristol Road Group of Sites, 2.8 Julian Road, 2.9 Kingswood School Playing Fields, 2.11 North of Napier Road, 2.12 Car Park adjacent to Combe Park, 3.10 Devonport House, 3.11 Durley Farm, 4.13 Paulton South, 4.14 Paulton Mendip Close, 5.4 Land West of Corston Lane, 5.8 North of Fox Fields and 5.10 Maypole Close. This identifies twelve newly mapped allocation footprints relative to **this map**. It does not date their HELAA entry or prove they were absent from all 2025 evidence.

Twenty-two 2025 site-option features have no positive September numbered-allocation overlap: North Peasedown; Coombe Lane, Hallatrow; Stockwood Lane; Sulis Club; Paulton East; Land to the North of Midsomer Norton; East Keynsham; West of Bath; Sulis Down; Sion Hill; St Martins; Royal United Hospital (RUH), Weston; Bath Press; Twerton Park; Bath Spa University at Newton Park; Burlington Street; Milsom Quarter - Cattlemarket Site; Manvers Street; South Bank; South Quays and Riverside Court; Bath Central Riverside; University of Bath. These are 2025 options without a polygon match in the September numbered allocations. They are not “removed adopted sites”.

Several names changed while land continued: 3.3 Ashton Way and the Labbott Car Parks equals the old Central Keynsham polygon; 4.8 Chilcompton Road equals Midsomer Norton South; 4.7 Westfield Industrial Estate equals Westfield Industrial Estate East; 5.12 Old Tennis Courts equals Old Tennis Court. Other name changes coincide with revised extents, including 3.14 South-West Whitchurch Village / West Whitchurch, 5.14 West Bishop Sutton / Bishop Sutton West, 5.5 Timsbury Road / Timsbury Road, Farmborough, 4.2 Land Adjacent to Bath Business Park / Bath Business Park, 3.5 South West Keynsham / South Keynsham, 3.13 East Whitchurch Village / East Whitchurch, and 5.11 North of Temple Cloud / Temple Cloud.

North Keynsham is a direct example against inferring a new site from a blank workbook grade. It appears in the 2025 option map and carries a published Council C in the [2025 Options document](https://democracy.bathnes.gov.uk/documents/s88784/E3636%20-%20Appendix%201%20-%20Local%20Plan%20Options%20Document%202025.pdf), physical p169. Current Policy 3.1 overlaps 84.42% of the current polygon and 90.23% of the old polygon. The boundary was redrawn, but the option predates the September draft.

## Full current-policy geometry crosswalk

Fractions show intersection over each polygon’s area. The dominant old feature is a spatial match, not necessarily the Council’s grading footprint. “Exact” means topological equality of the published polygons. “No overlap” means no old-map polygon match; adjacent features and non-geometric source mentions need separate review.

| Policy | September 2026 allocation | Dominant 2025 map feature | Current area in old | Old area in current | Geometry relation |
| --- | --- | --- | ---: | ---: | --- |
| 2.1 | Bath Quays North & Bath College | Bath Quays North | 96.0% | 94.9% | Redrawn/partial overlap |
| 2.2 | Green Park Station West and Sydenham Park | Green Park Station West &amp; Sydenham Park | 100.0% | 100.0% | Redrawn/partial overlap |
| 2.3 | North Bank | Bath Riverside | 97.1% | 21.3% | Redrawn/partial overlap; multiple old features overlap |
| 2.4 | Stable Yard Industrial Estate | Stable Yard Industrial Estate | 83.9% | 99.3% | Redrawn/partial overlap |
| 2.5 | Roseberry Place | Roseberry Place | 99.7% | 94.2% | Redrawn/partial overlap |
| 2.6 | Lower Bristol Road Group of Sites | No polygon match | 0 | 0 | No overlap |
| 2.7 | The Production Quarter | The Production Quarter | 99.6% | 89.7% | Redrawn/partial overlap; multiple old features overlap |
| 2.8 | Julian Road (rear of St James’s Square) | No polygon match | 0 | 0 | No overlap |
| 2.9 | Kingswood School Playing Fields | No polygon match | 0 | 0 | No overlap |
| 2.10 | Bath Equestrian Centre | Bath Equestrian Centre | 100.0% | 100.0% | Exact |
| 2.11 | North of Napier Road | No polygon match | 0 | 0 | No overlap |
| 2.12 | Car Park adjacent to Combe Park | No polygon match | 0 | 0 | No overlap |
| 2.13 | Land East of Station Road | The Production Quarter | 100.0% | 1.1% | Redrawn/partial overlap |
| 2.14 | SW of the Odd Down Park & Ride site | Odd Down - Land to the south west of the Park and Ride | 97.8% | 73.3% | Redrawn/partial overlap |
| 3.1 | North Keynsham | North Keynsham | 84.4% | 90.2% | Redrawn/partial overlap |
| 3.2 | East of Avon Mill Lane | East of Avon Mill Lane | 100.0% | 100.0% | Exact |
| 3.3 | Ashton Way and the Labbott Car Parks | Central Keynsham | 100.0% | 100.0% | Exact |
| 3.4 | West Keynsham | West Keynsham | 66.6% | 65.1% | Redrawn/partial overlap |
| 3.5 | South West Keynsham | South Keynsham | 65.7% | 100.0% | Redrawn/partial overlap; multiple old features overlap |
| 3.6 | South East Keynsham | South East Keynsham | 46.0% | 100.0% | Redrawn/partial overlap |
| 3.7 | West Saltford | West Saltford | 70.8% | 100.0% | Redrawn/partial overlap |
| 3.8 | South Saltford | South Saltford | 66.4% | 100.0% | Redrawn/partial overlap |
| 3.9 | Hicks Gate | Hicks Gate | 100.0% | 100.0% | Redrawn/partial overlap |
| 3.10 | Devonport House | No polygon match | 0 | 0 | No overlap |
| 3.11 | Durley Farm | No polygon match | 0 | 0 | No overlap |
| 3.12 | North Whitchurch Village Secondary School | North Whitchurch | 100.0% | 100.0% | Redrawn/partial overlap |
| 3.13 | East Whitchurch Village | East Whitchurch | 64.6% | 93.5% | Redrawn/partial overlap; multiple old features overlap |
| 3.14 | South-West Whitchurch Village | West Whitchurch | 19.8% | 68.1% | Redrawn/partial overlap |
| 4.1 | South Peasedown | South Peasedown | 100.0% | 100.0% | Exact |
| 4.2 | Land Adjacent to Bath Business Park | Bath Business Park | 50.0% | 100.0% | Redrawn/partial overlap |
| 4.3 | Lower Peasedown | Lower Peasedown | 100.0% | 94.9% | Redrawn/partial overlap |
| 4.4 | North Radstock | North Radstock | 59.5% | 70.6% | Redrawn/partial overlap |
| 4.5 | Writhlington | Writhlington | 100.0% | 100.0% | Exact |
| 4.6 | Haydon | Haydon | 100.0% | 100.0% | Exact |
| 4.7 | Westfield Industrial Estate | Westfield Industrial Estate East | 100.0% | 100.0% | Exact |
| 4.8 | Chilcompton Road | Midsomer Norton South | 100.0% | 100.0% | Exact |
| 4.9 | Thicket Mead | Thicket Mead A and B | 100.0% | 79.3% | Redrawn/partial overlap |
| 4.10 | Midsomer Norton Town Centre | No numbered polygon in September KMZ | — | — | Boundary unavailable in published numbered layer |
| 4.11 | Farrington Road North | Farrington Road North and South | 100.0% | 28.5% | Redrawn/partial overlap |
| 4.12 | Farrington Road South | Farrington Road North and South | 100.0% | 71.5% | Redrawn/partial overlap |
| 4.13 | Paulton South | No polygon match | 0 | 0 | No overlap |
| 4.14 | Paulton Mendip Close | No polygon match | 0 | 0 | No overlap |
| 4.15 | Farrington Gurney South | Farrington Gurney South | 100.0% | 100.0% | Exact |
| 5.1 | Bathford Nurseries | Bathford and Batheaston | 100.0% | 28.0% | Redrawn/partial overlap |
| 5.2 | Box Road | Bathford and Batheaston | 75.7% | 10.1% | Redrawn/partial overlap |
| 5.3 | Ashley Road | Bathford and Batheaston | 78.7% | 4.8% | Redrawn/partial overlap |
| 5.4 | Land West of Corston Lane | No polygon match | 0 | 0 | No overlap |
| 5.5 | Timsbury Road | Timsbury Road, Farmborough | 67.7% | 95.6% | Redrawn/partial overlap |
| 5.6 | West Timsbury | Timsbury | 99.4% | 41.7% | Redrawn/partial overlap |
| 5.7 | East Timsbury | Timsbury | 13.5% | 7.7% | Redrawn/partial overlap |
| 5.8 | North of Fox Fields | No polygon match | 0 | 0 | No overlap |
| 5.9 | West of Clutton | Clutton | 72.0% | 80.7% | Redrawn/partial overlap |
| 5.10 | Maypole Close | No polygon match | 0 | 0 | No overlap |
| 5.11 | North of Temple Cloud | Temple Cloud | 99.9% | 64.7% | Redrawn/partial overlap |
| 5.12 | Old Tennis Courts | Old Tennis Court | 100.0% | 100.0% | Exact |
| 5.13 | Hedgehogs | Hedgehogs | 15.4% | 100.0% | Redrawn/partial overlap |
| 5.14 | West Bishop Sutton | Bishop Sutton West | 81.0% | 83.4% | Redrawn/partial overlap |
| 5.15 | Westway Farm Extension | Bishop Sutton West | 27.7% | 3.5% | Redrawn/partial overlap |
