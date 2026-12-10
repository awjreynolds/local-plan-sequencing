"""Build source-bound site comparisons from the submitted book and fresh extraction."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "outputs/connectivity-rerun-2026-12-10"
SUBMITTED_ORDER = HERE / "submitted-peer-order.csv"
LETTERS = "ABCDEFGHIJ"


def read_csv(path):
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


inventory = json.loads((ROOT / "data/consultation-2026-09-18/published-allocation-inventory.json").read_text())["records"]
old = {r["policy"]: r for r in read_csv(ROOT / "outputs/connectivity-review-2026-10-24/allocation_connectivity_summary.csv")}
new = {r["policy"]: r for r in read_csv(OUT / "allocation_connectivity_summary.csv")}
old_samples = read_csv(ROOT / "outputs/connectivity-review-2026-10-24/allocation_connectivity_grid_samples.csv")
new_samples = read_csv(OUT / "allocation_connectivity_grid_samples.csv")
assert len(inventory) == 58 and len(old) == len(new) == 57
assert [(r["policy"], r["square_id"], r["overall_score"]) for r in old_samples] == [
    (r["policy"], r["square_id"], r["overall_score"]) for r in new_samples]
assert len(new_samples) == 1009
assert [(r["policy"],r["square_id"]) for r in old_samples] == [(r["policy"],r["square_id"]) for r in new_samples]
sample_audit = [{"policy":n["policy"],"square_id":n["square_id"],"rerun_s46":float(n["overall_score"]),
                 "submitted_s46":float(o["overall_score"]),"old_ruc":o["ruc2011"],
                 "current_ruc":n["ruc2011"],"current_oa11cd":n["oa2011_ids"]}
                for o,n in zip(old_samples,new_samples)]
(OUT / "sample-audit.json").write_text(json.dumps(sample_audit,separators=(",",":"))+"\n")
assert all(old[p]["score_mean"] == new[p]["score_mean"] and old[p]["sample_cells"] == new[p]["sample_cells"] for p in old)

submitted = {
    row["policy"]: {"order": int(row["order"]) if row["order"] else "", "site": row["site"]}
    for row in read_csv(SUBMITTED_ORDER)
}
assert len(submitted) == 58 and set(submitted) == {r["policy"] for r in inventory}
assert sorted(r["order"] for r in submitted.values() if r["order"]) == list(range(1,44))
assert sum(bool(r["independent_grade"]) for r in old.values()) == 43

options = {r["policy"]: r for r in read_csv(ROOT / "research/council-2026-12-15/option-grades.csv")}
assert len(options) == 37
samples_by_policy = defaultdict(list)
for row in new_samples:
    samples_by_policy[row["policy"]].append(row)


def grade(value):
    if value >= 90:
        return "A"
    if value < 10:
        return "J"
    return {8:"B",7:"C",6:"D",5:"E",4:"F",3:"G",2:"H",1:"I"}[int(value//10)]


def bounds(samples):
    low = high = 0.0
    tails = Counter()
    for row in samples:
        display = row["peer_percentile_display"]
        if display == "<10":
            high += 10
            tails["below_10"] += 1
        elif display == ">=90":
            low += 90
            high += 100
            tails["at_least_90"] += 1
        else:
            assert row["peer_percentile"]
            low += float(row["peer_percentile"])
            high += float(row["peer_percentile"])
    n = len(samples)
    return low/n, high/n, tails


history = {}
for line in (HERE / "site-chronology.md").read_text().splitlines():
    if not line.startswith("| "):
        continue
    cells = [v.strip() for v in line.strip().strip("|").split("|")]
    if len(cells) >= 6 and cells[0][:1].isdigit():
        history[cells[0]] = {"old_feature": cells[2].replace("&amp;","&"), "relation": cells[5]}
assert len(history) == 58

proxy = json.loads((OUT / "policy410-point-estimate.json").read_text())
records = []
for item in inventory:
    policy = item["policy"]
    row = new.get(policy)
    prior = old.get(policy)
    option = options.get(policy, {})
    published = option.get("grade", "")
    plain_council = published if len(published) == 1 and published in LETTERS else ""
    my_grade = row["independent_grade"] if row else ""
    low = high = ""
    tail_note = ""
    grade_basis = "Published DfT band supports this letter" if my_grade else ""
    grade_status = "Band-supported" if my_grade else ""
    independent_gap = ""
    if row and not my_grade:
        lo, hi, tails = bounds(samples_by_policy[policy])
        low, high = round(lo,3), round(hi,3)
        tail_note = f"{tails['below_10']} below 10; {tails['at_least_90']} at least 90"
        first, last = grade(lo), grade(hi-1e-9)
        if first == last:
            my_grade = first
            grade_basis = "Bounded grade only; exact mixed-peer percentile unavailable"
            grade_status = "Band-supported"
        else:
            my_grade = first
            grade_basis = "Conservative lower grade of published DfT range; upper grade remains possible"
            grade_status = "Conservative floor"
            independent_gap = f"No unique grade: mixed peer classes; DfT tail bounds {lo:.3f} to {hi:.3f} span {first} to {last} ({tail_note}). {my_grade} is the conservative floor"
    if not row:
        my_grade = proxy["illustrative_grade"]
        grade_basis = "Estimated from four named reference points; no numbered site boundary"
        grade_status = "Estimated point proxy"
        independent_gap = "No numbered Policy 4.10 polygon in published KMZ; full-site boundary-based grade unavailable. Four named masterplan points give an illustrative C"
    council_gap = ""
    if not published:
        relation = history[policy]["relation"]
        council_gap = ("No matching 2025 option polygon in the archived map; no published option letter verified" if relation == "No overlap" else
                       "No verified published option letter matched to this policy")
    elif not plain_council:
        council_gap = "Qualified wider/overlapping 2025 option grade; no single verified grade for current extent"
    records.append({
        "policy":policy, "site":item["site"], "published_council_grade":published,
        "council_source_pdf_page":option.get("pages", ""), "council_match":option.get("match", ""),
        "my_grade":my_grade, "my_grade_display":my_grade + (" (floor)" if grade_status == "Conservative floor" else " (point est.)" if grade_status == "Estimated point proxy" else ""),
        "my_grade_status":grade_status, "my_grade_basis":grade_basis,
        "my_full_grade_position":"", "council_position_calculated":"", "my_paired_position_calculated":"",
        "signed_shift_earlier_positive":"", "submitted_grade":prior["independent_grade"] if prior else "",
        "submitted_peer_order":submitted[policy]["order"],
        "submitted_common_grade_position":"", "rerun_common_grade_position":"", "common_position_change":"",
        "raw_s46_mean":float(row["score_mean"]) if row else round(proxy["mean_score"],2),
        "sampled_squares":int(row["sample_cells"]) if row else proxy["sample_count"],
        "sampled_square_change":0 if row else "", "raw_score_change":0 if row else "",
        "peer_display":row["peer_percentile_display"] if row else proxy["peer_percentile_display"],
        "peer_lower_bound":low, "peer_upper_bound":high, "censored_tails":tail_note,
        "boundary_status":"Published numbered polygon" if row else "No numbered polygon; point proxy",
        "2025_map_feature":history[policy]["old_feature"], "2025_to_2026_geometry":history[policy]["relation"],
        "missing_council_reason":council_gap, "missing_independent_reason":independent_gap,
    })

full = [r for r in records if r["my_grade"]]
assert len(full) == 58
supported = [r for r in full if r["my_grade_status"] == "Band-supported"]
assert len(supported) == 49
paired = [r for r in full if len(r["published_council_grade"]) == 1 and r["published_council_grade"] in LETTERS]
common_old = [r for r in records if r["submitted_grade"]]
assert len(common_old) == 43
for row in records:
    if row in full:
        row["my_full_grade_position"] = 1+sum(LETTERS.index(x["my_grade"]) < LETTERS.index(row["my_grade"]) for x in full)
    if row in paired:
        row["council_position_calculated"] = 1+sum(LETTERS.index(x["published_council_grade"]) < LETTERS.index(row["published_council_grade"]) for x in paired)
        row["my_paired_position_calculated"] = 1+sum(LETTERS.index(x["my_grade"]) < LETTERS.index(row["my_grade"]) for x in paired)
        row["signed_shift_earlier_positive"] = row["council_position_calculated"]-row["my_paired_position_calculated"]
    if row in common_old:
        row["submitted_common_grade_position"] = 1+sum(LETTERS.index(x["submitted_grade"]) < LETTERS.index(row["submitted_grade"]) for x in common_old)
        row["rerun_common_grade_position"] = 1+sum(LETTERS.index(x["my_grade"]) < LETTERS.index(row["my_grade"]) for x in common_old)
        row["common_position_change"] = row["submitted_common_grade_position"]-row["rerun_common_grade_position"]

records.sort(key=lambda r: (LETTERS.index(r["my_grade"]),-r["raw_s46_mean"],tuple(map(int,r["policy"].split(".")))))
write_csv(OUT / "site-comparison.csv", records)
(OUT / "site-comparison.json").write_text(json.dumps(records,indent=2)+"\n")
change_rows = [{"policy":r["policy"],"site":r["site"],"submitted_grade":r["submitted_grade"],
                "rerun_grade":r["my_grade"],"submitted_peer_order":r["submitted_peer_order"],
                "submitted_common_grade_position":r["submitted_common_grade_position"],
                "rerun_common_grade_position":r["rerun_common_grade_position"],
                "common_position_change":r["common_position_change"],
                "raw_score_change":r["raw_score_change"],"sampled_square_change":r["sampled_square_change"],
                "reason":r["my_grade_basis"] if r["submitted_grade"] != r["my_grade"] else
                         (r["missing_independent_reason"] or "No result change")}
               for r in sorted(records,key=lambda r:tuple(map(int,r["policy"].split("."))))]
write_csv(OUT / "submitted-vs-rerun.csv",change_rows)
summary={"policy_count":58,"published_polygons":57,"sampled_squares":1009,
         "submitted_independent_grades":43,"rerun_band_supported_grades":len(supported),
         "rerun_conservative_floor_grades":sum(r["my_grade_status"]=="Conservative floor" for r in records),
         "rerun_point_proxy_grades":sum(r["my_grade_status"]=="Estimated point proxy" for r in records),
         "rerun_all_scored":len(full),"point_proxy_only":1,
         "published_council_plain_grades":sum(len(r["published_council_grade"]) == 1 and r["published_council_grade"] in LETTERS for r in records),
         "published_council_qualified_grades":sum(bool(r["published_council_grade"]) and not (len(r["published_council_grade"]) == 1 and r["published_council_grade"] in LETTERS) for r in records),
         "missing_council_grades":sum(not r["published_council_grade"] for r in records),
         "paired_rank_sites":len(paired),
         "new_grades":[{"policy":r["policy"],"grade":r["my_grade"],"status":r["my_grade_status"],"basis":r["my_grade_basis"]} for r in records if not r["submitted_grade"] and r["my_grade"]],
         "existing_grades_changed":[r["policy"] for r in records if r["submitted_grade"] and r["submitted_grade"]!=r["my_grade"]],
         "common_set_positions_changed":[r["policy"] for r in records if r["common_position_change"] not in ("",0)],
         "no_unique_band_supported_grade":[{"policy":r["policy"],"conservative_grade":r["my_grade"],"reason":r["missing_independent_reason"]} for r in records if r["my_grade_status"]=="Conservative floor"],
         "boundary_gap":{"policy":"4.10","proxy_grade":proxy["illustrative_grade"],"reason":next(r["missing_independent_reason"] for r in records if r["policy"]=="4.10")},
         "tie_rule":"Competition rank by grade A to J; every site with the same letter shares its first position, and the next rank skips the tied count. Within a grade, the table displays higher raw S46 first, then policy number; this display order does not break the rank tie.",
         "paired_rule":"Council and analyst grade positions use exactly the same sites with a single verified published option letter and an analyst letter, including clearly marked conservative floors. Positive shift means earlier in the analyst order."}
(OUT / "comparison-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print(json.dumps({k:v for k,v in summary.items() if k in ("policy_count","published_polygons","submitted_independent_grades","rerun_band_supported_grades","rerun_conservative_floor_grades","rerun_point_proxy_grades","rerun_all_scored","paired_rank_sites","missing_council_grades","new_grades","existing_grades_changed","common_set_positions_changed")},indent=2))
