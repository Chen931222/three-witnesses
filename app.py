"""攤位程式。執行後打開 http://127.0.0.1:8042"""
import http.server,json,html,sys,os,threading,urllib.parse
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
def real(b):
    """觀眾貼真的網址。只連公開網站的 443，不連內部網路。"""
    url=str(b["url"]).strip()[:500]; u=urllib.parse.urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.port not in (None,443): raise Bad("請貼 https 開頭的公開網址")
    try: ips={x[4][0] for x in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)}
    except OSError: raise Bad("找不到這個網站")
    if not ips or not all(ipaddress.ip_address(i).is_global for i in ips): raise Bad("只能連公開的網站")
    ip=sorted(ips,key=lambda i:":" in i)[0]; ws=[Witness(n,{u.hostname:(ip,443)}) for n in "甲乙丙"]
    r=verify(capture(ws,u.hostname,urllib.parse.quote(u.path or "/",safe="/%")+("?"+urllib.parse.quote(u.query,safe="=&%+/:,;@._~!$'()*-") if u.query else ""),str(b["quote"])[:200]),{w.name:w.pub for w in ws})
    return {"ok":r["ok"],"n":r["n"],"line":r["line"],"votes":[{k:v.get(k) for k in ("who","ok","why","time","url")} for v in r["votes"]]}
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
        f={"/state":state,"/check":check,"/real":real,"/reset":reset,"/later":later}.get(s.path); n=int(s.headers.get("Content-Length") or 0)
        if not f or not s.local() or n>50000 or s.headers.get("Content-Type")!="application/json": return s.out(404,b"","text/plain")
        try:
            b=json.loads(s.rfile.read(n) or b"{}")
            if f is real: r=f(b)
            else:
                with lock: r=f(b)
        except Bad as x: r={"error":str(x)}
        except Exception as x: r={"error":"連不上這個網站，或它不支援"}; print(repr(x),file=sys.stderr)
        s.out(200,json.dumps(r,ensure_ascii=False).encode(),"application/json")
def index(): return open(os.path.join(HERE,"index.html"),"rb").read()
def serve(port=PORT): return http.server.ThreadingHTTPServer(("127.0.0.1",port),H)
if __name__=="__main__": print(f"打開 http://127.0.0.1:{PORT}",flush=True); serve().serve_forever()
