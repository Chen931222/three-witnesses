"""攤位程式。執行後打開 http://127.0.0.1:8042"""
import http.server,json,html,sys,os,threading,urllib.parse,secrets
from core import *
HERE=os.path.dirname(os.path.abspath(__file__)); PORT=8042
CHAT=[("你","請問這台相機有保固嗎？"),("老闆","有，保固一年。"),("你","壞了運費誰出？"),("老闆","運費你自己出喔。"),("你","好，那我匯款了。")]
LATER={3:"我沒講過運費的事。"}
now=list(CHAT); lock=threading.Lock()
def page(path): return b"","<html><head><title>聊天室</title></head><body>"+"".join(f"<p>{w}：{html.escape(t)}</p>" for w,t in now)+"</body></html>"
CA=mkcert("展場測試憑證",ca=True); SHOP=Site(mkcert("shop.test",CA),page); W=[Witness(n,{"shop.test":("127.0.0.1",SHOP.port)}) for n in "甲乙丙"]; P={w.name:w.pub for w in W}
def keep(): return capture(W,"shop.test","/chat/7",[f"{w}：{t}" for w,t in now],CA[1])   # 整頁每一行都要對
saved={"e":keep(),"chat":list(now)}
def check(b):
    """拿觀眾改過的聊天室，去跟三個見證人的證詞對。整頁每一行（含誰說的）都要一樣。"""
    who=[w for w,_ in saved["chat"]]; true=[t for _,t in saved["chat"]]; mine=([str(x)[:60] for x in b["lines"]]+[""]*len(true))[:len(true)]; e=copy.deepcopy(saved["e"]); e["quote"]=[f"{w}：{m}" for w,m in zip(who,mine)]
    sw=[(f"<p>{w}：{html.escape(a)}</p>",f"<p>{w}：{html.escape(m)}</p>") for w,a,m in zip(who,true,mine) if norm(a)!=norm(m)]
    if sw: e["證詞"]=[bribe(d,next(w for w in W if w.name==d["who"]),*sw) if d["who"] in b.get("bribed",[]) else d for d in e["證詞"]]
    r=verify(e,P,CA[1]); return {"ok":r["ok"],"n":r["n"],"changed":[i for i,(a,m) in enumerate(zip(true,mine)) if norm(a)!=norm(m)],"true":true,"votes":[{k:v.get(k) for k in ("who","ok","why","time","url")} for v in r["votes"]]}
PAGES=[{"name":"今天的新聞","url":"https://www.cna.com.tw/","focus":"即時"},{"name":"職涯博覽會","url":"https://www.yourator.co/2027-careerfair/","focus":"2027.1.9"},{"name":"SITCON 徵稿","url":"https://sitcon.org/2027/cfp/demo/","focus":"截止日期"},{"name":"PTT 熱門看板","url":"https://www.ptt.cc/bbs/hotboards.html","focus":"◎"}]
def target(url):
    """觀眾貼的網址。只連公開網站的 443，不連內部網路。"""
    url=str(url).strip()[:500]; u=urllib.parse.urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.port not in (None,443): raise Bad("請貼 https 開頭的公開網址")
    try: ips={x[4][0] for x in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)}
    except OSError: raise Bad("找不到這個網站")
    if not ips or not all(ipaddress.ip_address(i).is_global for i in ips): raise Bad("只能連公開的網站")
    return url,u.hostname,(sorted(ips,key=lambda i:":" in i)[0],443),urllib.parse.quote(u.path or "/",safe="/%")+("?"+urllib.parse.quote(u.query,safe="=&%+/:,;@._~!$'()*-") if u.query else "")
def real(b):
    """存證一頁真的網頁，核對上面有沒有某一句話。"""
    _,host,to,path=target(b["url"]); ws=[Witness(n,{host:to}) for n in "甲乙丙"]
    r=verify(capture(ws,host,path,str(b["quote"])[:200]),{w.name:w.pub for w in ws})
    return {"ok":r["ok"],"n":r["n"],"line":r["line"],"votes":[{k:v.get(k) for k in ("who","ok","why","time","url")} for v in r["votes"]]}
