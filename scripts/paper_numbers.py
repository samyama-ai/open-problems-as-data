"""Regenerate the two papers' numbers from the committed result files.

Reads the three summaries in benchmarks/results/ -- dbms-v1-vs-v3.json, ai-v1-vs-v3.json and
verdict-handcheck.json -- and writes benchmarks/results/paper-numbers.json, laid out by the table
each number appears in. Standard library only; no network, no engine, no model.

Two kinds of work happen here:

* Recomputation. The hand-check tables (paper29 Tables VII and VIII) are counted from the 41
  per-verdict records, not copied from the stored totals. Every share, sum and difference a
  paper prints (grounded share, ontology shares, unlinked people, token millions, the 3,856
  graded links, ...) is computed from its component counts.
* Consistency. Before anything is written, the stored totals are checked against the records and
  the component counts they summarise. Any disagreement exits non-zero.

    python3 scripts/paper_numbers.py            # rewrites benchmarks/results/paper-numbers.json
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "benchmarks" / "results"
OUT = RESULTS / "paper-numbers.json"

JUDGEMENTS = ("correct", "partly", "wrong", "cannot_tell")


def load(name: str) -> dict:
    return json.loads((RESULTS / name).read_text())


def pct(part: int, whole: int) -> float:
    return round(100 * part / whole, 1)


def millions(n: int) -> float:
    return round(n / 1e6, 1)


def handcheck_from_items(field: dict) -> dict:
    """Count one field's hand check from its per-verdict records."""
    items = field["items"]
    totals: dict[str, dict[str, int]] = {}
    for verdict in ("solves", "refutes"):
        mine = [it for it in items if it["verdict"] == verdict]
        counts = Counter(it["judgement"] for it in mine)
        totals[verdict] = {j: counts.get(j, 0) for j in JUDGEMENTS}
        totals[verdict]["n"] = len(mine)
    patterns = Counter(it["pattern"] for it in items if it.get("pattern"))
    confidence: dict[str, list[float]] = {}
    for it in items:
        confidence.setdefault(it["judgement"], []).append(it["llm_confidence"])
    mean = {j: round(sum(confidence[j]) / len(confidence[j]), 2) for j in JUDGEMENTS if j in confidence}
    return {"n": len(items), "totals": totals, "patterns": dict(patterns), "mean_confidence": mean}


