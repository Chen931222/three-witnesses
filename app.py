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
RS={}   # 主畫面現在這一份真網站的存證
def take(url,host,to,path,ca=None):
    """三個見證人各自去開這一頁，留下證詞；把三個人都看到的字一行一行列出來給觀眾改。"""
    ws=[Witness(n,{host:to}) for n in "甲乙丙"]; e=capture(ws,host,path,None,ca); pubs={w.name:w.pub for w in ws}
    if len(e["證詞"])<3: raise Bad("有一個見證人沒連上，請再按一次")
    LL=[visible(unlock(d,pubs[d["who"]],ca)[1]) for d in e["證詞"]]; rest=[{norm(x) for x in o} for o in LL[1:]]
    lines=[l for l in LL[0] if len(l)<=200 and all(norm(l) in s for s in rest)][:400]
    if not lines: raise Bad("這一頁沒有抓得到的字，它的內容可能要靠程式才載得出來")
    with lock: RS.clear(); RS.update(id=secrets.token_hex(8),url=url,host=host,at=time.time(),e=e,ws=ws,pubs=pubs,ca=ca,lines=lines)
def grab(b):
    url,host,to,path=target(b["url"])
    if RS.get("url")!=url or time.time()-RS["at"]>20: take(url,host,to,path)   # 同一頁 20 秒內不重抓，不要一直打別人的網站
    r=dict(RS); L=r["lines"]; kw=str(b.get("focus") or ""); f=next((i for i,l in enumerate(L) if kw and kw in l and len(l)>=6),None)
    if f is None: f=next((i for i,l in enumerate(L) if len(l)>=14),0)
    return {"id":r["id"],"url":r["url"],"host":r["host"],"time":when(r["e"]["證詞"][0]["p"]["t"]),"lines":L,"focus":f}
def piece(body,old,new):
    """被收買的見證人要在網站的原始內容裡找到這句話，才改得動。先找整句，找不到就只找改掉的那一段。"""
    p=0
    while p<min(len(old),len(new)) and old[p]==new[p]: p+=1
    s=0
    while s<min(len(old),len(new))-p and old[-1-s]==new[-1-s]: s+=1
    for c in (10**6,24,12,6,3,1,0):
        a,z=max(0,p-c),max(0,s-c); so,sn=old[a:len(old)-z],new[a:len(new)-z]
        for f in (lambda x:x,lambda x:html.escape(x,quote=False),html.escape):
            if so and f(so) in body: return f(so),html.escape(sn,quote=False)
def judge(b):
    """觀眾改了幾句，拿去跟三個見證人的證詞對。每一句改過的話都要有兩個見證人看到才算。"""
    r=dict(RS)
    if not r or b.get("id")!=r["id"]: raise Bad("這份存證已經換掉了，請重新存證")
    L=r["lines"]; ed={}
    for i,t in list((b.get("edits") or {}).items())[:50]:
        i=int(i); t=re.sub(r"\s+"," ",str(t)).strip()[:200]
        if 0<=i<len(L) and t and norm(t)!=norm(L[i]): ed[i]=t
    if len(ed)>5: raise Bad("一次最多改五句")
    br=[x for x in b.get("bribed",[]) if x in r["pubs"]] if ed else []; T=[]
    for d in r["e"]["證詞"]:
        if d["who"] in br:
            w=next(w for w in r["ws"] if w.name==d["who"]); pub=r["pubs"][d["who"]]; body=unlock(d,pub,r["ca"])[1]; m=re.search(r"<body[^>]*>",body)
            try:
                x=bribe(d,w,*[s for s in (piece(body,L[i],t) for i,t in ed.items()) if s]); got=[norm(l) for l in visible(unlock(x,pub,r["ca"])[1])]
                miss=[t for t in ed.values() if not any(norm(t) in g for g in got)]   # 原始內容裡那句被標籤切開、改不到的，就直接在頁面開頭塞一句
                if miss and m: x=bribe(x,w,(m[0],m[0]+"".join("<p>"+html.escape(t,quote=False)+"</p>" for t in miss)))
                d=x
            except Bad: pass
        T.append(d)
    R=[verify({"quote":q,"證詞":T},r["pubs"],r["ca"]) for q in (list(ed.values()) or [max(L,key=len)])]
    votes=[{"who":v["who"],"ok":all(x["votes"][k]["ok"] for x in R),"why":next((x["votes"][k].get("why") for x in R if not x["votes"][k]["ok"]),None),"time":v.get("time")} for k,v in enumerate(R[0]["votes"])]
    return {"ok":all(x["ok"] for x in R),"n":min(x["n"] for x in R),"changed":sorted(ed),"true":{i:L[i] for i in ed},"votes":votes}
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
        f={"/state":state,"/check":check,"/real":real,"/reset":reset,"/later":later,"/grab":grab,"/judge":judge,"/pages":lambda b:PAGES}.get(s.path); n=int(s.headers.get("Content-Length") or 0)
        if not f or not s.local() or n>50000 or s.headers.get("Content-Type")!="application/json": return s.out(404,b"","text/plain")
        try:
            b=json.loads(s.rfile.read(n) or b"{}")
            if f in (real,grab,judge) or s.path=="/pages": r=f(b)
            else:
                with lock: r=f(b)
        except Bad as x: r={"error":str(x)}
        except Exception as x: r={"error":"連不上這個網站，或它不支援"}; print(repr(x),file=sys.stderr)
        s.out(200,json.dumps(r,ensure_ascii=False).encode(),"application/json")
def index(): return open(os.path.join(HERE,"index.html"),"rb").read()
def serve(port=PORT): return http.server.ThreadingHTTPServer(("127.0.0.1",port),H)
if __name__=="__main__": print(f"打開 http://127.0.0.1:{PORT}",flush=True); serve().serve_forever()