RS={}   # 主畫面的存證，最多留 6 份（兩個分頁同時開也不會互相蓋掉）
def common(LL,F=""):
    """三份頁面裡順序一致的行，回傳（每一行的字，每個見證人那份裡的第幾行）。
    先丟掉太長的、網址裡本來就有的字（那種字分不出是不是網站說的），每份最多看前 1500 行，再比對；最後最多列 400 行。
    先限制再比對，行數再多的頁面也不會卡住。"""
    A=[[(i,l) for i,l in enumerate(o[:20000]) if len(l)<=200 and not (len(flat(l))>=2 and flat(l) in F)][:1500] for o in LL]; R=[(l,[i]) for i,l in A[0]]
    for o in A[1:]:
        m=difflib.SequenceMatcher(None,[norm(l) for l,_ in R],[norm(l) for _,l in o],autojunk=False); R=[(R[x+k][0],R[x+k][1]+[o[y+k][0]]) for x,y,n in m.get_matching_blocks() for k in range(n)]
    R=R[:400]; return [l for l,_ in R],[list(c) for c in zip(*(p for _,p in R))]
def take(url,host,to,path,ca=None):
    """三個見證人各自去開這一頁，留下證詞；把三個人都看到、順序也一樣的字，一行一行列出來給觀眾改。"""
    ws=[Witness(n,{host:to}) for n in "甲乙丙"]; F=urltext(path); e=capture(ws,host,path,None,ca); pubs={w.name:w.pub for w in ws}
    if len(e["證詞"])<3: raise Bad("有一個見證人沒連上，請再按一次")
    LL=[]
    for d in e["證詞"]:
        head,body=unlock(d,pubs[d["who"]],ca); st=(head.split(None,2)+["",""])[1]
        if st[:1]=="3": raise Bad("這個網址會轉到別頁，請貼轉過去之後的網址")
        if st!="200": raise Bad(f"網站沒有給這一頁（代碼 {st[:3]}）")
        m=re.search(r"(?im)^content-type:[^\r\n]*charset=[\"']?([\w-]+)",head) or re.search(r"(?i)<meta[^>]{0,200}charset=[\"']?([\w-]+)",body[:3000])
        if m and m[1].lower() not in ("utf-8","utf8"): raise Bad(f"這一頁的文字編碼是 {m[1][:20]}，還不支援")
        LL.append(visible(body))
    lines,at=common(LL,F)
    if not lines: raise Bad("這一頁沒有抓得到的字，它的內容可能要靠程式才載得出來")
    r=dict(id=secrets.token_hex(8),url=url,host=host,made=time.time(),e=e,ws=ws,pubs=pubs,ca=ca,lines=lines,at={d["who"]:a for d,a in zip(e["證詞"],at)},full={d["who"]:o for d,o in zip(e["證詞"],LL)})
    with lock:
        RS[r["id"]]=r
        while len(RS)>6: RS.pop(next(iter(RS)))
    return r
def got(b):
    with lock: r=RS.get(str(b.get("id")))
    if not r: raise Bad("這份存證已經清掉了，請重新存證")
    return r
def grab(b):
    url,host,to,path=target(b["url"])
    with lock: r=next((x for x in reversed(list(RS.values())) if x["url"]==url and time.time()-x["made"]<=20),None)   # 同一頁 20 秒內不重抓，不要一直打別人的網站
    r=r or take(url,host,to,path); L=r["lines"]; kw=str(b.get("focus") or ""); k=L.index(kw)+1 if kw in L else 0   # 剛好是一行小標題，就從它下面找
    f=next((i for i,l in enumerate(L) if i>=k and len(l)>=(10 if k else 6) and kw and (k or kw in l)),None)
    if f is None: f=next((i for i,l in enumerate(L) if len(l)>=14),0)
    return {"id":r["id"],"url":r["url"],"host":r["host"],"time":when(r["e"]["證詞"][0]["p"]["t"]),"lines":L,"focus":f}
