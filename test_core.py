"""核心測試。全部只連這台電腦上自己架的測試網站，最後才開三個公開網頁。"""
import copy,json,time,urllib.parse,ssl
from core import *
word=["五年"]; Q="老闆：這台保固五年，壞了免費修。"; NEW="老闆：這台保固九年，壞了免費修。"
GLUE={"/dtdd":"<dl><dt>老闆：這台保固</dt><dd>九年，壞了免費修。</dd></dl>","/section":"<section>老闆：這台保固</section><section>九年，壞了免費修。</section>","/nop":"<p>老闆：這台保固<p>九年，壞了免費修。","/nest":"<div>老闆：這台保固<div>九年，壞了免費修。</div></div>","/td":"<table><tr><td>老闆：這台保固</td><td>九</td><td>年，壞了免費修。</td></tr></table>"}
def page(path):
    if path=="/login": return b"Set-Cookie: session=SECRET-LOGIN-123\r\n","<p>"+Q+"</p>"
    if path.startswith("/two"): v=urllib.parse.parse_qs(path.split("?")[1]); return b"","<p>老闆：這台保固"+v["a"][0]+v["b"][0]+"，壞了免費修。</p>"
    if path.startswith("/cut"): return b"","<p>搜尋："+urllib.parse.unquote_plus(path.split("q=")[1])[:12]+"</p>"
    if path.startswith("/search"): return b"","<p>搜尋："+urllib.parse.unquote_plus(path.split("q=")[1])+"</p>"
    if path=="/split": return b"","<p>老闆：這台保固</p><p>九年，壞了免費修。</p>"
    if path in GLUE: return b"",GLUE[path]
    if path=="/post": return b"","<p>網友留言：</p><p>"+NEW+"</p>"
    if path=="/attr": return b"","<p>老闆：這台保固一年。</p><a title=\"x>"+NEW+"\">連結</a>"
    if path=="/scriptx": return b"","<p>老闆：這台保固一年。</p><script>var a=\"</scriptx><p>"+NEW+"</p>\";</script>"
    if path=="/header": return b"","<head><script>var a=\"</head><p>"+NEW+"</p>\";</script></head><p>老闆：這台保固一年。</p>"
    if path=="/quote": return b"","<p>老闆：這台保固一年。</p><a title=\"<p>"+NEW+"</p>"
    if path=="/hidden": return b"","<p>老闆：這台保固一年。</p><!-- "+NEW+" -->"
    return b"",f"<html><head><title>x</title></head><body><p>老闆：這台保固{word[0]}，壞了免費修。</p><p>你：好，那我先匯款。</p></body></html>"
CA=mkcert("展場測試憑證",ca=True); FA=mkcert("假憑證",ca=True)
S=Site(mkcert("shop.test",CA),page); F=Site(mkcert("shop.test",FA),page); O=Site(mkcert("other.test",CA),page); X=Site(mkcert("shop.test",CA,days=(-400,-30)),page)
R={"shop.test":("127.0.0.1",S.port)}; W=[Witness(n,R) for n in "甲乙丙"]; P={w.name:w.pub for w in W}; ok=lambda e,**k:verify(e,P,CA[1],**k)
cap=lambda path,q,**k:capture(W,"shop.test",path,q,CA[1],**k)
t0=time.time(); e=cap("/chat?id=7",Q); dt=time.time()-t0; r=ok(e)
assert r["ok"] and r["n"]==3 and r["votes"][0]["url"]=="https://shop.test/chat?id=7",r
print(f"真的證物：通過 3/3，{dt:.2f} 秒，檔案 {len(json.dumps(e))//1024} KB")
print("同一測試頁存證 20 次：通過",sum(ok(cap(f"/{i}",Q))["ok"] for i in range(20)),"/20")
assert ok(cap("/chat",[Q,"你：好，那我先匯款。"]))["ok"]; print("整頁每一行都比對：通過")
word[0]="一年"; e1=cap("/chat","老闆：這台保固一年，壞了免費修。"); assert ok(e)["ok"]; print("老闆事後改掉網站：舊證物還是成立")
T=[]
def add(n,f):
    x=copy.deepcopy(e); y=f(x); T.append((n,y or x))
def q(s): return lambda x:x.update(quote=s)
def each(f):
    def g(x):
        for d in x["證詞"]: f(d)
    return g
bw=lambda d:next(w for w in W if w.name==d["who"])
def br(names,src=e,quote=NEW,**k):
    x=copy.deepcopy(src); x["quote"]=quote; x["證詞"]=[bribe(d,bw(d),(Q,quote),**k) if d["who"] in names else d for d in x["證詞"]]; return x
