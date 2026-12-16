"""Offline factorial prompt preparation. Historical mode runs inside the archived checkout."""
import csv
import hashlib
import json
import secrets
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns

OUT = Path("/out")
STYLE = "Practical"
AUDIENCE = "Professional peers"
NEW = [
 ("debugging fragment","Three hours tracing the timeout. Same request, different proxy header. Still checking which hop strips it."),
 ("technical discovery","I thought the cache was ignoring updates. Turns out two workers were reading different namespaces."),
 ("reaction","The last flaky test finally passed. I took my hands off the keyboard and just watched the green dot."),
 ("mixed emotions","I was excited to lead the handover and worried the night shift would miss the rollback step."),
 ("progression","Yesterday I was confused by the queue metrics. Today I understand why retries count twice."),
 ("third-party milestone","My teammate finished the accessibility audit. I'm proud of how carefully she documented keyboard navigation."),
 ("hypothetical","I might switch our export job to streaming next month if the trial stays within memory limits."),
 ("neutral explanation","A composite index orders rows by the first indexed column before comparing the second."),
 ("professional opinion","I think incident reviews work better when the person on call can correct the timeline before the meeting."),
 ("nontechnical","At the library desk, I moved the returns sign closer to the door. Two visitors still asked where to leave their books."),
 ("explicit preferences","Write under 75 words, without hashtags or a closing question. I tested two microphone positions and kept the recording from the quieter corner."),
 ("ambiguous","That review went differently than I expected. Still thinking about the last comment."),
 ("longer technical brief","I changed our nightly reconciliation job to read invoices in pages of 200. The first run finished, but a retry counted the last page twice. I kept the old report next to the new one and compared invoice IDs before changing anything else. Both reports include cancelled invoices. The remaining question is whether a cancellation arriving between pages explains the mismatch. I have not rerun the job since."),
 ("achievement","I completed my first solo workshop for new volunteers. Four people stayed afterward to practice the intake conversation."),
]
def dump(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def timed(fn):
    fn()
    samples=[]
    for _ in range(30):
        start=perf_counter_ns()
        result=fn()
        samples.append((perf_counter_ns()-start)/1e6)
    return result,dict(median_ms=median(samples),p95_ms=sorted(samples)[28])
def main():
    from tests.benchmarks.day03_prepare import CASES,prepare
    from backend.services.nlp_service import analyze_text
    from backend.services.prompt_service import PromptService
    corpus=[dict(id=f"B{i:02}",category=c,source=s,origin="historical development" if i<=10 else "new for evaluation",style=STYLE,audience=AUDIENCE) for i,(c,s) in enumerate([(c,s) for c,s,*_ in CASES]+NEW,1)]
    if sys.argv[1]=="history":
        hist=[]
        for row in corpus:
            s=row["source"]
            triple=prepare(s)
            p,analysis=timed(lambda:analyze_text(s))
            _,build=timed(lambda:PromptService.build_prompts(s,STYLE,AUDIENCE,p))
            hist.append(dict(arms=[vars(x) for x in triple],analysis=analysis,build=build))
        dump("historical-replay.json",hist)
        return
    dump("corpus.json",corpus)
    hist=json.loads((OUT/"historical-replay.json").read_text())
    frozen=json.loads(Path("tests/benchmarks/frozen/day03_arms.json").read_text())
    manifest=[]
    mapping=[]
    settings=dict(provider="Gemini",model="gemini-2.5-flash",observed_version=None,temperature=0.7,max_output_tokens=4096,thinking_budget=0,candidates=1,tools=[],retries=0,stream=False,seed=None,top_p="omit",top_k="omit",safety="provider defaults",status="prepared; no provider call")
    for i,row in enumerate(corpus):
        s=row["source"]
        historical=hist[i]["arms"]
        if i<10:
            assert frozen["cases"][i]["source"]==s and historical==frozen["cases"][i]["arms"]
            historical=frozen["cases"][i]["arms"]
        p,analysis=timed(lambda:analyze_text(s))
        def build(profile):
            return vars(PromptService.build_prompts(s,STYLE,AUDIENCE,profile)[0])
        d,build_d=timed(lambda:build(p))
        ab,build_ab=timed(lambda:build(None))
        data=json.loads(d["user"])
        assert d["system"]==ab["system"] and {k:v for k,v in data.items() if k not in ("optional_angle","context")}==json.loads(ab["user"])
        def direct():
            return dict(system="",user=f"Write a LinkedIn post for professional peers in a practical tone using the brief below. Follow any length or writing preferences in the brief, stay faithful to the details, and return only the post.\n\n{s}")
        e,build_e=timed(direct)
        for arm,msg in zip(("A","B","C","D","D-minus-NLP","E"),historical+[d,ab,e]):
            body=json.loads(msg["user"]) if arm in ("B","C","D","D-minus-NLP") else {}
            context=body.get("context")
            extra={k:body[k] for k in ("context","optional_angle","suggested_direction") if k in body}
            entry=dict(**row,arm=arm,settings=settings,**msg,prompt_sha256=digest(msg),system_chars=len(msg["system"]),human_chars=len(msg["user"]),total_chars=len(msg["system"])+len(msg["user"]),context_value_chars=len(json.dumps(context,ensure_ascii=False)) if context else 0,derived_fields_chars=len(json.dumps(extra,ensure_ascii=False)) if extra else 0,analysis_timing=analysis if arm=="D" else hist[i]["analysis"] if arm=="C" else None,build_timing={"D":build_d,"D-minus-NLP":build_ab,"E":build_e,"C":hist[i]["build"]}.get(arm),provenance=("original frozen" if i<10 else "historical replay edc02dd") if arm in "ABC" else "current benchmark")
            manifest.append(entry)
            mapping.append(dict(brief=row["id"],arm=arm,draft=secrets.token_hex(6),checksum=entry["prompt_sha256"]))
    dump("manifest.json",manifest)
    # Keep IDs stable across regeneration of the same manifest.
    key=OUT/"operator-key.json"
    if key.exists():
        old=json.loads(key.read_text())
        assert [(x["brief"],x["arm"],x["checksum"]) for x in old]==[(x["brief"],x["arm"],x["checksum"]) for x in mapping]
        mapping=old
    else: dump(key.name,mapping)
    with (OUT/"reviewer.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f)
        writer.writerow("brief source audience style draft_id draft_text naturalness specificity fidelity emotional_fit narrative_fit formulaic_language publication_preference defect_type quoted_defect observation".split())
        for row in corpus:
            for m in sorted((x for x in mapping if x["brief"]==row["id"]),key=lambda x:x["draft"]):
                writer.writerow([row["id"],row["source"],AUDIENCE,STYLE,m["draft"]]+[""]*11)
    print(len(manifest),"requests",digest(corpus))
if __name__=="__main__":
    main()
