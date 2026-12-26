"""攤位程式。執行後打開 http://127.0.0.1:8042
三件事分開做：
  存證　　三個見證人各自幫你開一次網頁，把網站送來的加密資料封存、簽名。
  你手上　證物檔在你手上：你可以改它主張的那一句、動裡面的位元，或讓見證人改口。
  核驗機　另外開一支 verify.py，只把證物檔的內容交給它。它不知道原文，也不知道你做了什麼。"""
import http.server,json,html,sys,os,threading,urllib.parse,secrets,subprocess,shutil,webbrowser
from core import *
HERE=os.path.dirname(os.path.abspath(__file__)); PORT=8042; KF=os.path.join(HERE,"見證人.json"); LF=os.path.join(HERE,"見證人_本機.json"); SF=os.path.join(HERE,"私鑰_不要外流.json"); CF=os.path.join(HERE,"挑戰.json")
pemk=lambda k: k.private_bytes(PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()).decode()
hexpub=lambda k: k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
def ring():
    """三個見證人固定的鑰匙，和假賣場用的測試憑證。回傳（私鑰, 測試憑證, 這組公鑰寫在哪個檔）。
    見證人.json 是展場那一組的公鑰，跟著 repo 走，這支程式只讀不寫。
    這台電腦沒有展場的私鑰時，另外產生一組自己的：公鑰寫進 見證人_本機.json，私鑰寫進 私鑰_不要外流.json（只留在這台電腦）。"""
    for fn in (KF,LF):
        try:
            pub=json.load(open(fn,encoding="utf-8-sig")); sec=json.load(open(SF,encoding="utf-8-sig")); K={n:serialization.load_pem_private_key(sec[n].encode(),None) for n in "甲乙丙"}
            ca=(serialization.load_pem_private_key(sec["測試憑證"].encode(),None),x509.load_pem_x509_certificate(pub["測試憑證"].encode()))
            if all(hexpub(K[n])==pub["公鑰"][n] for n in "甲乙丙"): return K,ca,fn
        except (OSError,KeyError,ValueError,TypeError): pass
    if os.path.exists(LF): shutil.copyfile(LF,LF[:-5]+"_舊.json")
    K={n:ed25519.Ed25519PrivateKey.generate() for n in "甲乙丙"}; ca=mkcert("展場測試憑證",ca=True,days=(-1,800))
    json.dump({"說明":"三個見證人的公鑰（Ed25519，十六進位）。核驗機只認這三把。測試憑證只用在攤位自己架的假賣場 shop.test。","公鑰":{n:hexpub(K[n]) for n in "甲乙丙"},"測試憑證":ca[1].public_bytes(PEM).decode()},open(LF,"w",encoding="utf8"),ensure_ascii=False,indent=1)
    if os.path.exists(SF): os.replace(SF,SF[:-5]+"_舊.json")   # 舊的私鑰不直接蓋掉
    with os.fdopen(os.open(SF,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf8") as f:   # 一建立就只有自己讀得到（Windows 上靠資料夾本身的權限）
        json.dump({**{n:pemk(K[n]) for n in "甲乙丙"},"測試憑證":pemk(ca[0])},f,ensure_ascii=False,indent=1)
    print("這台電腦沒有展場見證人的私鑰，已經產生一組自己的見證人（見證人_本機.json）。",file=sys.stderr); return K,ca,LF
KEY,CA,RING=ring(); P={n:k.public_key() for n,k in KEY.items()}
CHAT=[("你","請問這台相機有保固嗎？"),("老闆","有，保固一年。"),("你","壞了運費誰出？"),("老闆","運費你自己出喔。"),("你","好，那我匯款了。")]
LATER={3:"我沒講過運費的事。"}
now=list(CHAT); said=[]; lock=threading.Lock()   # said：觀眾在假賣場留的言
def page(path):
    """假賣場。/chat/7 是聊天室，下面有訪客留言（換行會照樣換行）；/search?q= 是搜尋，會把你搜的字印在頁面上。"""
    u=urllib.parse.urlsplit(path); esc=html.escape; chat="".join(f"<p>{w}：{esc(t)}</p>" for w,t in now)
    if u.path=="/search":
        q=(urllib.parse.parse_qs(u.query).get("q") or [""])[0][:80]; hit=[f"<p>{w}：{esc(t)}</p>" for w,t in now if q and q in t]
        return b"","<html><head><title>搜尋</title></head><body><h1>賣場搜尋</h1><p>你找的是「"+esc(q)+"」，結果如下。</p>"+("".join(hit) or "<p>沒有符合的對話。</p>")+"</body></html>"
    return b"","<html><head><title>聊天室</title></head><body><h1>相機賣場｜對話紀錄</h1>"+chat+"<h2>訪客留言</h2>"+("".join("<p>訪客留言："+esc(t).replace("\n","<br>")+"</p>" for t in said) or "<p>還沒有人留言。</p>")+"</body></html>"
SHOP=Site(mkcert("shop.test",CA),page); SHOPURL="https://shop.test/chat/7"
PAGES=[{"name":"假賣場","url":SHOPURL,"focus":"運費你"},{"name":"SITCON 徵稿","url":"https://sitcon.org/2027/cfp/demo/","focus":"截止日期"},{"name":"今天的新聞","url":"https://www.cna.com.tw/","focus":"即時"},{"name":"PTT 熱門看板","url":"https://www.ptt.cc/bbs/hotboards.html","focus":"◎"},{"name":"職涯博覽會","url":"https://www.yourator.co/2027-careerfair/","focus":"2027.1.9"}]
def quest():
    try: return json.load(open(CF,encoding="utf-8-sig"))
    except (OSError,ValueError): return {}
def target(url):
    """觀眾貼的網址。只連公開網站的 443，不連內部網路；例外是攤位自己架的假賣場。"""
    url=str(url).strip()[:500]; u=urllib.parse.urlsplit(url)
    if u.scheme=="https" and u.hostname=="shop.test":
        if u.path not in ("/chat/7","/search") or u.port: raise Bad("假賣場只有 /chat/7 和 /search?q=你要找的字")
        return url,"shop.test",("127.0.0.1",SHOP.port),u.path+("?"+urllib.parse.quote(u.query,safe="=&%+") if u.query else "")
    if u.scheme!="https" or not u.hostname or u.port not in (None,443): raise Bad("請貼 https 開頭的公開網址")
    try: ips={x[4][0] for x in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)}
    except OSError: raise Bad("找不到這個網站")
    if not ips or not all(ipaddress.ip_address(i).is_global for i in ips): raise Bad("只能連公開的網站")
    return url,u.hostname,(sorted(ips,key=lambda i:":" in i)[0],443),urllib.parse.quote(u.path or "/",safe="/%")+("?"+urllib.parse.quote(u.query,safe="=&%+/:,;@._~!$'()*-") if u.query else "")
RS={}   # 存證，最多留 6 份（兩個分頁同時開也不會互相蓋掉）
def common(LL,u=None):
    """三份頁面裡順序一致的行，回傳（每一行的字，每個見證人那份裡的第幾行）。
    先丟掉太長的、網址裡本來就有的字（那種字分不出是不是網站說的），每份最多看前 1500 行，再比對；最後最多列 400 行。
    先限制再比對，行數再多的頁面也不會卡住。"""
    A=[[(i,l) for i,l in enumerate(o[:20000]) if len(l)<=200 and not echo(l,u)][:1500] for o in LL]; R=[(l,[i]) for i,l in A[0]]
    for o in A[1:]:
        m=difflib.SequenceMatcher(None,[norm(l) for l,_ in R],[norm(l) for _,l in o],autojunk=False); R=[(R[x+k][0],R[x+k][1]+[o[y+k][0]]) for x,y,n in m.get_matching_blocks() for k in range(n)]
    R=R[:400]; return [l for l,_ in R],[list(c) for c in zip(*(p for _,p in R))]
def take(url,host,to,path,ca=None):
    """三個見證人各自去開這一頁，留下證詞；把三個人都記到、順序也一樣的字，一行一行列出來。"""
    ws=[Witness(n,{host:to},KEY[n]) for n in "甲乙丙"]; u=urltext(path); e=capture(ws,host,path,None,ca)
    if len(e["證詞"])<3: raise Bad("有一個見證人沒連上，請再按一次")
    LL=[]
    for d in e["證詞"]:
        head,body=unlock(d,P[d["who"]],ca); st=(head.split(None,2)+["",""])[1]
        if st[:1]=="3": raise Bad("這個網址會轉到別頁，請貼轉過去之後的網址")
        if st!="200": raise Bad(f"網站沒有給這一頁（代碼 {st[:3]}）")
        m=re.search(r"(?im)^content-type:[^\r\n]*charset=[\"']?([\w-]+)",head) or re.search(r"(?i)<meta[^>]{0,200}charset=[\"']?([\w-]+)",body[:3000])
        if m and m[1].lower() not in ("utf-8","utf8"): raise Bad(f"這一頁的文字編碼是 {m[1][:20]}，還不支援")
        LL.append(visible(body))
    lines,at=common(LL,u)
    if not lines: raise Bad("這一頁沒有抓得到的字，它的內容可能要靠程式才載得出來")
    r=dict(id=secrets.token_hex(8),url=url,host=host,made=time.time(),e=e,ws=ws,lines=lines,at={d["who"]:a for d,a in zip(e["證詞"],at)},full={d["who"]:o for d,o in zip(e["證詞"],LL)})
    with lock:
        RS[r["id"]]=r
        while len(RS)>6: RS.pop(next(iter(RS)))
    return r
def got(b):
    with lock: r=RS.get(str(b.get("id")))
    if not r: raise Bad("這份存證已經清掉了，請重新存證")
    return r
def spot(d):
    """最大的那一筆加密紀錄（頁面內容）在這份證詞裡從第幾個位元組開始。"""
    pos=0; best=(0,0)
    for t,hd,x in records(bytes.fromhex(d["p"]["s"])):
        if t==23 and len(x)>best[1]: best=(pos+5,len(x))
        pos+=5+len(x)
    return best[0]
def cards(T): return [{"who":d["who"],"sig":d["sig"][:20],"time":when(d["p"]["t"]),"size":len(d["p"]["s"])//2,"hex":d["p"]["s"][2*spot(d):2*spot(d)+48]} for d in T]
def grab(b):
    url,host,to,path=target(b["url"]); local=host=="shop.test"
    with lock:
        r=None if local else next((x for x in reversed(list(RS.values())) if x["url"]==url and time.time()-x["made"]<=20),None)   # 同一頁 20 秒內不重抓，不要一直打別人的網站
    r=r or take(url,host,to,path,CA[1] if local else None); L=r["lines"]; kw=str(b.get("focus") or ""); k=L.index(kw)+1 if kw in L else 0   # 剛好是一行小標題，就從它下面找
    f=next((i for i,l in enumerate(L) if i>=k and len(l)>=(10 if k else 6) and kw and (k or kw in l)),None)
    if f is None: f=next((i for i,l in enumerate(L) if len(l)>=14),0)
    return {"id":r["id"],"url":r["url"],"host":r["host"],"local":local,"time":when(r["e"]["證詞"][0]["p"]["t"]),"lines":L,"focus":f,"w":cards(r["e"]["證詞"])}
def build(b):
    """照觀眾現在手上的樣子做出那份證物檔：主張的那一句、哪幾個見證人改口、動了哪幾個位元組。"""
    r=got(b); L=r["lines"]; i=int(b.get("i") or 0); text=re.sub(r"\s+"," ",str(b.get("text") or "")).strip()[:200]
    if not 0<=i<len(L): raise Bad("沒有這一行")
    if not norm(text): raise Bad("那一句不能是空的")
    br=[n for n in "甲乙丙" if n in (b.get("bribed") or [])] if norm(text)!=norm(L[i]) else []; q=quest().get("句子"); F=b.get("flip") or {}; T=[]
    if br and q and norm(str(q)) in norm(text): raise Bad("這一句是挑戰題，攤位不幫你收買見證人。")
    for d in r["e"]["證詞"]:
        if d["who"] in br:   # 改口的見證人：照觀眾改過的樣子，整頁重做一份
            at=r["at"][d["who"]]; P2=r["full"][d["who"]][:at[-1]+1]; P2[at[i]]=text
            try: d=bribe(d,next(w for w in r["ws"] if w.name==d["who"]),page=("<!doctype html><meta charset=utf-8><body>"+"".join("<p>"+html.escape(c,quote=False)+"</p>" for c in P2)+"</body>").encode())
            except Bad: pass
        d=copy.deepcopy(d); h=d["p"]["s"]; o=spot(d)
        for k in {int(x) for x in list(F.get(d["who"]) or [])[:24]}:   # 觀眾點過的位元組，各動最低那一個位元
            if 0<=k<24 and 2*(o+k)+2<=len(h): j=2*(o+k); h=h[:j]+f"{int(h[j:j+2],16)^1:02x}"+h[j+2:]
        d["p"]["s"]=h; T.append(d)
    return r,{"格式":"截圖是你P的/3","主張":text,"證詞":T}
def machine(raw):
    """核驗機是另一支程式：另外開一個 verify.py，只把檔案內容從標準輸入交給它。"""
    try:
        p=subprocess.run([sys.executable,os.path.join(HERE,"verify.py"),"--json",*(["--keys",RING] if RING!=KF else []),"-"],input=raw,capture_output=True,timeout=40,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),env={**os.environ,"PYTHONUTF8":"1","PYTHONDONTWRITEBYTECODE":"1"})
        return json.loads(p.stdout.decode("utf8"))
    except Exception: return {"error":"核驗機沒有回應"}
dump=lambda e: json.dumps(e,ensure_ascii=False).encode()
def hand(b): return {"w":cards(build(b)[1]["證詞"])}
BOSS=re.compile(r"老闆\s*[：:]")
def shop(b,e,m):
    """假賣場自己的說法：這句話老闆到底講過沒有。這是賣場（網站本人）知道的事，核驗機不知道。"""
    q=norm(e["主張"]); told={norm(f"{w}：{t}") for w,t in CHAT if w=="老闆"}|{norm(f"{CHAT[i][0]}：{t}") for i,t in LATER.items()}; br=bool(b.get("bribed")) and norm(e["主張"])!=norm(got(b)["lines"][int(b.get("i") or 0)])
    with lock: mine=any(q==norm(x) for t in said for x in t.split("\n"))
    return {"looks":bool(BOSS.match(e["主張"].strip())),"told":q in told,"how":"收買" if br else "留言" if mine else "新"}
def send(b):
    r,e=build(b); m=machine(dump(e)); out={"m":m,"w":cards(e["證詞"])}
    if r["host"]=="shop.test" and not m.get("error"): out["shop"]=shop(b,e,m)
    return out
def talk(b):
    """觀眾在假賣場留言，或把賣場恢復原狀。"""
    with lock:
        if b.get("op")=="reset": said.clear(); now[:]=CHAT
        else:
            t="\n".join(re.sub(r"[^\S\n]+"," ",x).strip() for x in str(b.get("text") or "").replace("\r","").split("\n")[:4])[:120].rstrip()   # 第一行空著也照樣換行
            if not t: raise Bad("留言不能是空的")
            said.append(t); del said[:-3]   # 只留最新三則
        return {"said":list(said)}
def file(b):
    """下載當下手上那份證物。例外：真網站上收買過見證人的那一份不給下載。
    那種檔案用公開的三把公鑰驗得過，帶出攤位就能拿去冒充真網站說過的話；假賣場的才可以帶走。"""
    r,e=build(b)
    if r["host"]!="shop.test" and any(n in "甲乙丙" for n in (b.get("bribed") or [])) and norm(e["主張"])!=norm(r["lines"][int(b.get("i") or 0)]): raise Bad("收買過見證人的假證物，只有假賣場那一頁可以下載。真網站的帶得走，就能拿去騙人。")
    return {"檔名":"證物_"+r["host"]+".json","內容":dump(e).decode()}
def later(b):
    """十秒例子：假賣場的老闆事後改口。"""
    with lock:
        for i,t in LATER.items(): now[i]=(now[i][0],t)
        return {"live":"".join(f"{w}：{t}" for i,(w,t) in enumerate(now) if i in LATER)}
def info(b=None): return {"pages":PAGES,"fingerprint":stamp(P),"pub":{n:hexpub(k) for n,k in KEY.items()},"quest":quest(),"repo":"github.com/Chen931222/three-witnesses"}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def out(s,code,b,ty): s.send_response(code); s.send_header("Content-Type",ty+"; charset=utf-8"); s.send_header("Content-Length",str(len(b))); s.send_header("Cache-Control","no-store"); s.end_headers(); s.wfile.write(b)
    def local(s): return s.headers.get("Host","").split(":")[0] in ("127.0.0.1","localhost")
    def do_GET(s):
        if s.path.split("?")[0]=="/" and s.local(): s.out(200,index(),"text/html")
        else: s.out(404,b"","text/plain")
    def do_POST(s):
        up=s.path=="/upload"; f={"/info":info,"/grab":grab,"/hand":hand,"/send":send,"/file":file,"/later":later,"/talk":talk}.get(s.path); n=int(s.headers.get("Content-Length") or 0)
        if not (f or up) or not s.local() or n>(16_000_000 if up else 50000) or s.headers.get("Content-Type")!=("application/octet-stream" if up else "application/json"): s.rfile.read(max(0,min(n,50000))); return s.out(404,b"","text/plain")   # 先讀完再拒收，不然 Windows 會直接斷線
        try:
            if up: r=machine(s.rfile.read(n))   # 外面拿來的檔案，原封不動交給核驗機
            else: r=f(json.loads(json.dumps(json.loads(s.rfile.read(n) or b"{}"),ensure_ascii=False).encode("utf8","ignore")))   # 被切成半個的表情符號丟掉
        except Bad as x: r={"error":str(x)}
        except Exception as x: r={"error":"連不上這個網站，或它不支援"}; print(repr(x),file=sys.stderr)
        s.out(200,json.dumps(r,ensure_ascii=False).encode(),"application/json")
def index(): return open(os.path.join(HERE,"index.html"),"rb").read()
class Server(http.server.ThreadingHTTPServer): allow_reuse_address=os.name!="nt"   # Windows 上開著的話，兩支攤位會搶同一個位置
def serve(port=PORT): return Server(("127.0.0.1",port),H)
def main(a):
    """--open：順便打開瀏覽器（隨身版的啟動檔用這個）。"""
    url=f"http://127.0.0.1:{PORT}"
    try: s=serve()
    except OSError:
        print(f"{PORT} 這個位置已經有程式在用，多半是攤位已經開著。直接看 {url}",flush=True)
        if "--open" in a: webbrowser.open(url)
        return 1
    print(f"攤位開好了：{url}\n關掉這個視窗，攤位就會停。",flush=True)
    if "--open" in a: threading.Timer(.5,webbrowser.open,(url,)).start()
    try: s.serve_forever()
    except KeyboardInterrupt: pass
    return 0
if __name__=="__main__": sys.exit(main(sys.argv[1:]))