# 一、改內容
add("把五年改成十年",q("老闆：這台保固十年，壞了免費修。")); add("加一句運費我出",q(Q+"運費我出。")); add("刪掉一半再接",q("老闆：這台保固五年，免費修。")); add("換說話的人",q("你：這台保固五年，壞了免費修。")); add("空白的話",q(""))
add("整頁比對時刪掉一行",q([Q])); add("整頁比對時把兩行對調",q(["你：好，那我先匯款。",Q]))
T.append(("把兩行拼成一句沒說過的話",cap("/split",NEW))); T+=[("把兩格的字黏成一句（"+n+"）",cap(p,NEW)) for n,p in (("名詞和解釋","/dtdd"),("兩個區塊","/section"),("沒寫結尾的段落","/nop"),("包在裡面的區塊","/nest"),("表格的格子","/td"))]; T.append(("把字藏在標籤的屬性裡",cap("/attr",NEW))); T.append(("把字藏在 script 裡，用 </scriptx> 假裝結束",cap("/scriptx",NEW))); T.append(("把字藏在 head 的 script 裡，用 </head> 假裝結束",cap("/header",NEW))); T.append(("把字藏在沒關的引號後面",cap("/quote",NEW))); T.append(("拿註解裡看不到的字當證據",cap("/hidden",NEW)))
QQ="老闆：這台保固一年，壞了免費修。"; pa=cap("/a",QQ); pb=cap("/b",QQ); T.append(("拿兩個不同網址的證詞湊兩票",{"quote":QQ,"證詞":[pa["證詞"][0],pb["證詞"][1]]}))
po=cap("/chat",QQ); pu=cap("/post",NEW); T.append(("只收買一個，另一票拿同站留言頁來湊",{"quote":NEW,"證詞":[bribe(po["證詞"][0],W[0],(QQ,NEW)),pu["證詞"][1],po["證詞"][2]]}))
def refin(d):
    """把握手結尾（Finished）的檢查碼改掉一個位元，用握手鑰匙重新加密，再請見證人簽名。"""
    x=copy.deepcopy(d); _,S=suite(x["p"]); k,iv=opener(x["keys"]["SERVER_HANDSHAKE_TRAFFIC_SECRET"],S); R=[list(r) for r in records(bytes.fromhex(x["p"]["s"]))]; E=[i for i,r in enumerate(R) if r[0]==23]; hs=b""
    for q,i in enumerate(E):
        pt=k.decrypt((iv^q).to_bytes(12,"big"),R[i][2],R[i][1]); hs+=pt[:-1]
        if any(m[0]==20 for m in msgs(hs)): pt=pt[:-2]+bytes([pt[-2]^1])+pt[-1:]; R[i][2]=k.encrypt((iv^q).to_bytes(12,"big"),pt,R[i][1]); break
    x["p"]["s"]=b"".join(r[1]+r[2] for r in R).hex(); x["sig"]=bw(d).sign(x["p"]); return x
