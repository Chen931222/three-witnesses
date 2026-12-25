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
def common(LL,F=""):
    """三份頁面裡順序一致的行。先丟掉太長的、網址裡本來就有的字（那種字分不出是不是網站說的），
    每份最多看前 1500 行，再比對；最後最多列 400 行。先限制再比對，行數再多的頁面也不會卡住。"""
    LL=[[l for l in o[:20000] if len(l)<=200 and not (len(norm(l))>=2 and norm(l) in F)][:1500] for o in LL]; L=LL[0]
    for o in LL[1:]:
        m=difflib.SequenceMatcher(None,[norm(x) for x in L],[norm(x) for x in o],autojunk=False); L=[x for i,_,n in m.get_matching_blocks() for x in L[i:i+n]]
    return L[:400]
def take(url,host,to,path,ca=None):
    """三個見證人各自去開這一頁，留下證詞；把三個人都看到、順序也一樣的字，一行一行列出來給觀眾改。"""
    ws=[Witness(n,{host:to}) for n in "甲乙丙"]; e=capture(ws,host,path,None,ca); pubs={w.name:w.pub for w in ws}
    if len(e["證詞"])<3: raise Bad("有一個見證人沒連上，請再按一次")
    F=urltext(path); lines=common([visible(unlock(d,pubs[d["who"]],ca)[1]) for d in e["證詞"]],F)
    if not lines: raise Bad("這一頁沒有抓得到的字，它的內容可能要靠程式才載得出來")
    with lock: RS.clear(); RS.update(id=secrets.token_hex(8),url=url,host=host,at=time.time(),e=e,ws=ws,pubs=pubs,ca=ca,lines=lines)
def grab(b):
    url,host,to,path=target(b["url"])
    if RS.get("url")!=url or time.time()-RS["at"]>20: take(url,host,to,path)   # 同一頁 20 秒內不重抓，不要一直打別人的網站
    r=dict(RS); L=r["lines"]; kw=str(b.get("focus") or ""); f=next((i for i,l in enumerate(L) if kw and kw in l and len(l)>=6),None)
    if f is None: f=next((i for i,l in enumerate(L) if len(l)>=14),0)
    return {"id":r["id"],"url":r["url"],"host":r["host"],"time":when(r["e"]["證詞"][0]["p"]["t"]),"lines":L,"focus":f}
def judge(b):
    """觀眾改了幾句，拿整頁（改過的版本）去跟三個見證人的證詞對。
    每一行都要是網站送出的完整一行，而且順序一樣；只對上半句、或把別行的字搬過來，都不算。"""
    r=dict(RS)
    if not r or b.get("id")!=r["id"]: raise Bad("這份存證已經換掉了，請重新存證")
    L=r["lines"]; ed={}
    for i,t in list((b.get("edits") or {}).items())[:50]:
        i=int(i); t=re.sub(r"\s+"," ",str(t)).strip()[:200]
        if 0<=i<len(L) and t and norm(t)!=norm(L[i]): ed[i]=t
    if len(ed)>5: raise Bad("一次最多改五句")
    C=[ed.get(i,l) for i,l in enumerate(L)]; br=[x for x in b.get("bribed",[]) if x in r["pubs"]] if ed else []; T=[]
    fake=("<!doctype html><meta charset=utf-8><body>"+"".join("<p>"+html.escape(c,quote=False)+"</p>" for c in C)+"</body>").encode()
    for d in r["e"]["證詞"]:
        if d["who"] in br:   # 被收買的見證人：照觀眾改過的樣子，整頁重做一份假的
            try: d=bribe(d,next(w for w in r["ws"] if w.name==d["who"]),page=fake)
            except Bad: pass
        T.append(d)
    R=verify({"quote":C,"證詞":T},r["pubs"],r["ca"],sub=True)
    return {"ok":R["ok"],"n":R["n"],"changed":sorted(ed),"true":{i:L[i] for i in ed},"votes":[{k:v.get(k) for k in ("who","ok","why","time")} for v in R["votes"]]}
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
