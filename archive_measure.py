import collections,gzip,hashlib,json,os,pathlib,re,subprocess,sys,tempfile,time,zipfile
import tiktoken
enc=tiktoken.get_encoding("o200k_base")
def require(ok,msg):
    if not ok: raise ValueError(msg)
def dump(x): return json.dumps(x,ensure_ascii=False,separators=(",",":"))
def pieces(s):
    q=s.split("\n")
    return [x+"\n" for x in q[:-1]]+([q[-1]] if q[-1] else [])
def frame(s,origin):
    raw=dump({"origin":origin,"literal":s})
    baseline=len(enc.encode_ordinary(raw))
    if baseline>24000 and len(s)>1:
        mid=len(s)//2
        a=frame(s[:mid],origin+":L"); b=frame(s[mid:],origin+":R")
        return tuple(x+y for x,y in zip(a,b))
    require(baseline<=24000,"literal cap")
    if "@@L" in s:return baseline,baseline,1,0
    lines=pieces(s); counts=collections.Counter(lines)
    dic=sorted((x for x,n in counts.items() if n>=2 and x.endswith("\n") and len(x.encode())>=20),key=lambda x:(-counts[x]*len(x.encode()),x))
    ids={x:i for i,x in enumerate(dic)}
    compact="".join("@@L"+str(ids[x])+"\n" if x in ids else x for x in lines)
    restored="".join(dic[int(m.group(1))] if (m:=re.fullmatch(r"@@L(0|[1-9][0-9]*)\n",x)) else x for x in pieces(compact))
    require(restored==s,"line restore")
    wire=dump({"origin":origin,"guide":"Replace whole LF-terminated @@L<n> lines with dictionary[n] including LF; everything else literal.","dictionary":dic,"text":compact})
    score=len(enc.encode_ordinary(wire))
    return (baseline,score,1,1) if score<baseline and score<=24000 else (baseline,baseline,1,0)
def main():
    m=pathlib.Path("public-artifacts.json").read_bytes()
    roster=json.loads(m); shard=int(sys.argv[1]); repo=roster["repository"]
    require(repo=="ddotdanyaa/echo-u1-ci-mirror","repo")
    ss=roster["shards"]; ids=[x["artifact_id"] for b in ss for x in b["items"]]
    require(len(ss)==20 and len(ids)==len(set(ids))==198,"manifest roster")
    results=[]
    for item in ss[shard]["items"]:
        aid=item["artifact_id"]; t=time.monotonic(); row={"artifact_id":aid,"expected_digest":item["sha256"],"archive_bytes":item["archive_bytes"],"baseline_tokens":0,"chosen_tokens":0,"pages":0,"winning_pages":0,"eligible_members":0,"eligible_bytes":0,"skips":collections.Counter()}
        try:
            require(type(aid)==int and aid>0,"id")
            require(item["archive_bytes"]<=1200000000,"compressed cap")
            with tempfile.TemporaryDirectory() as tmp:
                p=pathlib.Path(tmp)/"artifact.zip"
                with p.open("wb") as f: subprocess.run(["gh","api",f"repos/{repo}/actions/artifacts/{aid}/zip"],stdout=f,stderr=subprocess.DEVNULL,check=True,timeout=180)
                with p.open("rb") as f: sha=hashlib.file_digest(f,"sha256").hexdigest()
                require("sha256:"+sha==item["sha256"] and p.stat().st_size==item["archive_bytes"],"archive digest")
                with zipfile.ZipFile(p) as z:
                    members=z.infolist(); require(len(members)<=100000,"member count")
                    require(len({x.filename for x in members})==len(members),"duplicate member names")
                    row["member_count"]=len(members)
                    for i,x in enumerate(members):
                        if x.is_dir():row["skips"]["directory"]+=1;continue
                        if x.file_size>4*1024*1024 or row["eligible_bytes"]+x.file_size>512*1024*1024:row["skips"]["size_cap"]+=1;continue
                        if x.file_size>max(1048576,x.compress_size*250):row["skips"]["ratio_cap"]+=1;continue
                        if not x.filename.lower().endswith((".json",".jsonl",".txt",".md",".csv",".tsv")):row["skips"]["other_suffix"]+=1;continue
                        b=z.read(x)
                        try:s=b.decode("utf8")
                        except UnicodeDecodeError:row["skips"]["non_utf8"]+=1;continue
                        require(s.encode()==b,"UTF8 restore")
                        for n in range(0,len(s),20000):
                            r=frame(s[n:n+20000],f"{aid}:{i}:{n}")
                            for k,v in zip(("baseline_tokens","chosen_tokens","pages","winning_pages"),r):row[k]+=v
                        row["eligible_members"]+=1;row["eligible_bytes"]+=len(b)
                row["status"]="MEASURED_GENERIC_TEXT_ONLY"
        except Exception as e:
            row["status"]="UNKNOWN"; row["error_type"]=type(e).__name__
        row["seconds"]=round(time.monotonic()-t,3);results.append(row)
        pathlib.Path("receipt.json").write_text(dump({"scope":"generic archival text, never executed; metrics only","manifest_sha256":hashlib.sha256(m).hexdigest(),"shard":shard,"cpu_count":os.cpu_count(),"results":results}),encoding="utf-8")
    print(dump({"shard":shard,"archives":len(results),"measured":sum(x["status"].startswith("MEASURED") for x in results)}))
if __name__=="__main__":main()
