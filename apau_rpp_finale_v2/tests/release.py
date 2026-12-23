"""Check this local pilot as shipped. No writing to tasks, original recordings or archives.
Cross-check the independent replay reports, the actual ZIP contents, session lines,
public material, custody instructions, and previous scoring evidence in the same run.
Run from a complete local development copy with the original library.
"""
import csv
import hashlib
import io
import json
import os
import re
import zipfile
from collections import Counter, defaultdict
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LIB = Path(os.environ.get("RPP_LIBRARY", ROOT.parent/"apau_rpp_library")).resolve()
DIST, REVIEW = ROOT/"dist", ROOT/"review"
OUT = REVIEW/"final_checks.json"
PILOT = [f"r0{n}" for n in range(1, 7)]
ALL = PILOT + ["r07"]
ROLES = ("input", "listener", "evaluator")
checks = Counter()

def need(ok, area, detail=""):
    if not ok:
        raise ValueError(f"{area} | {detail}")
    checks[area] += 1

def get(path):
    return json.loads((ROOT/path).read_text("utf-8-sig"))

def log(name):
    return get(REVIEW/(name+".json"))

def rows(path):
    with (ROOT/path).open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))

@lru_cache(maxsize=None)
def sha(path):
    with (ROOT/path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def zipsha(z, name):
    with z.open(name) as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def index(items, key):
    result = {key(item):item for item in items}
    need(len(result)==len(items), "unique rows", str(key))
    return result

state = get("release_status.json")
manifest = get("dist/manifest.json")
mh = sha(DIST/"manifest.json")
package = log("packages_verified")
rebuilt = log("rebuilt")
pcm = log("pcm_verified")
matrix = log("matrices_verified")
source = log("sources_verified")
windows = log("windows")
exposure = log("exposure")
reg = log("regression")
flow = log("workflow")
web = log("browser_checks")
iso = log("isolation")
scan = log("opportunities")
summary = index(rows("review/results.csv"), lambda row: row["id"])
archives = index(manifest, lambda row: (row["task"],row["role"]))
records = index(rebuilt["archives"], lambda row: row["name"])
works = index(rows("review/works.csv"), lambda row: (row["task"],row["reel"]))
media = index(rows("review/source_ledger.csv"), lambda row: (row["task"],row["output"]))
versions = index(rows("review/versions.csv"), lambda row: (row["task"],row["id"]))
browsed = index(web["results"], lambda row: row["task"])
cited = defaultdict(list)
details = {}
cache_hits = set()

def globals_check():
    need(state["eligible_for_internal_listening"]==PILOT and state["hold"]==["r07"], "eligibility")
    need(not any(state[k] for k in ("unseen_claim","training_allowed","external_uploads_this_revision",
             "public_release","human_records","formal_scores")), "rights and review")
    need(all(state[k]=="PENDING" for k in ("independent_listening","reference_confirmation","submission_review",
             "independent_code_only_model","human_difficulty","copyright_clearance")), "pending states")
    for group in (state["tasks"],summary,package["tasks"],pcm["tasks"],matrix["tasks"],
                  source["tasks"],windows["tasks"],reg["tasks"],flow["tasks"],browsed,iso,exposure["tasks"]):
        need(sorted(group)==ALL,"task presence")
    need(package["status"]=="PASS_ARCHIVE_REPLAY" and not package["human_review"],"archive replay")
    need(mh==package["sha256_manifest"]==matrix["manifest_sha256"]==pcm["manifest_sha256"],"one manifest")
    need(pcm["status"]=="PASS_ALL_SOURCE_FRAMES" and not pcm["independent_audibility"],"frame report")
    need(matrix["status"]=="PASS_RECOMPUTED_ZIP_DECISIONS_AND_SCORES" and not matrix["independent_model_trial"],"matrix report")
    need(source["status"]==state["source_check"]=="PASS_SOURCE_CONSISTENCY" and not source["independent_human"],"session report")
    need(windows["status"]=="PASS_TIMING_WINDOWS", "timing report")
    need(reg["status"]=="PASS" and flow["status"]=="TESTS_ONLY" and flow["retained_human_signoffs"]==0,"test scope")
    for results, count, expected in ((reg,"regression",371),(flow,"workflow_tests",363)):
        need(sum(len(v["checks"]) for v in results["tasks"].values())==results["count"]==state[count]==expected, "test count", count)
    need(not web["errors"] and not web["network"] and web["home"] and
         set(web["forms"])=={"REFERENCE_REVIEW_V2","SUBMISSION_REVIEW_V2","ADJUDICATION_V2"},"browser report")
    need(rebuilt["status"]=="PASS_CLEAN_REBUILD" and rebuilt["model_inference_repeated"] and
         rebuilt["original_recordings"] and not rebuilt["old_answer_keys"] and not rebuilt["independent_human"],"rebuild scope")
    need(rebuilt["analyses"]==59 and not rebuilt["analysis_hash_changes"] and not rebuilt["differing_entries"],"rebuild results")
    need(len(rebuilt["identical_reports"])==27 and
         all(ok and (ROOT/name).is_file() for name,ok in rebuilt["identical_reports"].items()),"rebuild output")
    need(len(archives)==len(records)==package["file_count"]==21,"archive count")
    need(sum(row["bytes"] for row in manifest)==package["archive_bytes"],"archive bytes")
    need(sorted(row["path"] for row in manifest)==sorted(p.relative_to(DIST).as_posix() for p in DIST.rglob("*.zip")),"no stray archives")
    checksums = (DIST/"SHA256SUMS.txt").read_text("utf-8-sig").splitlines()
    need(checksums==[row["sha256"]+"  "+row["path"] for row in manifest],"digest list")
    need(len(works)==68 and len(media)==86 and len(versions)==71,"ledger lengths")
    need(state["measured_limits"]["program_gross_norm"]==35 and state["measured_limits"]["program_final_norm"]==30,"diagnostic thresholds")

def archive_check(t, role):
    status = state["tasks"][t]
    row = archives[t,role]
    pilot = t in PILOT
    name = ("" if pilot else "hold/")+f"{role}/{t}.zip"
    path = DIST/name
    tag = f"{t}/{role}"
    need(row["path"]==name and status["roles"][role]=="dist/"+name,"role paths",tag)
    need(row["eligible_for_pilot"] is pilot and not row["formal_release"] and row["distribution"]=="LOCAL_ONLY","local only",tag)
    need(path.stat().st_size==row["bytes"] and sha(path)==row["sha256"],"actual ZIP",tag)
    need(Path(str(path)+".sha256").read_text("utf-8-sig").strip()==row["sha256"]+"  "+path.name,"sidecar",tag)
    old = package["tasks"][t]["archives"][role]
    need(old["name"]==name and all(old[k]==row[k] for k in ("bytes","files","sha256")),"replayed ZIP",tag)
    other = records[name]
    need(other["identical"] and other["original"]==other["rebuilt"]==row["sha256"],"rebuilt ZIP",tag)
    base = ROOT/"tasks"/t
    with zipfile.ZipFile(path) as z:
        files = set(z.namelist())
        need(len(files)==len(z.namelist())==row["files"],"ZIP entries",tag)
        if role!="evaluator":
            boundary = iso[t][role]
            need(boundary["file_count"]==len(files) and boundary["answer_files"]==0 and
                 all(boundary[k] for k in ("strict_allowlist","public_text_scan","answer_coordinate_scan","wav_header_only")),"role isolation",tag)
            root = base/role
            audio = {"audio/"+x["file"] for x in pcm["tasks"][t]["waves"]}
            allowed = {"index.html","readme.md"} if role=="listener" else {
                "index.html","answer.stub.json","job.json","prompt.md","render.py","requirements.txt","usage.md"}
            need(files==allowed|audio and len(audio)==boundary["audio"], "public contents",tag)
            for n in sorted(files):
                need(zipsha(z,n)==sha(root/n),"public file equality",tag+" "+n)
            return
        def j(n):
            return json.loads(z.read(n))
        metadata = j("release_status.json")
        need(metadata["role"]=="EVALUATOR_ONLY" and metadata["task"]==t and metadata["release"]==status["status"]
             and not metadata["training"] and metadata["copyright"]=="REDISTRIBUTION_UNVERIFIED"
             and not metadata["unseen_claim"] and metadata["formal_score"] is None
             and metadata["independent_model"]==metadata["human_reference"]=="PENDING","private status",t)
        need(metadata["inputs"]==archives[t,"input"]["sha256"]==status["question_sha256"]
             and metadata["listener"]==archives[t,"listener"]["sha256"]==zipsha(z,"distribution/listener.zip"),"embedded distribution",t)
        evidence = {"diagnostics":status, "browser":browsed[t], "isolation":iso[t], "regression":reg["tasks"][t],
                    "sources_verified":source["tasks"][t], "known_exposure":exposure["tasks"][t],
                    "windows":windows["tasks"][t], "workflow":flow["tasks"][t]}
        for name,value in evidence.items():
            need(j(f"evidence/{name}.json")==value,"embedded evidence",t+" "+name)
        lock = j("private/lock.json")
        need(lock==get(base/"private/lock.json") and len(lock)==package["tasks"][t]["standalone_replay"]["locked"],"lock count",t)
        need({"private/source_check.json","private/ledger.json","private/reference.json","private/rubric.json",
              "input/job.json","input/prompt.md","evaluate.py","listening.py","signoff.py"}.issubset(lock),"locked essentials",t)
        need(set(lock)|{"private/lock.json"}=={n for n in files if n.startswith(("private/","input/")) or n.endswith(".py") and "/" not in n},"lock coverage",t)
        for n,h in lock.items():
            need(h==sha(base/n)==zipsha(z,n),"same private files",t+" "+n)
        for name in ("README.md", "private/lock.json"):
            need(zipsha(z,name)==sha(base/name),"same assessor instructions",t+" "+name)
        for mode,record in matrix["tasks"][t].items():
            need(zipsha(z,f"evidence/{mode}/matrix.csv")==record["matrix_sha256"],"archived matrix",t+mode)
            for n,h in record["scripts"].items():
                need(zipsha(z,"evidence/tools/"+n)==sha(ROOT/"tools"/n)==h,"archived controls",n)


def proof_check(item):
    # Compare every retained text line against the actual selected save, not its alternate.
    lines = (LIB/item["project"]).read_text("utf-8-sig", errors="replace").splitlines()
    for n, expected in item["raw_lines"].items():
        need(0<int(n)<=len(lines) and lines[int(n)-1].strip()==expected,"original RPP lines",(item["project"],n))
    return len(item["raw_lines"])

def session_check(t):
    base = ROOT/"tasks"/t
    task = state["tasks"][t]
    j = get(base/"input/job.json")
    proof, ledger, ref, rubric, audition = [
        get(base/"private"/(k+".json")) for k in ("source_check","ledger","reference","rubric","audition")]
    need(j["task"]==ref["task"]==rubric["task"]==t==task["id"] and j["title"]==task["title"],"job identity",t)
    need(ref["authority"]=="PREEXISTING_SESSION_EVENTS" and ref["audibility"]=="PENDING","event basis",t)
    need(rubric["deductions"]==[] and rubric["answer_contract"]=="input/job.json" and
         [(z["id"],z["route"],z["weight"]) for z in rubric["checks"]]==
         [("P","PROGRAM",80),("T","TEXT",8),("A1","AUDIO",6),("A2","AUDIO",6)],"allocation",t)
    need(rubric["checks"][0]["pass_rule"]==j["marking"] and
         [z["gt"] for z in rubric["checks"][1:]]==j["review"],"published scoring terms",t)
    reels = index(j["reels"],lambda x:x["id"])
    proof_reels = index(proof["reels"],lambda x:x["roll"])
    need(set(reels)==set(ledger["projects"])==set(proof_reels)==set(audition) and len(reels)==task["reels"],"roll index",t)
    need(sum(r["duration"] for r in reels.values())==task["duration_s"],"roll time",t)
    targets = index(ref["targets"],lambda x:x["id"])
    nopt = sum(bool(x.get("optional")) for x in targets.values())
    need(len(targets)==task["targets"]==task["optional"]+task["mandatory"] and task["optional"]==nopt,"obligations",t)
    need(sum(len(x["witness"]) for x in targets.values())==task["note_or_marker_records"],"cited records",t)
    seen, lines = set(),0
    for rid,r in proof_reels.items():
        current = ledger["projects"][rid]
        work = works[t,rid]
        need(work["active"]==str(t in PILOT) and work["used_region_in_PE"]==str(rid in task["known_overlap_reels"]),"work status",(t,rid))
        need(work["project"]==r["project"]==current["project"] and
             work["project_sha256"]==current["rpp_sha256"]==sha(LIB/r["project"]),"session hash",(t,rid))
        need(current["audio_sha256"]==sha(LIB/current["media"]),"main recording hash",(t,rid))
        need(float(work["entry_start"])==current["start_s"]==r["source_begin"] and
             float(work["duration_s"])==current["duration_s"]==reels[rid]["duration"],"recording clock",(t,rid))
        lines += proof_check(r)
        for clip in audition[rid]["clips"]:
            f = (base/"private"/clip["path"]).resolve()
            need(f.is_relative_to(base) and f.is_file() and f.suffix==".wav","audition source",f)
        for e in r["events"]:
            eid = e["id"]
            x = targets[eid]
            need(eid not in seen and x["roll"]==rid==versions[t,eid]["roll"] and
                 versions[t,eid]["reference"]==r["project"],"version ledger",(t,eid))
            seen.add(eid)
            need(e["recomputed"] and x["values"]==e["values"] and len(x["witness"])==e["proof_lines"]>0
                 and bool(x["source_rule"]),"recomputed source event",(t,eid))
            for w in x["witness"]:
                need(all(str(w[key]) in r["raw_lines"] for key in ("line","end_line") if key in w)
                     and "line" in w,"evidence line coverage",(t,eid))
    need(seen==set(targets),"no invented or omitted event",t)
    need(sum(not x["events"] for x in proof_reels.values())==task["negative_reels"],"no-event reels",t)
    files = index(ledger["audio"],lambda x:x["output"])
    measured = index(pcm["tasks"][t]["waves"],lambda x:x["file"])
    need(pcm["tasks"][t]["zip_sha256"]==task["question_sha256"],"audio version",t)
    need(set(files)==set(measured)=={f for r in reels.values() for f in r["files"]} and len(files)==task["verified_files"],"wave count",t)
    need(sum(w["samples_checked"] for w in proof["waveforms"])==task["frames_inspected"],"sample count",t)
    for name,item in files.items():
        wav = measured[name]
        reel = reels[item["roll"]]
        need({k:str(v) for k,v in item.items()}==media[t,name],"file ledger",(t,name))
        need(name in reel["files"] and item["frames"]==wav["stereo_frames"]==reel["duration"]*48000
             and item["end_sample"]-item["start_sample"]==reel["duration"]*item["source_rate"],"sample boundaries",(t,name))
        need(item["sha256"]==wav["sha256"]==sha(base/"input/audio"/name)==sha(base/"listener/audio"/name),"identical input and first listen",(t,name))
        need(wav["peak_error"]<0.00000035 and wav["source_sha256"]==item["source_sha256"]==sha(LIB/item["original"]),"original media",(t,name))
        cited[item["source_sha256"]].append((item["start_sample"],item["end_sample"],t,name))
    need(all(task[k]==v for k,v in source["tasks"][t].items()) and windows["tasks"][t]["status"]=="PASS","replay consistency",t)
    return {"raw_line_checks":lines,"source_events":len(seen),"audio_files":len(files),"locked_files":len(get(base/"private/lock.json"))}

def score_check(t):
    d = state["tasks"][t]
    line = summary[t]
    pilot = t in PILOT
    need(d["formal_score"] is None and not d["confirmed_human_reference"] and line["formal_score"]=="","no formal scores",t)
    need(d["status"]==("LOCAL_PILOT_ONLY" if pilot else "HOLD_DIAGNOSTIC"),"pilot vs hold",t)
    for k in set(line)&set(d)-{"formal_score"}:
        need(line[k]==str(d[k]),"score table",(t,k,line[k],d[k]))
    need(float(line["highest_guess"])==d["random"]["max"] and line["winning_method"]==d["best"]["label"],"published maxima",t)
    v = reg["tasks"][t]
    w = flow["tasks"][t]
    b = browsed[t]
    a = package["tasks"][t]
    need(v["status"]=="PASS" and v["source_replay"]==v["independent_float_replay"]==100 and
         v["final_score"] is None and w["test_only"] and w["human_reviews"]==0 and w["final_score"] is None,"engineering only",t)
    need(b["roles"]==3 and b["rolls"]==d["reels"] and b["exported"] and b["draft_reload"] and b["audio"]
         and b["review_switch"] and b["source_check"]==100 and not b["human"],"workbench exercise",t)
    need(a["source_verified"]["events"]==d["targets"] and a["identical_shared_input"] and
         a["verified_role_boundaries"] and a["missing_resource_is_eval_error"] and
         a["regressions"]==len(v["checks"]) and a["workflow_checks"]==len(w["checks"]),"archive tests",t)
    replay = a["standalone_replay"]
    need(replay["check"]=="ENGINEERING_ONLY" and replay["final_score"] is None
         and all(r["bit_identical"] and r["gross"]==r["net"] for r in replay["replays"]),"representative prints",t)
    n,ndsp,over,combinations=0,0,0,0
    guessed,unfiltered,filtered=[],[],[]
    distinct = set()
    for mode,m in matrix["tasks"][t].items():
        f = REVIEW/"controls"/mode/t/"matrix.csv"
        need(sha(f)==m["matrix_sha256"] and m["input_sha256"]==d["question_sha256"] and
             m["exact_decisions"] and m["exact_scores"],"direct matrix replay",t+mode)
        entries = rows(f)
        direct = [e for e in entries if e["type"]=="dsp"]
        need(len(direct)==m["dsp_rows"] and len(entries)==m["row_count"],"matrix count",t+mode)
        need(all(float(e["gross"])==float(e["final"]) for e in entries),"gross equals net",t+mode)
        count = sum(float(e["gross"])>35 or float(e["final"])>30 for e in entries)
        need(count==m["over_limit"],"diagnostic exceptions",t+mode)
        guessed.extend(float(e["gross"]) for e in entries if e["type"]=="random")
        distinct.update(e["decision"] for e in direct)
        best=max(float(e["gross"]) for e in direct)
        need(best==d["modes"][mode]["max_dsp"],"direct maximum",t+mode)
        unfiltered.append(best)
        n+=len(entries)
        ndsp+=len(direct)
        over+=count
        for name,h in m["local_feature_hashes"].items():
            need(sha(ROOT/"tmp/separation"/name)==h,"separation features",name)
            cache_hits.add(name)
        if m.get("filters"):
            res = m["filters"]
            ftest = d["filter_tests"][mode]
            need(res["checked_features"] and res["maximum"]==ftest["best_gross"]==ftest["best_final"]
                 and res["combinations"]==ftest["combinations"] and res["over_30"]==ftest["over_30"]==0,"filter replay",t+mode)
            filtered.append(res["maximum"])
            combinations+=res["combinations"]
    need(max(guessed)==d["random"]["max"] and len(guessed)==len(d["modes"])*d["random"]["n"],"guessing trials",t)
    need(ndsp==d["tested_dsp_rows"] and len(distinct)==d["distinct_dsp_answers"] and
         max(unfiltered)==d["max_unfiltered"] and combinations==d["filter_combinations"],"diagnostic counts",t)
    peak=max(unfiltered+filtered)
    need(peak==d["program_gross_norm"]==d["program_final_norm"]==d["best"]["score"]
         and max(r["gross"] for r in replay["replays"])==max(peak,max(guessed)),"best deployed decision",t)
    need(over==d["dsp_above_limit"]==(0 if pilot else 134) and (peak<=30)==pilot,"reported exception count",t)
    return {"matrix_rows":n,"filter_combinations":combinations,"representative_wavs":len(replay["replays"]),
            "program_max_targeted":peak,"program_max_random":max(guessed),"above_limit":over,"formal_score":None}


def sums_check():
    for group,ids,bucket in (("pilot",PILOT,"candidate"),("including_hold",ALL,"all")):
        actual = state[group]
        runs = matrix[bucket]
        xp = exposure["pilot" if ids==PILOT else "all"]
        need(xp==actual["exposure"],"exposure summary",group)
        for k in ("reels","duration_s","verified_files","mandatory","optional","targets","note_or_marker_records",
                  "frames_inspected","distinct_dsp_answers","tested_dsp_rows","filter_combinations"):
            need(sum(state["tasks"][t][k] for t in ids)==actual[k],"task totals",k)
        need(len({r["project_sha256"] for r in works.values() if r["task"] in ids})==xp["projects"] and
             len({r["source_sha256"] for r in media.values() if r["task"] in ids})==xp["source_files"],"source totals",group)
        au = [x for t in ids for x in pcm["tasks"][t]["waves"]]
        need(len(au)==actual["verified_files"]==pcm[bucket]["files"] and
             sum(x["stereo_frames"] for x in au)==pcm[bucket]["stereo_frames"]==int(xp["file_seconds"]*48000) and
             max(x["peak_error"] for x in au)==pcm[bucket]["maximum_error"],"all frame totals",group)
        need(runs["row_count"]==sum(details[t]["matrix_rows"] for t in ids) and
             runs["over_limit"]==sum(details[t]["above_limit"] for t in ids) and
             runs["dsp_rows"]==actual["tested_dsp_rows"] and runs["filters_over"]==0 and
             runs["filter_combinations"]==actual["filter_combinations"],"final row counts",group)
        need(sum(details[t]["representative_wavs"] for t in ids)==(52 if ids==PILOT else package["replay_count"]),"representatives",group)
    need(len(cache_hits)==matrix["all"]["cached_features"]==rebuilt["analyses"],"features accounted for")
    need(len(cited)==source["source_files"] and source["overlaps"]==source["legacy_transcription_game_hash_hits"]==0,"disjoint input")
    for h, intervals in cited.items():
        seq = sorted(intervals)
        need(all(a[1]<=b[0] for a,b in zip(seq,seq[1:])),"source intervals",h)
    for task,digest in exposure["prior_ledger_hashes"].items():
        need(sha(ROOT.parent/"apau_music_post_pack/tasks"/task/"evaluator/private/ledger.json")==digest,"legacy ledger",task)
    need(len(exposure["prior_ledger_hashes"])==10,"ten previous tasks")
    need(sum(details[t]["raw_line_checks"] for t in PILOT)==2942,"line count")

def coverage_check():
    c = scan["summary"]
    library = LIB/"rpp_catalog.json"
    need(sha(library)==scan["index_sha256"] and c["catalog_rows"]==198,"library catalog")
    inventory = rows("review/opportunities.csv")
    need(c["historical_rows"]+c["unused_with_audio_and_project"]+c["folders_without_audio_project"]==c["catalog_rows"]
         and len(inventory)==len(scan["saves"])==c["distinct_works"]==171 and
         sum(int(r["saves"]) for r in inventory)==c["inspected_saves"]==418,"library eligibility")
    for code,saves in scan["saves"].items():
        for name,info in saves.items():
            need(sha(LIB/name)==info["sha256"],"library save hash",code)
    for feature,f in scan["signals"].items():
        selected = [r for r in inventory if r[feature]=="True"]
        need(len(selected)==f["works"] and sum(bool(r["pilot"]) for r in selected)==f["in_any_pilot"],"inventory flags",feature)
        if f["task"]:
            need([r["code"] for r in selected if f["task"] not in r["pilot"].split(",")]==f["unassigned"],"remaining candidates",feature)
    pending = log("scratch_inventory")
    groups = rows("review/scratch_inventory.csv")
    need(not pending["human"] and not pending["is_reference"] and sha(REVIEW/"scratch_inventory.csv")==pending["csv_sha256"]
         and set(pending["summary"])==set(scan["signals"]["scratch"]["unassigned"]),"unscored inventory")
    need(len(groups)==pending["rows"]==79 and sum(r["passes_size_only"]=="True" for r in groups)==66,"SCRATCH inventory totals")
    for code,entry in pending["summary"].items():
        g = [r for r in groups if r["code"]==code]
        need(len(g)==entry["groups"] and sum(int(r["count"]) for r in g)==entry["onsets"]
             and sum(r["passes_size_only"]=="True" for r in g)==entry["passing"]
             and sha(LIB/entry["project"])==entry["sha256"],"remaining named tracks",code)
    need(len(rows("review/harmony_phrases.csv"))==8 and len(rows("review/harmony_hits.csv"))==251 and
         sum(h["optional"]=="False" for h in rows("review/harmony_hits.csv"))==201,"paired voices")
    pairs = [get(p)["instrumental"] for p in (REVIEW/"calibration").glob("*.json")]
    need(len(pairs)==6 and sum(len(p["windows"]) for p in pairs)==131 and
         all(sha(LIB/p["file"])==p["sha256"] for p in pairs),"instrumental sources")
    need(len(rows("review/stem_actions.csv"))==18,"stem action ledger")
    cuts = windows["tasks"]["r05"]["clip_edges"]
    need(len(cuts)==24 and min(x["nearest_s"] for x in cuts)==.14087,"picture cut spacing")
    notes = log("listen_checks")
    need(not notes["human"] and not notes["scoring"] and
         any(x["second"]=="a02s4" and x["notes"]==36 and x["same_relative_onset_pitch_velocity"]
             for x in notes["r04"]),"restored scratch passage")
    return {"catalog":c,"scratch_groups_outside_R04":len(groups),"paired_recordings":len(pairs)}

def transfer_check():
    d = REVIEW/"transfer"
    plan = get(d/"plan.json")
    results = get(d/"verified.json")
    copies = get(d/"recomputed.json")
    sens = log("sensitivity")["tasks"]["r03"]
    need(sens["unchanged_events"] and sens["unchanged_recordings"] and not sens["independent"]
         and sens["previous_weights"]==[.2,.35,.2,.25] and sens["current_weights"]==[.15,.2,.15,.5],"post-test reweighting")
    sensitivity = sens["same_decisions"][-1]["scores"]
    need(sensitivity["previous"]==31.29252 and sensitivity["current"]==details["r03"]["program_max_targeted"]
         and "31.29252" in state["score_allocation_warning"],"same-response disclosure")
    need(results["status"]=="PASS_EXTRA_TRANSFER_REPLAY" and results["plan_hash"]==sha(d/"plan.json")
         and not results["independent_model"] and not results["human"] and results["overlap_with_pilot_or_PE"]==0,"transfer scope")
    need(plan["phase"]=="FROZEN_BEFORE_SCRIPT_SCORES" and plan["candidate_zip"]==archives["r03","input"]["sha256"]
         and sha(d/"job.json")==plan["job_hash"] and plan["current_champion_hash"]==sha(REVIEW/"reel_tests/r03_separated.json"),"frozen plan")
    for name,h in plan["scripts"].items():
        need(sha(ROOT/name)==h,"fixed comparison",name)
    material = index(plan["material"],lambda x:x["roll"])
    need(len(set(x["work"] for x in material.values()))==results["works"]==12 and
         len(material)==len(copies)==results["reels"]==24 and sum(x["seconds"] for x in material.values())==480,"separate recordings")
    need(Counter(x["work"] for x in material.values())==Counter({m["work"]:2 for m in material.values()}) and
         len(set(m["work"] for m in material.values() if m["event"]))==12,"balanced pairs")
    for item in copies:
        m=material[item["roll"]]
        need(item["project"]==m["project"] and m["project_sha256"]==sha(LIB/m["project"])
             and m["event"]==bool(item["events"]) and all(x["recomputed"] for x in item["events"]),"transfer sessions",item["roll"])
        proof_check(item)
        need(sha(ROOT/"tmp/transfer/tasks/r03/input/audio"/(item["roll"]+".wav"))==m["wave_sha256"] and
             m["source_sha256"] not in cited,"transfer input",item["roll"])
    total,after,before,rounded=0,0,0,0
    peaks = {}
    for mode,r in results["results"].items():
        original = get(d/(mode+".json"))
        csvfile = d/(mode+"_verified.csv")
        need(sha(csvfile)==r["verified_csv_sha256"] and sha(d/(mode+".csv"))==r["scores_sha256"]
             and original["source_plan"]==results["plan_hash"] and original["formal_score"] is None,"transfer outputs",mode)
        runs=rows(csvfile)
        need(len(runs)==r["rows"] and r["current_identical"],"transfer rows",mode)
        fixed = [x for x in runs if [x["method"],x["filter"]]==plan["primary"]]
        need(len(fixed)==1 and float(fixed[0]["current"])==original["fixed_filtered"]["current"],"fixed method",mode)
        peaks[mode]={"fixed":float(fixed[0]["current"])}
        for k in ("previous","current"):
            high=max(float(x[k]) for x in runs)
            need(high==r["best_"+k] and sum(float(x[k])>30 for x in runs)==r["over_"+k],"transfer threshold",mode+k)
            peaks[mode][k]=high
        total+=len(runs)
        after+=r["over_current"]
        before+=r["over_previous"]
        rounded+=len(r["old_formula_rounding"])
    need((total,after,before,rounded)==(46169,0,3,65),"transfer overview")
    return {"R03_same_response":sensitivity,"extra_works":12,"rows":total,"peaks":peaks,"prior_above_30":before,
            "current_above_30":after,"historical_rounding_differences":rounded,"independent_model":False}



def timing_check():
    base=REVIEW/"timing"
    browser=get(base/"viewer.json")
    checked=get(base/"verified.json")
    data=get(base/"results.json")
    plan=get(base/"method.json")
    need(browser["status"]=="PASS_TIMING_VIEWER" and browser["narrow_screen"] and
         not browser["errors"] and not browser["network"] and len(browser["representative_starts"])==7,"timing viewer")
    need(browser["rolls"]==checked["reels"]==64 and browser["layers"]==checked["profile_records"]==99
         and browser["items"]==67 and browser["audio_sources"]==82 and browser["locations"]==136,"timing reader coverage")
    need(checked["status"]=="PASS_TIMING_FILES_AND_SHIFT_TESTS" and not checked["human"] and not checked["authoritative"] and
         checked["adjusted_scores"]==0 and checked["signed_delay_probes"]==9 and not data["scored"],"timing measures only")
    need(plan["source_archives"]=={t:archives[t,"input"]["sha256"] for t in PILOT},"timing source archives")
    for name,h in (checked["files_sha256"]|data["files"]).items():
        need(sha(base/name)==h,"timing outputs",name)
    need(sha(ROOT/"tools/timing.py")==plan["script_sha256"] and
         sha(ROOT/"tools/verify_sources.py")==plan["reader_sha256"],"timing methods")
    sheets=rows(base/"rolls.csv")
    all_scores={(z["task"],z["roll"]):z for z in sheets if z["portion"]=="mix"}
    levels={(z["task"],z["roll"]):z for z in rows(base/"level_check.csv")}
    need(len(sheets)==99 and set(all_scores)==set(levels)=={k for k in works if k[0] in PILOT},"alignment records")
    for key,z in all_scores.items():
        v=levels[key]
        need((z["bins"],z["near_ms"],z["best_ms"])==(v["starts_in_study"],v["spec_near_ms"],v["spec_peak_ms"]) and
             z["project"]==works[key]["project"],"alignment timing grids",key)
    caught={k for k,z in all_scores.items() if abs(int(z["best_ms"]))>75 or abs(int(levels[k]["rms_peak_ms"]))>75}
    flags={k for k,z in all_scores.items() if z["review"]}|caught
    need(sum(int(z["notes_started"]) for z in all_scores.values())==65812 and
         sum(int(z["bins"]) for z in all_scores.values())==16755 and len(flags)==9 and len(caught)==6,"alignment totals")
    table=(ROOT/"docs/录音与分谱对时.md").read_text("utf-8-sig")
    for t,r in flags:
        line=next(x for x in table.splitlines() if x.startswith("| ["+t.upper()+" "+r+"]"))
        vals=[x.strip().replace("−","-") for x in line.split("|")]
        z=all_scores[t,r];v=levels[t,r]
        need([int(x) for x in vals[2].split(" → ")]==list(dict.fromkeys([int(z["near_ms"]),int(z["best_ms"])])) and
             [int(x) for x in vals[3].split(" → ")]==list(dict.fromkeys([int(v["rms_near_ms"]),int(v["rms_peak_ms"])])) and
             int(vals[4])==int(z["pitch_ms"]),"individual timing warnings",(t,r))
    voices=get(base/"responses.json")
    need(voices["wave"]==media["r05","a11.wav"]["sha256"] and
         voices["project"]==works["r05","a11"]["project_sha256"] and
         [round(x["rise_db"],2) for x in voices["groups"]]==[18.94,18.12],"actual two replies")
    return {"status":checked["status"],"reels":64,"profiles":99,"aligned_within_75_by_both":64-len(caught),
            "review_priority":sorted(t+"-"+r for t,r in flags),"changed_reference":False}

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []
        self.ids = set()
    def handle_starttag(self,tag,attrs):
        for k,v in attrs:
            if k in ("href","src") and v:
                self.found.append(v)
            if k=="id":
                self.ids.add(v)

def site_check():
    offline=log("readable")
    priority=log("priority_verified")
    need(offline["status"]=="PASS_OFFLINE_GUIDES" and not offline["network"] and not offline["errors"]
         and len(offline["pages"])==18 and sum(x["links"] for x in offline["pages"])==offline["tested_links"],"offline guides")
    clips = {r["task"]+"-"+r["id"] for r in priority["checked"]}
    need(priority["status"]=="PASS_PRIORITY_AUDIO" and len(clips)==17 and
         priority["source_choices"]==sum(x["clips"] for x in priority["checked"])==53
         and not priority["errors"] and not priority["external"] and not priority["human"] and
         all(priority[k] for k in ("original_clock","loop","desktop","mobile_width")),"priority playback")
    examples=log("examples/script")
    need(examples["role"]=="TEST_OUTPUT_NOT_A_REFERENCE" and set(examples["items"])=={"a03","a08","a17"} and
         examples["program"]==details["r03"]["program_max_targeted"] and
         all(sha(REVIEW/r["file"])==r["sha256"] for r in examples["items"].values()),"illustrative output only")
    local = [ROOT/"index.html",ROOT/"guide.html",REVIEW/"priority.html",REVIEW/"timing/index.html",ROOT/"README.md",DIST/"README.md",DIST/"hold/README.md",
             *(ROOT/"tasks").rglob("index.html"),*(ROOT/"tasks").rglob("*.md"),*(ROOT/"docs").rglob("*.md"),*(ROOT/"docs").rglob("*.html")]
    pages={item["name"]:item for item in offline["pages"]}
    links, prior, count=0,0,0
    for path in sorted(local):
        key=path.relative_to(ROOT).as_posix()
        string=path.read_text("utf-8-sig")
        need(bool(string.strip()) and "\ufffd" not in string,"usable text",key)
        if path.suffix==".html":
            tree=Links()
            tree.feed(string)
            outgoing=tree.found
            if key in pages:
                count+=len(outgoing)
                need(len(outgoing)==pages[key]["links"] and pages[key]["title"] in string,"readable page inventory",key)
        else:
            outgoing=re.findall(r"!?\[[^\]]*\]\(([^)]+)\)",string)
        for url in outgoing:
            u=urlsplit(url)
            need(not u.scheme and not u.netloc,"offline links",(key,url))
            dest=(path.parent/unquote(u.path)).resolve() if u.path else path
            if dest==OUT:
                links+=1
                continue
            need(dest.exists(),"existing link",(key,url))
            if not dest.is_relative_to(ROOT):
                need(dest==ROOT.parent/"outputs/RPP_PE01-10_review_20261223/十题复核.md","only prior audit",(key,url))
                prior+=1
            if u.fragment:
                if dest==REVIEW/"timing/index.html":
                    need(tuple(u.fragment.split("-")) in works and u.fragment[:3] in PILOT,"timing destination",url)
                elif dest==REVIEW/"priority.html":
                    need(u.fragment in clips,"priority destination",url)
                elif u.fragment.startswith("go="):
                    need(u.fragment[3:] in get(dest.parent/"audition.json"),"audition destination",url)
                elif dest==path and path.suffix==".html":
                    need(u.fragment in tree.ids,"page navigation",url)
            links+=1
    need(count==offline["tested_links"],"all guide links")
    for name in state["additional_evidence"].values():
        need(ROOT/name==OUT or (ROOT/name).is_file(),"dashboard evidence",name)
    guide=(ROOT/"README.md").read_text("utf-8-sig")
    report=(ROOT/"docs/压测与失败记录.md").read_text("utf-8-sig")
    for t in ALL:
        d=state["tasks"][t]
        expected=f'{d["program_final_norm"]:.2f}'
        need(expected in guide and expected in report and f'{d["random"]["max"]:.2f}' in report,"visible score",t)
    for claim in ("31 个工程","64 卷","82 个输入 WAV","25 分 01 秒","308.24 秒","独立首听","31.29","禁训练"):
        need(claim in guide,"guide scope",claim)
    return {"documents":len(local),"checked_links":links,"links_to_prior_review":prior,
            "browser_pages":len(pages),"browser_guide_links":count,"workbenches":sum(b["roles"] for b in web["results"]),
            "forms":len(web["forms"]),"priority_items":len(clips),"priority_sources":priority["source_choices"]}

def inventory():
    # A deterministic summary of project files, excluding generated caches and this output.
    groups=defaultdict(list)
    for child in sorted(ROOT.iterdir()):
        if child.name in {"tmp",".git","__pycache__"}:
            continue
        for p in sorted(child.rglob("*")) if child.is_dir() else [child]:
            if p==OUT or not p.is_file() or "__pycache__" in p.parts or p.suffix==".pyc":
                continue
            parent=child.name if child.is_dir() else "."
            groups[parent].append(sha(p)+"  "+p.relative_to(ROOT).as_posix()+"\n")
    return {key:{"files":len(v),"sha256_of_sorted_entries":digest("".join(sorted(v)).encode("utf-8"))}
            for key,v in sorted(groups.items())}

def run():
    globals_check()
    for t in ALL:
        for role in ROLES:
            archive_check(t,role)
        details[t]=session_check(t)|score_check(t)
    sums_check()
    pool=coverage_check()
    trial=transfer_check()
    site=site_check()
    timing=timing_check()
    result={
        "status":"PASS_LOCAL_TECHNICAL_CROSSCHECK",
        "limits":"File, evidence and test consistency only. No inference about human audibility or unrestricted code model scores.",
        "eligibility":"INTERNAL_LISTENING_ONLY", "formal_release":False, "public_redistribution_verified":False, "training":False,
        "first_listens":0, "confirmed_human_references":0, "formal_scores":0,"independent_model_run":False,
        "candidate_ids":PILOT,"held_out_due_to_score":["r07"],"manifest_sha256":mh,
        "archives":len(manifest),"candidate_RPP_lines":sum(details[t]["raw_line_checks"] for t in PILOT),
        "candidate_source_events":state["pilot"]["targets"],"candidate_exposure":state["pilot"]["exposure"],
        "candidate_frames":pcm["candidate"],"candidate_scripts":matrix["candidate"],
        "clean_rebuild":{"recomputed_features":rebuilt["analyses"],"matched_archives":len(records),
                         "matched_reports":len(rebuilt["identical_reports"])},
        "tests":{"scorer":reg["count"],"workflow":flow["count"]},"tasks":details,
        "library":pool,"transfer":trial,"pages":site,"timing":timing,"checks":dict(sorted(checks.items())),
        "record_scope":"UTF-8 sorted SHA256 double-space relative-path LF lines per directory. Excludes tmp, .git, bytecode, and this output.",
        "contents":inventory()
    }
    OUT.write_bytes((json.dumps(result,indent=2,ensure_ascii=False)+"\n").encode("utf-8"))
    if get(OUT)!=result:
        raise RuntimeError("Report did not round-trip")
    print(result["status"],sum(checks.values()),"checks",site,sha(OUT))

if __name__=="__main__":
    run()
