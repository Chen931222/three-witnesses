"""核驗機：只讀一份證物檔和三把見證人公鑰，判斷這份證物站不站得住。
它不連網路、不連攤位；不知道網站原本寫什麼，也不知道這份證物有沒有人動過。
用法：
  python verify.py 證物.json              核對證物裡主張的那一句
  python verify.py 證物.json "一句話"      改核對你指定的一句（要是頁面上完整的一行）
  python verify.py --json 證物.json        給程式讀的結果（檔名寫 - 就從標準輸入讀）
見證人的公鑰讀同一個資料夾的 見證人.json（展場那一組）。要核對自己開的攤位做出來的證物，加上 --keys 見證人_本機.json。結束代碼：0 通過，1 不通過，2 不是證物檔。"""
import json,os,sys
from core import *
HERE=os.path.dirname(os.path.abspath(__file__))
clean=lambda s: "".join(c if c.isprintable() else " " for c in str(s))   # 證物檔裡的控制字元不能印出來，免得畫面被動手腳
def ring(fn=None):
    """事先認得的三把公鑰。測試憑證只用在攤位自己架的假賣場 shop.test。"""
    k=json.load(open(fn or os.path.join(HERE,"見證人.json"),encoding="utf-8-sig"))
    return {n:ed25519.Ed25519PublicKey.from_public_bytes(bytes.fromhex(k["公鑰"][n])) for n in "甲乙丙"},(x509.load_pem_x509_certificate(k["測試憑證"].encode()) if k.get("測試憑證") else None)
def quest(fn=None):
    try: c=json.load(open(fn or os.path.join(HERE,"挑戰.json"),encoding="utf-8-sig")); return c if norm(str(c["句子"])) else None
    except Exception: return None
def judge(raw,claim=None,keys=None,ch=None):
    """raw 是證物檔的內容。回傳每個見證人每一步查到什麼，和最後收不收。"""
    P,demo=ring(keys)
    try:
        if len(raw)>60_000_000: raise ValueError
        e=json.loads(raw.decode("utf-8-sig")); D=e["證詞"]; q=e.get("主張") if claim is None else claim
        if not isinstance(D,list) or not 1<=len(D)<=6 or not all(isinstance(d,dict) and isinstance(d.get("p"),dict) and isinstance(d.get("keys"),dict) and isinstance(d.get("sig"),str) for d in D) or not isinstance(q,str) or not norm(q) or len(q)>300: raise ValueError
    except Exception: return {"error":"這不是證物檔，或格式壞掉了"}
    local=demo is not None and all(d["p"].get("host")=="shop.test" for d in D)   # 其他網站一律用這台電腦信任的憑證機構
    r=verify({"quote":q,"證詞":D},P,demo if local else None,exact=True); host=urllib.parse.urlsplit(r["url"]).hostname if r["url"] else None; c=quest(ch) if keys is None or ch else None; W=[]   # 換了別組公鑰，就不算挑戰題
    for v in r["votes"]:
        W.append({"who":clean(v["who"])[:12],"ok":v["ok"],"why":clean(v.get("why") or "")[:200],"time":v.get("time"),"line":clean(v.get("line") or "")[:300],"has":any(s["name"]=="紀錄裡有這一句" and s["ok"] for s in v["steps"]),"around":[clean(x)[:200] for x in v["around"]] if v.get("around") else None,"steps":[{"name":s["name"],"ok":s["ok"],"detail":clean(s["detail"])[:300]} for s in v["steps"]]})
    return {"ok":r["ok"],"n":r["n"],"need":2,"claim":clean(q),"host":host,"url":clean(urllib.parse.unquote(r["url"]))[:300] if r["url"] else None,"time":r["time"],"span":r["span"],"fingerprint":stamp(P),"witnesses":W,
            "challenge":{"round":c.get("回合"),"hit":bool(r["ok"] and host==c.get("網站") and norm(str(c["句子"])) in norm(q))} if c else None}
def show(r):
    if "error" in r: print(r["error"]); return 2
    print("認得的見證人公鑰指紋："+r["fingerprint"]); print("要核對的那一句："+r["claim"])
    for w in r["witnesses"]:
        print("見證人",w["who"])
        for s in w["steps"]: print("   ","○" if s["ok"] else "×",s["name"]+"："+s["detail"])
        if w["line"] and not w["has"]: print("    這份紀錄裡最接近的一行："+w["line"])
        if w["around"]: print("    前一行："+(w["around"][0] or "（沒有）")+"　後一行："+(w["around"][1] or "（沒有）"))
    print(("通過" if r["ok"] else "不通過")+f"：{r['n']} 份紀錄裡有這一句（要 {r['need']} 份，網址要一樣、時間差在五分鐘內）")
    if r["ok"]: print("   ",r["url"],r["time"] if r["span"][0]==r["span"][1] else "見證人報的時間不一樣：最早 "+r["span"][0]+"，最晚 "+r["span"][1])
    if r["challenge"] and r["challenge"]["hit"]: print(f"★ 這份證物符合第 {r['challenge']['round']} 回合的題目。")
    return 0 if r["ok"] else 1
def main(a):
    js="--json" in a; a=[x for x in a if x!="--json"]; keys=None
    if "--keys" in a:
        i=a.index("--keys"); keys=a[i+1] if i+1<len(a) else ""; a=a[:i]+a[i+2:]
        try: ring(keys or "-")
        except Exception: print("讀不到這個公鑰檔："+clean(keys)); return 2
    if not a: print(__doc__); return 2
    try: raw=sys.stdin.buffer.read(60_000_001) if a[0]=="-" else open(a[0],"rb").read(60_000_001)
    except OSError: raw=b""
    r=judge(raw,a[1] if len(a)>1 else None,keys)
    if not js: sys.stdout.reconfigure(errors="replace"); return show(r)
    sys.stdout.buffer.write(json.dumps(r,ensure_ascii=False).encode()); return 2 if "error" in r else 0 if r["ok"] else 1
if __name__=="__main__": sys.exit(main(sys.argv[1:]))