def judge(b):
    """觀眾改了幾句，拿整頁（改過的版本）去跟三個見證人的證詞對。
    每一句都要剛好是網站送出的那一行，位置也要一樣；只對上半句、或把別行的字搬過來，都不算。"""
    r=got(b); L=r["lines"]; ed={}
    for i,t in list((b.get("edits") or {}).items())[:50]:
        i=int(i); t=re.sub(r"\s+"," ",str(t)).strip()[:200]
        if 0<=i<len(L) and norm(t)!=norm(L[i]): ed[i]=t
    if len(ed)>5: raise Bad("一次最多改五句")
    C=[ed.get(i,l) for i,l in enumerate(L)]; br=[x for x in b.get("bribed",[]) if x in r["pubs"]] if ed else []; T=[]
    for d in r["e"]["證詞"]:
        if d["who"] in br:   # 被收買的見證人：照觀眾改過的樣子，整頁重做一份假的
            at=r["at"][d["who"]]; P2=r["full"][d["who"]][:at[-1]+1]
            for i,t in ed.items(): P2[at[i]]=t
            try: d=bribe(d,next(w for w in r["ws"] if w.name==d["who"]),page=("<!doctype html><meta charset=utf-8><body>"+"".join("<p>"+html.escape(c,quote=False)+"</p>" for c in P2)+"</body>").encode())
            except Bad: pass
        T.append(d)
    R=verify({"quote":C,"證詞":T},r["pubs"],r["ca"],at=r["at"])
    return {"ok":R["ok"],"n":R["n"],"changed":sorted(ed),"true":{i:L[i] for i in ed},"votes":[{k:v.get(k) for k in ("who","ok","why","time")} for v in R["votes"]]}
def evidence(b):
    """給觀眾帶走的證物：見證人原本的證詞（不含收買後的假貨）和公鑰，用 verify.py 核對。"""
    r=got(b); return {"檔名":"證物_"+r["host"]+".json","指紋":{n:stamp(k) for n,k in r["pubs"].items()},"證物":{"格式":r["e"]["格式"],"網址":r["url"],"見證人公鑰":{n:k.public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex() for n,k in r["pubs"].items()},"證詞":r["e"]["證詞"]}}
def reset(b): now[:]=CHAT; saved.update(e=keep(),chat=list(now)); return state()
def later(b):
    for i,t in LATER.items(): now[i]=(now[i][0],t)
    return state()
def state(b=None): return {"now":now,"time":when(saved["e"]["證詞"][0]["p"]["t"])}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def out(s,code,b,ty): s.send_response(code); s.send_header("Content-Type",ty+"; charset=utf-8"); s.send_header("Content-Length",str(len(b))); s.send_header("Cache-Control","no-store"); s.end_headers(); s.wfile.write(b)
    def local(s): return s.headers.get("Host","").split(":")[0] in ("127.0.0.1","localhost")
    def do_GET(s):
        if s.path.split("?")[0]=="/" and s.local(): s.out(200,index(),"text/html")
        else: s.out(404,b"","text/plain")
    def do_POST(s):
        f={"/state":state,"/check":check,"/real":real,"/reset":reset,"/later":later,"/grab":grab,"/judge":judge,"/evidence":evidence,"/pages":lambda b:PAGES}.get(s.path); n=int(s.headers.get("Content-Length") or 0)
        if not f or not s.local() or n>50000 or s.headers.get("Content-Type")!="application/json": return s.out(404,b"","text/plain")
        try:
            b=json.loads(json.dumps(json.loads(s.rfile.read(n) or b"{}"),ensure_ascii=False).encode("utf8","ignore"))   # 被切成半個的表情符號丟掉
            if f in (real,grab,judge,evidence) or s.path=="/pages": r=f(b)
            else:
                with lock: r=f(b)
        except Bad as x: r={"error":str(x)}
        except Exception as x: r={"error":"連不上這個網站，或它不支援"}; print(repr(x),file=sys.stderr)
        s.out(200,json.dumps(r,ensure_ascii=False).encode(),"application/json")
def index(): return open(os.path.join(HERE,"index.html"),"rb").read()
def serve(port=PORT): return http.server.ThreadingHTTPServer(("127.0.0.1",port),H)
if __name__=="__main__": print(f"打開 http://127.0.0.1:{PORT}",flush=True); serve().serve_forever()