def main() -> int:
    db = load("dbms-v1-vs-v3.json")
    ai = load("ai-v1-vs-v3.json")
    hc = load("verdict-handcheck.json")

    hc_db = handcheck_from_items(hc["fields"]["dbms"])
    hc_ai = handcheck_from_items(hc["fields"]["ai"])

    dw, aw = db["what_else"], ai["what_else"]
    dv, av = dw["verdicts"], aw["verdicts"]
    onto = aw["ontology_grounding"]
    kinds = ("applications", "subjects", "problems", "methods", "metrics", "datasets_tools")
    graded = ("advances", "restates", "unrelated", "solves", "refutes")

    # ---- consistency: stored totals against the records and counts they summarise ------------
    checks: list[tuple[str, object, object]] = []
    for name, mine in (("dbms", hc_db), ("ai", hc_ai)):
        stored = hc["fields"][name]
        checks += [
            (f"handcheck {name}: n", stored["n"], mine["n"]),
            (f"handcheck {name}: totals", stored["totals"], mine["totals"]),
            (f"handcheck {name}: patterns", stored["patterns"], mine["patterns"]),
            (f"handcheck {name}: mean confidence", stored["mean_llm_confidence_by_judgement"],
             mine["mean_confidence"]),
        ]
    checks += [
        # every solves/refutes verdict the runs produced was hand-checked, not a sample
        ("dbms: hand-checked solves = status-check solves", hc_db["totals"]["solves"]["n"], dv["solves"]),
        ("dbms: hand-checked refutes = status-check refutes", hc_db["totals"]["refutes"]["n"], dv["refutes"]),
        ("ai: hand-checked solves = status-check solves", hc_ai["totals"]["solves"]["n"], av["solves"]),
        ("ai: hand-checked refutes = status-check refutes", hc_ai["totals"]["refutes"]["n"], av["refutes"]),
        ("dbms: unresolved = catalog papers - matched", db["bridge"]["papers_unresolved"],
         db["bridge"]["catalog_papers"] - db["bridge"]["papers_matched"]),
        ("ai: matched = by DOI + by arXiv + by title/year", ai["bridge"]["matched"],
         ai["bridge"]["by_doi"] + ai["bridge"]["by_arxiv"] + ai["bridge"]["by_title_year"]),
        ("ai: unmatched = catalog papers - matched", ai["bridge"]["unmatched"],
         ai["bridge"]["catalog_papers"] - ai["bridge"]["matched"]),
        ("ai: unlinked = catalog people - linked", ai["people"]["unlinked"],
         ai["people"]["catalog_people"] - ai["people"]["linked"]),
        ("ai: same rows = identical + tie order only", ai["original_queries"]["same_rows"],
         ai["original_queries"]["identical_order"] + ai["original_queries"]["tie_order_only"]),
        ("ai: queries = same rows + LIMIT tie", ai["original_queries"]["queries"],
         ai["original_queries"]["same_rows"] + ai["original_queries"]["limit_tie_differs"]),
        ("dbms: attempted = sum of outcomes", db["totals"]["attempted"],
         sum(db["totals"][k] for k in ("better", "same_corroborated", "no_change", "answered_unverified"))),
        ("dbms: limited + refused = attempted + not attempted",
         db["totals"]["v1_limited"] + db["totals"]["v1_refused"],
         db["totals"]["attempted"] + db["totals"]["other_limited_not_attempted"]),
        ("ai: attempted = sum of outcomes", ai["totals"]["attempted"],
         sum(ai["totals"][k] for k in ("better", "refused_to_answered", "refused_to_partly_answered",
                                       "mixed", "same", "no_change"))),
        ("ai: rows = attempted + not attempted", ai["totals"]["rows"],
         ai["totals"]["attempted"] + ai["totals"]["not_attempted"]),
        ("dbms: verdicts incl. none = EVIDENCE_FOR links", sum(dv[k] for k in graded) + dv["none"],
         dw["evidence"]["evidence_links"]),
        ("ai: verdicts incl. none = EVIDENCE_FOR links", sum(av[k] for k in graded) + av["none"],
         aw["evidence_links"]),
        ("dbms: graded verdicts = papers checked", sum(dv[k] for k in graded), dv["papers_checked"]),
        ("dbms: grounded = same + narrower", dw["grounding"]["grounded"],
         dw["grounding"]["same"] + dw["grounding"]["narrower"]),
        ("dbms: grounded share", dw["grounding"]["grounded_pct"],
         pct(dw["grounding"]["grounded"], dw["grounding"]["paper_problems"])),
        ("ai: grounded = same + narrower", aw["catalog_grounding"]["placed"],
         aw["catalog_grounding"]["same"] + aw["catalog_grounding"]["narrower"]),
        ("ai: grounded share", aw["catalog_grounding"]["percent"],
         pct(aw["catalog_grounding"]["placed"], aw["catalog_grounding"]["of"])),
        ("ai: ontology placed = sum over kinds", onto["placed"],
         sum(onto[k]["same"] + onto[k]["narrower"] for k in kinds)),
        ("ai: ontology extracted = sum over kinds", onto["of"], sum(onto[k]["of"] for k in kinds)),
        ("ai: ontology share, all", onto["percent"], pct(onto["placed"], onto["of"])),
        ("dbms: ideas = sum by status", dw["ideas"]["total"],
         sum(dw["ideas"][k] for k in ("open", "partially_solved", "empirically_open"))),
        ("ai: ideas = sum by status", aw["ideas"]["total"], sum(aw["ideas"]["by_status"].values())),
        ("dbms: snapshot MB", db["source"]["v3"]["snapshot_mb"],
         millions(db["source"]["v3"]["snapshot_bytes_logged"])),
    ]
    checks += [(f"ai: ontology share, {k}", onto[k]["percent"],
                pct(onto[k]["same"] + onto[k]["narrower"], onto[k]["of"])) for k in kinds]
    for name, cost, calls in (("dbms", db["cost"], "calls"), ("ai", ai["cost"], "llm_calls")):
        models = cost["by_model"].values()
        checks += [
            (f"{name}: calls = sum by model", cost[calls], sum(m["calls"] for m in models)),
            (f"{name}: batch calls = sum by model", cost["batch_calls"], sum(m["batch_calls"] for m in models)),
        ]
    for key in ("input_tokens", "output_tokens"):
        checks.append((f"ai: {key} = sum by model", ai["cost"][key],
                       sum(m[key] for m in ai["cost"]["by_model"].values())))

    failed = [(name, a, b) for name, a, b in checks if a != b]
    for name, stored, computed in failed:
        print(f"INCONSISTENT  {name}: stored {stored!r}, computed {computed!r}", file=sys.stderr)
    if failed:
        return 1

    # ---- the numbers, by table ---------------------------------------------------------------
    def row(d, a):
        return {"Databases": d, "AI": a}

    hc_all = {j: sum(f["totals"][v][j] for f in (hc_db, hc_ai) for v in ("solves", "refutes"))
              for j in ("correct", "partly", "wrong")}
    patterns = Counter(hc_db["patterns"]) + Counter(hc_ai["patterns"])
    links_db = sum(dv[k] for k in graded) + dv["none"]
    links_ai = sum(av[k] for k in graded) + av["none"]
    deep_ai = min(ai["cost"]["by_model"].values(), key=lambda m: m["calls"])  # the model used sparingly
    dq, aq = db["limited"], ai["limited"]

    out = {
        "_about": "Generated by scripts/paper_numbers.py from benchmarks/results/*.json. "
                  "Do not edit by hand; run ./run.sh.",
        "paper29 Table II: the two fields": {
            "Catalog problems": row(dw["evidence"]["catalog_problems"], aw["catalog_problems"]),
            "Catalog papers": row(db["bridge"]["catalog_papers"], ai["bridge"]["catalog_papers"]),
            "Catalog people": row(db["bridge"]["catalog_people"], ai["people"]["catalog_people"]),
            "Seed researchers": row(db["bridge"]["seed_researchers"], ai["seeds"]),
            "V1 nodes": row(db["source"]["v1"]["nodes"], ai["source"]["v1"]["nodes"]),
            "V1 edges": row(db["source"]["v1"]["edges"], ai["source"]["v1"]["edges"]),
            "V3 nodes": row(db["graph"]["nodes"], ai["graph"]["nodes"]),
            "V3 edges": row(db["graph"]["edges"], ai["graph"]["edges"]),
            "V3 works in evidence layer": row(None, ai["graph"]["works"]),
            "Benchmark questions": row(db["original_queries"]["questions"], ai["original_queries"]["queries"]),
            "Run date": row(db["source"]["v3"]["run_date"], ai["source"]["v3"]["run_date"]),
        },
        "paper29 Section V-A: non-regression (paper28 Table I, 'Same answer')": {
            "Databases: answerable / identical": [db["original_queries"]["answerable"],
                                                  db["original_queries"]["identical"]],
            "AI: queries / same rows": [ai["original_queries"]["queries"], ai["original_queries"]["same_rows"]],
            "AI: identical row for row": ai["original_queries"]["identical_order"],
            "AI: tie order only": ai["original_queries"]["tie_order_only"],
            "AI: must-be-empty queries": ai["original_queries"]["expect_empty"],
        },
        "paper29 Table III: questions V1 answered in part or refused, on V3": {
            "DB papers after 2015": [dq["Q19"]["v1_papers_after_2015"], dq["Q19"]["v3_evidence_after_2015"],
                                     dq["Q19"]["v3_new_to_catalog"]],
            "DB verified by an index (V1 DOI, papers; V3 matched, neither)": [
                dq["Q21"]["v1_doi"], dq["Q21"]["papers"], dq["Q21"]["v3_in_openalex"],
                dq["Q21"]["v3_neither_doi_nor_match"]],
            "DB references no source verifies": [dq["Q22"]["v1_unverified"],
                                                 dq["Q22"]["v3_unverified_not_in_openalex"]],
            "DB researchers with an ORCID": [dq["Q26"]["v1_rows"], dq["Q26"]["v3_researchers_with_orcid"]],
            "DB name variants of one researcher": [dq["Q28"]["v1_nodes"], dq["Q28"]["v3_openalex_authors"]],
            "DB open problems nobody works on": [dq["Q42"]["v1_open_problems_nobody"],
                                                 dq["Q42"]["v3_open_problems_nobody"]],
            "DB open problems citing nothing after 2015": [dq["Q45"]["v1_open_no_recent"],
                                                           dq["Q45"]["v3_open_no_recent"]],
            "DB papers with citation counts": dq["Q46"]["v3_papers_with_cited_by"],
            "DB solves verdicts / suggested changes": [dq["Q47"]["v3_solves_verdicts"],
                                                       dq["Q47"]["v3_status_suggestions"]],
            "DB funders / catalog papers with funder names": [dq["Q48"]["v3_funders_for_x"],
                                                              dq["Q48"]["v3_catalog_papers_with_funders"]],
            "AI methods / cited papers matched / cited papers": [aq["Q12"]["v3_methods"],
                                                                 aq["Q12"]["v3_cited_papers_matched"],
                                                                 aq["Q12"]["cited_papers"]],
            "AI methods used for the most problems": [aq["Q25"]["v3_literature_review_problems"],
                                                      aq["Q25"]["v3_compute_optimal_scaling_problems"],
                                                      aq["Q25"]["v3_sft_problems"], aq["Q25"]["v3_lora_problems"]],
            "AI problems for LoRA": aq["Q27"]["v3_lora_problems"],
            "AI top co-authors (V1 shared; V3)": [aq["Q24"]["v1_mike_lewis_shared"],
                                                  aq["Q24"]["v3_mike_lewis_coauthor"],
                                                  aq["Q24"]["v3_hajishirzi"], aq["Q24"]["v3_sewon_min"]],
            "AI researchers with an ORCID": [aq["Q43"]["v1"], aq["Q43"]["v3"]],
            "AI recent work (V1 newest year; V3 2026 works, not catalog)": [
                aq["Q45"]["v1_newest_cited_year"], aq["Q45"]["v3_works_2026"],
                aq["Q45"]["v3_works_2026_not_catalog"]],
            "AI open problems with no lab (V1; V3; no evidence either)": [
                aq["Q48"]["v1_open_no_lab"], aq["Q48"]["v3_open_no_lab"], aq["Q48"]["v3_no_lab_no_evidence"]],
            "AI papers with citation counts": aq["Q42"]["v3_papers_with_cited_by"],
            "AI solves / refutes / suggested changes": [aq["Q47"]["v3_solves"], aq["Q47"]["v3_refutes"],
                                                        aq["Q47"]["v3_suggested_status_changes"]],
        },
        "paper29 Section V-B: V1-limited questions on V3 (paper28 Table I)": {
            "Databases: V1 limited / refused": [db["totals"]["v1_limited"], db["totals"]["v1_refused"]],
            "Databases: attempted / better / same, corroborated / no change / unverified": [
                db["totals"]["attempted"], db["totals"]["better"], db["totals"]["same_corroborated"],
                db["totals"]["no_change"], db["totals"]["answered_unverified"]],
            "AI: questions / attempted / better / refused->answered / refused->partly / mixed / same / no change": [
                ai["totals"]["rows"], ai["totals"]["attempted"], ai["totals"]["better"],
                ai["totals"]["refused_to_answered"], ai["totals"]["refused_to_partly_answered"],
                ai["totals"]["mixed"], ai["totals"]["same"], ai["totals"]["no_change"]],
        },
        "paper29 Table IV: evidence reaching the catalog's problems": {
            "Catalog problems": row(dw["evidence"]["catalog_problems"], aw["catalog_problems"]),
            "with at least one evidence work": row(dw["evidence"]["problems_with_evidence"],
                                                   aw["problems_with_evidence"]),
            "Evidence works": row(dw["evidence"]["evidence_works"], aw["evidence_works"]),
            "EVIDENCE_FOR links": row(dw["evidence"]["evidence_links"], aw["evidence_links"]),
            "with works from outside the catalog": row(dw["evidence"]["problems_with_outside_papers"],
                                                       aw["problems_with_non_catalog_works"]),
            "those works": row(dw["evidence"]["outside_works"], aw["non_catalog_works"]),
            "with works they do not cite": row(None, aw["problems_with_uncited_works"]),
            "Per-paper problems extracted": row(dw["grounding"]["paper_problems"], aw["catalog_grounding"]["of"]),
            "grounded to a catalog problem": row(dw["grounding"]["same"] + dw["grounding"]["narrower"],
                                                 aw["catalog_grounding"]["same"] + aw["catalog_grounding"]["narrower"]),
            "as the same problem": row(dw["grounding"]["same"], aw["catalog_grounding"]["same"]),
            "as a narrower problem": row(dw["grounding"]["narrower"], aw["catalog_grounding"]["narrower"]),
            "Grounded share (%)": row(
                pct(dw["grounding"]["same"] + dw["grounding"]["narrower"], dw["grounding"]["paper_problems"]),
                pct(aw["catalog_grounding"]["same"] + aw["catalog_grounding"]["narrower"],
                    aw["catalog_grounding"]["of"])),
        },
        "paper29 Table V: the bridge": {
            "Catalog papers": row(db["bridge"]["catalog_papers"], ai["bridge"]["catalog_papers"]),
            "matched": row(db["bridge"]["papers_matched"],
                           ai["bridge"]["by_doi"] + ai["bridge"]["by_arxiv"] + ai["bridge"]["by_title_year"]),
            "by DOI": row(None, ai["bridge"]["by_doi"]),
            "by arXiv id": row(None, ai["bridge"]["by_arxiv"]),
            "by title and year": row(None, ai["bridge"]["by_title_year"]),
            "unmatched": row(db["bridge"]["catalog_papers"] - db["bridge"]["papers_matched"],
                             ai["bridge"]["catalog_papers"] - ai["bridge"]["matched"]),
            "Works claimed by two catalog papers": row(None, ai["bridge"]["works_with_two_catalog_papers"]),
            "AI catalog papers carrying a DOI": ai["bridge"]["catalog_papers_with_doi"],
            "Catalog people": row(db["bridge"]["catalog_people"], ai["people"]["catalog_people"]),
            "linked": row(db["bridge"]["people_matched"], ai["people"]["linked"]),
            "unlinked": row(db["bridge"]["catalog_people"] - db["bridge"]["people_matched"],
                            ai["people"]["catalog_people"] - ai["people"]["linked"]),
            "Distinct authors matched": row(db["bridge"]["distinct_authors_matched"],
                                            ai["people"]["openalex_authors"]),
            "Authors covering several catalog nodes": row(None, ai["people"]["authors_with_several_catalog_nodes"]),
            "catalog nodes on those": row(None, ai["people"]["catalog_nodes_on_those"]),
        },
        "paper29 Table VI: verdicts produced by the status check": {
            **{k: row(dv[k], av[k]) for k in graded},
            "none (not reached)": row(dv["none"], av["none"]),
            "Status changes suggested": row(dq["Q47"]["v3_status_suggestions"], aw["status_changes_suggested"]),
            "Open problems checked": row(dv["open_problems_checked"], aw["status_checked"]),
            "Papers checked (DB)": dv["papers_checked"],
            "Papers read per problem": dv["status_papers_per_problem"],
            "Graded links, both fields": links_db + links_ai,
            "solves, both fields": dv["solves"] + av["solves"],
            "Status changes suggested, both fields": dq["Q47"]["v3_status_suggestions"]
                                                     + aw["status_changes_suggested"],
            "AI problems with a refutes verdict": aq["Q47"]["v3_refuted_problems"],
        },
        "paper29 Table VII: hand check, counted from the 41 records": {
            "AI solves": hc_ai["totals"]["solves"],
            "AI refutes": hc_ai["totals"]["refutes"],
            "DB solves": hc_db["totals"]["solves"],
            "DB refutes": hc_db["totals"]["refutes"],
            "All": {"n": hc_db["n"] + hc_ai["n"], **hc_all},
            "solves closing the central question / all solves": [
                hc_db["totals"]["solves"]["correct"] + hc_ai["totals"]["solves"]["correct"],
                hc_db["totals"]["solves"]["n"] + hc_ai["totals"]["solves"]["n"]],
            "refutes, both fields": hc_db["totals"]["refutes"]["n"] + hc_ai["totals"]["refutes"]["n"],
            "mean model confidence by judgement": row(hc_db["mean_confidence"], hc_ai["mean_confidence"]),
        },
        "paper29 Table VIII: failure patterns, counted from the 41 records": {
            "methods fail, read as refuting": patterns["methods_fail"],
            "settles a sub-case only": patterns["subcase"],
            "adjacent or restricted setting": patterns["adjacent"],
            "answers or advances a sub-question, labelled refutes": patterns["answers"],
            "refutes a rival explanation or prior result": patterns["rival"],
            "source paper of the phenomenon, labelled refutes": patterns["source"],
            "performance comparison read as refutation": patterns["comparison"],
            "records with no failure pattern (judged correct)": hc_db["n"] + hc_ai["n"] - sum(patterns.values()),
        },
        "paper29 Table IX: ontology grounding (AI run)": {
            "vocabulary classes": onto["classes"],
            "refused for naming a class not offered": onto["refused"],
            **{k: {"extracted": onto[k]["of"], "placed_pct": pct(onto[k]["same"] + onto[k]["narrower"], onto[k]["of"])}
               for k in kinds},
            "all": {"extracted": sum(onto[k]["of"] for k in kinds),
                    "placed_pct": pct(sum(onto[k]["same"] + onto[k]["narrower"] for k in kinds),
                                      sum(onto[k]["of"] for k in kinds))},
        },
        "paper29 Table X: model cost of one full build": {
            "Model calls": row(db["cost"]["calls"], ai["cost"]["llm_calls"]),
            "through a batch API": row(db["cost"]["batch_calls"], ai["cost"]["batch_calls"]),
            "Input tokens (M)": row(millions(db["cost"]["input_tokens"]), millions(ai["cost"]["input_tokens"])),
            "Output tokens (M)": row(millions(db["cost"]["output_tokens"]), millions(ai["cost"]["output_tokens"])),
            "Web searches": row(db["cost"]["web_search_requests"], ai["cost"]["web_searches"]),
            "Snapshot size (MB)": row(millions(db["source"]["v3"]["snapshot_bytes_logged"]),
                                      millions(ai["source"]["v3"]["snapshot_bytes"])),
            "AI deep-model calls / input tokens (M)": [deep_ai["calls"], millions(deep_ai["input_tokens"])],
            "Dollar figure": db["cost"]["dollars"],
        },
        "ideas (paper29 prose, paper28 Table I)": {
            "generated": row(dw["ideas"]["total"], aw["ideas"]["total"]),
            "on offered open problems (AI)": aw["ideas"]["target_offered_open"],
            "rejected for naming an unoffered problem": row(dw["ideas"]["rejected"], aw["ideas"]["rejected"]),
            "generated, both fields": dw["ideas"]["total"] + aw["ideas"]["total"],
        },
        "other numbers in the prose": {
            "first DB build, 'papers the catalog cites' (quoted, not recomputable)":
                db["original_queries"]["first_build_q19_cited_papers"],
            "AI: problems citing the work with the wrong abstract": ai["data_issues"]["wrong_abstract_citing_problems"],
            "AI: works whose abstract shares no title word / works scanned": [
                ai["data_issues"]["works_abstract_no_title_word"], ai["data_issues"]["works_scanned"]],
            "DB: last evidence year for the Q12 example": dq["Q12"]["v3_last_evidence_year"],
        },
    }

    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(checks)} consistency checks passed; wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