T.append(("握手結尾的檢查碼被改過（見證人還幫忙重簽）",{"quote":QQ,"證詞":[refin(d) for d in po["證詞"]]}))
# 二、動證物
add("改見證時間",each(lambda d:d["p"].update(t=1))); add("改網站名稱",each(lambda d:d["p"].update(host="bank.test"))); add("改加密資料一個字",each(lambda d:d["p"].update(s=d["p"]["s"][:-9]+("0" if d["p"]["s"][-9]!="0" else "1")+d["p"]["s"][-8:]))); add("砍掉後半段",each(lambda d:d["p"].update(s=d["p"]["s"][:len(d["p"]["s"])//2])))
add("拿別次的鑰匙",lambda x:[a.update(keys=b["keys"]) for a,b in zip(x["證詞"],e1["證詞"])] and None); add("換成別次的證詞",lambda x:x.update(證詞=e1["證詞"]))
# 三、見證人
add("同一個見證人複製三份",lambda x:x.update(證詞=[x["證詞"][0]]*3)); add("只交一個見證人",lambda x:x.update(證詞=x["證詞"][:1])); add("改見證人名字充數",lambda x:x.update(證詞=[x["證詞"][0],{**x["證詞"][0],"who":"乙"}]))
T.append(("自己架三個假見證人",capture([Witness(n,R) for n in "甲乙丙"],"shop.test","/c","老闆：這台保固一年，壞了免費修。",CA[1])))
T+=[("收買一個見證人（甲、乙、丙各試一次）",[br(n) for n in "甲乙丙"])]
# 四、網址和網站
enc=lambda s:"/search?q="+urllib.parse.quote(s)
T.append(("把假話塞進搜尋網址",cap(enc(NEW),NEW))); T.append(("塞進網址，再用 &#…; 編碼躲檢查",cap(enc("".join(f"&#{ord(c)};" for c in NEW)),NEW))); T.append(("塞進網址，中間插標籤躲檢查",cap(enc(NEW[:6]+"<b></b>"+NEW[6:]),NEW)))
T.append(("塞進網址，用帶 > 的屬性躲檢查",cap(enc(NEW[:6]+'<b x=">">'+NEW[6:]),NEW)))
add("拿掉握手那把鑰匙",each(lambda d:d["keys"].pop("CLIENT_HANDSHAKE_TRAFFIC_SECRET"))); add("只把看得到網址的那把鑰匙換成別次的",lambda x:[a["keys"].update(CLIENT_TRAFFIC_SECRET_0=b["keys"]["CLIENT_TRAFFIC_SECRET_0"]) for a,b in zip(x["證詞"],e1["證詞"])] and None)
x=cap(enc(NEW),NEW); [d["keys"].pop("CLIENT_TRAFFIC_SECRET_0") for d in x["證詞"]]; T.append(("塞進網址，再把看得到網址的那把鑰匙拿掉",x))
T.append(("同一張憑證的別站頁面冒充（改 Host）",cap("/chat","老闆：這台保固一年，壞了免費修。",hosthdr="other.test")))
T.append(("在要求裡多塞一個標頭",cap("/chat","老闆：這台保固一年，壞了免費修。",_extra="X-Forwarded-Host: other.test\r\n")))
real=ssl.create_default_context
def loose(*a,**k): c=real(*a,**k); c.check_hostname=False; c.verify_mode=ssl.CERT_NONE; return c
for srv,nm,qq in ((F,"架假網站","八年"),(O,"用別家網站的真憑證","八年"),(X,"用過期的憑證","八年")):
    word[0]=qq; bad=[Witness(w.name,{"shop.test":("127.0.0.1",srv.port)}) for w in W]
    for b,w in zip(bad,W): b.key,b.pub=w.key,w.pub
    ssl.create_default_context=loose
    try: T.append((nm,capture(bad,"shop.test","/c",f"老闆：這台保固{qq}，壞了免費修。",CA[1])))
    finally: ssl.create_default_context=real
c=0
for n,x in T:
    rs=[ok(y) for y in (x if isinstance(x,list) and n.startswith("收買") else [x])]; good=not any(r["ok"] for r in rs); c+=good
    print("  "+("抓到" if good else "沒抓到！！"),n,"→",next((v.get("why") for v in rs[0]["votes"] if v.get("why")),f"只有 {rs[0]['n']} 個見證人"))
for n,f in (("在網址裡夾換行偷加標頭",lambda:cap("/chat HTTP/1.1\r\nHost: other.test\r\n\r\nGET /x","x")),("分段長度填負數",lambda:dechunk(b"-5\r\nabc\r\n0\r\n\r\n")),("分段長度比實際內容長",lambda:dechunk(b"ff\r\nabc\r\n0\r\n\r\n")),("最後一段後面再接一份回應",lambda:dechunk(b"3\r\nabc\r\n0\r\n\r\nHTTP/1.1 200 OK\r\n\r\nx"))):
    try: f(); print("  沒抓到！！",n); T.append((n,None))
    except Bad as z: c+=1; T.append((n,None)); print("  抓到",n,"→",z)
print(f"造假測試：抓到 {c}/{len(T)}")
for n,h in (("十萬個沒關的註解","<!--"*100000),("五十萬個沒關的角括號","<"*500000),("十萬個沒關的 script","<script>"*100000),("十萬個沒關的標籤","<a "*100000),("十萬個沒關的引號","<a x=\""*100000),("二十萬個 <!","<!"*200000),("二十萬個斜線","<a "+"/"*200000),("十萬個沒關的註解橫線","<!--"+"- "*100000),("十萬個屬性等號","<a "+"x= "*100000)):
    t1=time.time(); visible(h); print(f"刁鑽頁面：{n} → {time.time()-t1:.2f} 秒")
for n,p,qq in (("連同網站自己的字一起引用",enc(NEW),"搜尋："+NEW),("拆成兩個參數","/two?a="+urllib.parse.quote("九")+"&b="+urllib.parse.quote("年"),NEW),("只夾帶一個數字","/two?a=9&b="+urllib.parse.quote("年"),"老闆：這台保固9年，壞了免費修。"),("網站只印前面一段",enc(NEW).replace("/search","/cut"),"搜尋："+NEW[:12])):
    x=cap(p,qq); r=ok(x); body=norm("".join(visible(unlock(x["證詞"][0],P[x["證詞"][0]["who"]],CA[1])[1]))); print("網址夾帶：",n,"→","擋下" if norm(qq) in body and not r["ok"] and all("網址自己帶進去" in v.get("why","") for v in r["votes"]) else "不對！！ "+str(r["votes"]))
def tack(d,side,inner):
    """在連線最後多接一筆用正確鑰匙加密的內部訊息，再請見證人簽名。只用來測核對規則。"""
    x=copy.deepcopy(d); _,S=suite(x["p"]); k,iv=opener(x["keys"][("SERVER" if side=="s" else "CLIENT")+"_TRAFFIC_SECRET_0"],S); E=[r for r in records(bytes.fromhex(x["p"][side])) if r[0]==23]
    for st in range(len(E)):
        try: k.decrypt(iv.to_bytes(12,"big"),E[st][2],E[st][1]); break
        except Exception: continue
    hd=b"\x17\x03\x03"+struct.pack(">H",len(inner)+16); x["p"][side]+=(hd+k.encrypt((iv^(len(E)-st)).to_bytes(12,"big"),inner,hd)).hex(); x["sig"]=bw(d).sign(x["p"]); return x
for n,side,inner,want in (("網站那一半多一張下次連線用的票（正常，應該要過）","s",b"\x04\0\0\x01\0\x16",None),("網站那一半中途換鑰匙","s",b"\x18\0\0\x01\0\x16","連線中途換過鑰匙，不收"),("使用者那一半中途換鑰匙","c",b"\x18\0\0\x01\0\x16","連線中途換過鑰匙，不收")):
    r=ok({**e,"證詞":[tack(d,side,inner) for d in e["證詞"]]}); good=r["ok"] if want is None else (not r["ok"] and all(v.get("why")==want for v in r["votes"])); print("換鑰匙規則：",n,"→","符合預期" if good else "不對！！ "+str(r["votes"]))
tt=sorted(d["p"]["t"] for d in e["證詞"][1:]); r=ok(br("甲",quote=Q,t=tt[0]-299)); print("收買一個把時間往前調 299 秒：","回報的時間沒被拉走" if r["ok"] and r["n"]==3 and r["time"]==when(tt[0]) else "時間被拉走了！！ "+str(r["time"]))
r=verify(e,P,CA[1],exact=True); r2=verify({**e,"quote":Q[:8]},P,CA[1],exact=True); r3=verify({**e,"quote":Q[:8]},P,CA[1]); print("整行比對：","整行通過、半句不收（鬆的比法才收半句）" if r["ok"] and not r2["ok"] and r3["ok"] else "不對！！")
r=ok(br("甲",quote=Q,t=e["證詞"][0]["p"]["t"]-10**7)); print("收買一個只改時間：",f"內容仍通過，時間還是另外兩個見證人的（{r['n']}/3）" if r["ok"] and r["time"]==when(e["證詞"][1]["p"]["t"]) else "時間被改掉了！！")
print("極限：三個收買兩個 →","騙得過" if ok(br("甲乙"))["ok"] else "抓到")
word[0]="一年"; el=cap("/chat","老闆：這台保固一年，壞了免費修。",cookie="login=abcdef999"); j=json.dumps(el)
print("登入模式：證物裡找得到 cookie：",("abcdef999" in j) or (b"abcdef999".hex() in j),"；交出的鑰匙解得開「我→網站」那一半：","CLIENT_TRAFFIC_SECRET_0" in el["證詞"][0]["keys"],"；一般核對：","通過" if ok(el)["ok"] else "不收（看不到網址）","；放寬後：","通過" if ok(el,need_url=False)["ok"] else "不過")
try: cap("/login","x",cookie="login=abcdef999"); print("回應帶 Set-Cookie：沒擋！！")
except Bad as x: print("回應帶 Set-Cookie：拒絕匯出")
for h,p,s in (("www.ptt.cc","/bbs/Bank_Service/M.1767189742.A.A29.html","結果一銀行內互轉 自己對方都只能打4個字 反而受限更多"),("sitcon.org","/2027/cfp/demo/","送出後仍可在截止前隨時修改稿件"),("example.com","/","This domain is for use in")):
    try:
        w3=[Witness(n) for n in "甲乙丙"]; t=time.time(); x=capture(w3,h,p,s); r=verify(x,{w.name:w.pub for w in w3}); print("真實網站",h,"通過" if r["ok"] else "沒過",f"{r['n']}/3 {time.time()-t:.1f} 秒",r["votes"][0].get("why",""))
    except Exception as z: print("真實網站",h,"失敗",z)
