"""在別台電腦核對從攤位下載的證物，不用連到攤位，也不用問網站。
用法：
  python verify.py 證物.json "要查的一句話" "攤位上抄下來的三個指紋"
  python verify.py 證物.json                  只列出至少兩個見證人都記到的字
指紋照甲、乙、丙的順序打，空白和標點不影響。沒給指紋時，只能說內容對得上，不能說見證人是真的。"""
import json,os,sys
from core import *
clean=lambda s: "".join(c if c.isprintable() else " " for c in str(s))   # 證物檔裡的控制字元不能印出來，免得畫面被動手腳
def load(fn):
    if os.path.getsize(fn)>60_000_000: raise ValueError
    e=json.load(open(fn,encoding="utf8")); K=e["見證人公鑰"]; D=e["證詞"]
    if set(K)!=set("甲乙丙") or len({str(k).lower() for k in K.values()})!=3: raise ValueError   # 不多不少三個人，三把不同的鑰匙
    if not isinstance(D,list) or len(D)!=3 or not all(isinstance(d,dict) and isinstance(d.get("p"),dict) and isinstance(d.get("keys"),dict) and d.get("who") in K for d in D): raise ValueError
    return {n:ed25519.Ed25519PublicKey.from_public_bytes(bytes.fromhex(K[n])) for n in "甲乙丙"},D
def both(D,pubs):
    """至少兩個見證人（同一個網站、五分鐘內）都記到的行。網址裡本來就有的字不列。"""
    G=[]
    for d in D:
        try: body=unlock(d,pubs[d["who"]])[1]; F=urltext(asked(d)); G.append((d["who"],d["p"]["host"],d["p"]["t"],[l for l in visible(body) if len(flat(l))<2 or flat(l) not in F]))
        except Exception: pass
    out=[];seen=set()
    for w,h,t,L in G:
        S=[{norm(l) for l in o} for w2,h2,t2,o in G if w2!=w and h2==h and abs(t2-t)<=300]
        for l in L:
            if norm(l) not in seen and any(norm(l) in s for s in S): seen.add(norm(l)); out.append(l)
    return out
def main(a):
    if not a: print(__doc__); return 2
    try: pubs,D=load(a[0])
    except Exception: print("這不是攤位下載的證物檔，或內容被動過"); return 2
    real="".join(stamp(pubs[n]) for n in "甲乙丙").replace(" ",""); mine=re.sub(r"[^0-9a-f]","",a[2].lower()) if len(a)>2 else None
    print("這份證物裡的見證人指紋："+"、".join(n+" "+stamp(pubs[n]) for n in "甲乙丙"))
    if mine is not None and mine!=real: print("不成立。指紋跟你抄的不一樣，這不是攤位那三個見證人。"); return 1
    if len(a)<2:
        L=both(D,pubs); print("至少兩個見證人都記到的字（還沒確認見證人身分，請對照攤位上的指紋）：" if L else "沒有兩個見證人對得上的內容"); [print("  ",clean(l)) for l in L]; return 3 if L else 1
    r=verify({"quote":a[1],"證詞":D},pubs)
    for v in r["votes"]: print("  見證人",v["who"],"有看到，"+v["time"]+"，"+clean(v["url"]) if v["ok"] else "不算："+clean(v.get("why","")))
    if not r["ok"]:
        near=next((v["line"] for v in r["votes"] if not v["ok"] and v.get("line")),""); print("不成立。"+("沒看到這句的見證人，記到最接近的是："+clean(near) if near else "")); return 1
    print("完整的那一行是："+clean(r["line"]))
    if mine is None: print("內容對得上，但還沒確認見證人是不是攤位那三個。請把攤位上抄的指紋加在最後面再查一次。"); return 3
    print("成立：網站送出過這句。"); return 0
if __name__=="__main__": sys.exit(main(sys.argv[1:]))
