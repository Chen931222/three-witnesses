"""攤位測試：不開瀏覽器，直接呼叫後端。每一次核對都真的另外開一支 verify.py，只把檔案交給它。"""
import app,json,subprocess,sys,os,tempfile,copy,threading,http.client
n=tot=0; BOOTH=app.RING==app.KF   # 從 GitHub 抓下來的電腦沒有展場的私鑰，用的是自己那組見證人：不算挑戰題，核對時也要指定自己那組公鑰
def ck(name,good,more=""):
    global n,tot
    tot+=1; n+=bool(good); print(("  對 " if good else "  錯！！ ")+name,"→",more)
def bad(name,f):
    try: f(); ck(name,False,"竟然收了")
    except app.Bad as x: ck(name,True,str(x))
g=app.grab({"url":app.SHOPURL,"focus":"運費你"}); L=g["lines"]; i=g["focus"]; NEW="老闆：運費我出。"
def go(text=None,bribed="",flip=None,i_=None): return app.send({"id":g["id"],"i":i if i_ is None else i_,"text":L[i] if text is None else text,"bribed":list(bribed),"flip":flip or {}})["m"]
def tell(r): return ("通過" if r["ok"] else "不通過")+f" {r['n']}/3 "+"".join(w["who"]+("✓" if w["ok"] else "✗") for w in r["witnesses"])
print("假賣場：",len(L),"行，選到「"+L[i]+"」")
r=go(); ck("原樣",r["ok"] and r["n"]==3 and all(len(w["steps"])==8 and all(s["ok"] for s in w["steps"]) for w in r["witnesses"]),tell(r)+"，每人八步都過")
r=go(NEW); ck("改一句",not r["ok"] and r["n"]==0 and all(w["line"]==L[i] and not w["has"] for w in r["witnesses"]),tell(r)+"，三份紀錄都還是原本那句")
r=go(NEW,"甲"); ck("改一句＋一個改口",not r["ok"] and r["n"]==1,tell(r))
r=go(NEW,"丙"); ck("改一句＋換一個人改口",not r["ok"] and r["n"]==1 and r["witnesses"][2]["ok"],tell(r))
r=go(NEW,"甲乙"); ck("改一句＋兩個改口（規則的極限）",r["ok"] and r["n"]==2 and r["witnesses"][2]["line"]==L[i],tell(r)+"，丙的紀錄還是原本那句")
r=go(NEW,"甲乙丙"); ck("三個都改口",r["ok"] and r["n"]==3,tell(r))
r=go("運費你自己出"); ck("只主張半句",not r["ok"] and "一部分" in r["witnesses"][0]["why"],tell(r)+"，"+r["witnesses"][0]["why"])
r=go(L[i+1]); ck("主張頁面上另一行真的有的話",r["ok"] and r["n"]==3,tell(r))
r=go("老闆： 運費你自己出喔。"); ck("只多一個空白",r["ok"],tell(r))
bad("那一句是空的",lambda: go("  ")); bad("沒有這一行",lambda: go(i_=99)); bad("過期的存證",lambda: app.send({"id":"舊的","i":0,"text":"x"}))
r=go(flip={"甲":[3]}); w=r["witnesses"][0]; ck("動甲的一個位元",r["ok"] and r["n"]==2 and not w["ok"] and w["steps"][-1]["name"]=="見證人簽名",tell(r)+"，甲壞在「"+w["steps"][-1]["name"]+"」")
r=go(flip={"甲":[0],"乙":[23],"丙":[7,7,99]}); ck("三個人的位元都動",not r["ok"] and r["n"]==0,tell(r))
r=go(NEW,"甲乙",{"甲":[1]}); ck("兩個改口，其中一個的位元又被動",not r["ok"] and r["n"]==1,tell(r))
Q=app.quest()["句子"]; bad("挑戰句＋收買",lambda: go(Q,"甲乙")); bad("挑戰句前後加字＋收買",lambda: go("公告："+Q+"！","甲乙"))
r=go(Q); ck("挑戰句（沒收買）",not r["ok"] and (r["challenge"]["hit"] is False if BOOTH else r["challenge"] is None),tell(r))
x=app.later({}); r=go(); ck("老闆事後改口，手上的證物還是驗得過原本那句",r["ok"] and "沒講過" in x["live"],"賣場現在寫「"+x["live"]+"」；"+tell(r))
# ---- 下載的檔案就是當下那一份；在外面用 verify.py 核對 ----
V=[sys.executable,os.path.join(app.HERE,"verify.py")]; td=tempfile.mkdtemp(); E={**os.environ,"PYTHONUTF8":"1"}
def cli(doc,*a,name="e.json"):
    fn=os.path.join(td,name); open(fn,"wb").write(doc if isinstance(doc,bytes) else json.dumps(doc,ensure_ascii=False).encode()); p=subprocess.run(V+[fn,*a]+([] if BOOTH else ["--keys",app.RING]),capture_output=True,env=E,timeout=60); return p.returncode,p.stdout.decode("utf8","replace")
hd=lambda **k: {"id":g["id"],"i":i,"text":L[i],"bribed":[],"flip":{},**k}
real=json.loads(app.file(hd())["內容"]); fake=json.loads(app.file(hd(text=NEW,bribed=["甲","乙"]))["內容"]); one=json.loads(app.file(hd(text=NEW,bribed=["甲"]))["內容"])
c,o=cli(real); ck("下載真證物，在外面核對",c==0 and "通過" in o,o.strip().splitlines()[-2])
c,o=cli(fake); ck("下載兩個改口的那一份，在外面核對（下載的就是當下那份）",c==0,o.strip().splitlines()[-2])
c,o=cli(one); ck("下載一個改口的那一份",c==1 and "最接近的一行："+L[i] in o,o.strip().splitlines()[-1])
c,o=cli(real,"老闆：有，保固一年。"); ck("在外面改查另一句真的",c==0,"通過")
c,o=cli(real,"保固一年"); ck("在外面查半句",c==1,"不通過")
c,o=cli(b"\xff\x00 not json"); ck("不是證物的檔案",c==2,o.strip())
c,o=cli({"主張":"x","證詞":"abc"}); ck("格式不對的檔案",c==2,o.strip())
c,o=cli({"主張":L[i],"證詞":[{"who":"甲","p":{"s":"00","c":"00","host":"shop.test","t":1},"sig":"00","keys":{}}]}); ck("欄位亂填的證詞",c==1,"不通過")
me=[app.Witness(k,{"shop.test":("127.0.0.1",app.SHOP.port)}) for k in "甲乙丙"]; mine=app.capture(me,"shop.test","/chat/7",None,app.CA[1])
c,o=cli({"主張":"老闆：我沒講過運費的事。","見證人公鑰":{w.name:app.hexpub(w.key) for w in me},"證詞":mine["證詞"]}); ck("自己另外做三個見證人來簽（檔案裡還附上自己的公鑰）",c==1 and o.count("簽名對不上")==3,"不通過，三份簽名都對不上")
c,o=cli({"主張":NEW,"證詞":[one["證詞"][0],one["證詞"][0],one["證詞"][2]]}); ck("同一個改口的見證人放兩次",c==1,"不通過")
c,o=cli({"主張":L[i],"證詞":real["證詞"][:2]}); ck("只交兩份真的",c==0,"通過")
c,o=cli({"主張":L[i],"證詞":real["證詞"][:1]}); ck("只交一份真的",c==1,"不通過")
c,o=cli({"主張":L[i]+"\x1b[2J","證詞":real["證詞"]}); ck("主張裡夾控制字元",c==1 and "\x1b" not in o,"不通過，沒有印出控制字元")
g2=app.take("https://shop.test/chat/8","shop.test",("127.0.0.1",app.SHOP.port),"/chat/8",app.CA[1]); app.now[:]=app.CHAT
g3=app.take("https://shop.test/chat/8","shop.test",("127.0.0.1",app.SHOP.port),"/chat/8",app.CA[1])
c,o=cli({"主張":L[i],"證詞":[real["證詞"][0],g3["e"]["證詞"][1]]}); ck("兩份真的，但開的是不同網址",c==1,"不通過")
# ---- 開放題：在假賣場留言、搜尋，看核驗機收不收一句老闆沒講過的話 ----
FAKE="老闆：保固五年。"
def play(name,url,say=None,claim=FAKE,bribed=""):
    app.talk({"op":"reset"})
    if say is not None: app.talk({"text":say})
    a=app.grab({"url":url,"focus":"老闆"}); r=app.send({"id":a["id"],"i":a["focus"],"text":claim,"bribed":list(bribed)}); return a,r["m"],r.get("shop")
a,m,s=play("",app.SHOPURL,FAKE); ck("留言一行寫老闆的話",not m["ok"] and "一部分" in m["witnesses"][0]["why"],tell(m)+"，"+m["witnesses"][0]["why"])
_,m0,s0=play("",app.SHOPURL,"\n"+FAKE); a,m,s=play("",app.SHOPURL,"嗨\n"+FAKE); ck("留言分兩行（已知的騙法，第一行空著也一樣）",m0["ok"] and s0["how"]=="留言" and m["ok"] and m["n"]==3 and m["witnesses"][0]["around"][0]=="訪客留言：嗨" and s=={"looks":True,"told":False,"how":"留言"},tell(m)+"；核驗機列出前一行「"+m["witnesses"][0]["around"][0]+"」；賣場說老闆沒講過")
a,m,s=play("",app.SHOPURL,"嗨<br>"+FAKE); ck("留言裡自己打 <br>",not m["ok"],tell(m)+"，那一行是「"+m["witnesses"][0]["line"]+"」")
a,m,s=play("",app.SHOPURL,"嗨&#10;"+FAKE); ck("留言裡打換行的代碼",not m["ok"],tell(m))
a,m,s=play("",app.SHOPURL,"嗨</p><p>"+FAKE); ck("留言裡自己打標籤",not m["ok"],tell(m))
a,m,s=play("","https://shop.test/search?q="+app.urllib.parse.quote(FAKE)); ck("搜尋老闆沒講的話",not m["ok"] and "網址" in m["witnesses"][0]["why"],tell(m)+"，"+m["witnesses"][0]["why"])
a,m,s=play("","https://shop.test/search?q="+app.urllib.parse.quote("保固"),claim="老闆：有，保固一年。"); ck("搜尋真的有的字，再主張搜出來的那句",not m["ok"] and "網址" in m["witnesses"][0]["why"],tell(m)+"（寧可錯擋）")
a,m,s=play("",app.SHOPURL,bribed="甲乙"); ck("收買兩個（規則的極限，賣場標成收買）",m["ok"] and s["how"]=="收買" and not s["told"],tell(m))
a,m,s=play("",app.SHOPURL,claim="老闆：有，保固一年。"); ck("主張老闆真的講過的話",m["ok"] and s["told"],tell(m))
app.talk({"op":"reset"}); x=app.talk({"text":"一\n二\n三\n四\n五"+"長"*300}); ck("留言太長、太多行會被截短",x["said"][0].count("\n")==3 and len(x["said"][0])<=120,str(len(x["said"][0]))+" 個字")
for k in "abcd": x=app.talk({"text":k})
ck("只留最新三則留言",x["said"]==["b","c","d"],str(x["said"])); bad("空的留言",lambda: app.talk({"text":"  \n "})); app.talk({"op":"reset"})
L2=app.visible("<p>訪客留言：嗨\n老闆：保固五年。&#10;老闆：免運。\r\n結束</p><div>甲<br>乙</div>"); ck("原始碼裡的換行不算換行，只有標籤才算",L2==["訪客留言：嗨 老闆：保固五年。 老闆：免運。 結束","甲","乙"],str(L2))
# ---- 別人從 GitHub 抓下來：沒有展場的私鑰，先開攤位，再核對展場的真證物 ----
import shutil,socket
c2=os.path.join(td,"clone"); os.makedirs(os.path.join(c2,"挑戰")); [shutil.copy(os.path.join(app.HERE,f),os.path.join(c2,f)) for f in ("app.py","core.py","verify.py","index.html","見證人.json","挑戰.json","挑戰/真證物_sitcon.org.json")]
old=open(app.KF,"rb").read(); RUN="import app,json;app.talk({'text':'嗨'});a=app.grab({'url':app.SHOPURL,'focus':'運費你'});r=app.send({'id':a['id'],'i':a['focus'],'text':a['lines'][a['focus']]});open('mine.json','w',encoding='utf8').write(app.file({'id':a['id'],'i':a['focus'],'text':a['lines'][a['focus']]})['內容']);print(json.dumps([r['m']['ok'],r['m']['fingerprint']]))"
def there(*a): p=subprocess.run([sys.executable,*a],cwd=c2,capture_output=True,timeout=60,env={**E,"PYTHONDONTWRITEBYTECODE":"1"}); return p.returncode,p.stdout.decode("utf8","replace")
c,o=there("-c",RUN); f1=json.loads(o); ck("別人抓下來開攤位，用他自己的一組見證人",c==0 and f1[0] and f1[1]!=app.stamp(app.P),"通過，指紋跟展場不同")
ck("展場的公鑰沒有被蓋掉",open(os.path.join(c2,"見證人.json"),"rb").read()==old,"一個位元組都沒變"); c,o=there("verify.py","挑戰/真證物_sitcon.org.json"); ck("開過攤位之後，展場的真證物還是驗得過",c==0,o.strip().splitlines()[-2][:40])
c,o=there("-c",RUN); ck("再開一次還是同一組",json.loads(o)[1]==f1[1],"指紋一樣")
c1,_=there("verify.py","mine.json"); c,o=there("verify.py","--keys","見證人_本機.json","mine.json"); c3,o3=there("verify.py","--keys","沒有這個檔.json","mine.json"); ck("自己攤位的證物要指定自己那組公鑰才收",c1==1 and c==0 and c3==2,"沒指定：不通過；指定：通過；檔名打錯："+o3.strip()[:20])
s1=app.serve(8061)
try: app.serve(8061).server_close(); two=True
except OSError: two=False
s1.server_close(); ck("同一個位置不會開出兩支攤位",not two,"第二支開不起來")
# ---- 走 HTTP ----
g=app.grab({"url":app.SHOPURL,"focus":"運費你"}); i=g["focus"]   # 前面存了很多份，最早那份已經被擠掉
srv=app.serve(8044); threading.Thread(target=srv.serve_forever,daemon=True).start()
def web(path,body,ty="application/json"):
    c=http.client.HTTPConnection("127.0.0.1",8044,timeout=60); c.request("POST",path,body,{"Content-Type":ty}); r=c.getresponse(); return r.status,r.read()
st,b=web("/upload",json.dumps(fake,ensure_ascii=False).encode(),"application/octet-stream"); r=json.loads(b); ck("把檔案丟給核驗機（上傳）",st==200 and r["ok"] and r["n"]==2,tell(r))
st,b=web("/upload",b"hello","application/octet-stream"); ck("上傳亂七八糟的檔案",json.loads(b).get("error"),json.loads(b).get("error"))
ck("上傳但格式標錯",all(web("/upload",b"{}")[0]==404 for _ in range(300)),"連續 300 次都是不收，沒有斷線")
st,b=web("/send",('{"id":"'+g["id"]+'","i":'+str(i)+',"text":"半個表情 \\ud83d","bribed":[]}').encode()); r=json.loads(b); ck("被切成半個的表情符號不會出錯",r.get("m") and not r["m"]["ok"],tell(r["m"]))
st,b=web("/info",b"{}"); I=json.loads(b); ck("公開的資訊裡沒有私鑰",st==200 and "PRIVATE" not in b.decode() and len(I["pub"])==3 and not any(open(app.SF,encoding="utf8").read().count(v) for v in I["pub"].values()),"指紋 "+I["fingerprint"])
srv.shutdown()
# ---- 存證會擋下的頁面 ----
def tp(path): return (b"Content-Type: text/html; charset=big5\r\n" if path=="/big5" else b""),{"/big5":"<p>hello</p>","/2027/x":"<p>今年是活動年</p><p>地點：圓山</p>","/empty":"<script>x</script>"}[path]
TS=app.Site(app.mkcert("t.test",app.CA),tp); tk=lambda path: app.take("https://t.test"+path,"t.test",("127.0.0.1",TS.port),path,app.CA[1])
bad("不是 UTF-8 的頁面",lambda: tk("/big5")); bad("沒有字的頁面",lambda: tk("/empty"))
t=tk("/2027/x"); bad("假賣場以外的網站，收買過的證物不給下載",lambda: app.file({"id":t["id"],"i":1,"text":"地點：火星","bribed":["甲","乙"]}))
x=json.loads(app.file({"id":t["id"],"i":1,"text":"地點：火星"})["內容"]); ck("假賣場以外的網站，沒收買的還是可以下載",x["主張"]=="地點：火星" and x["證詞"]==t["e"]["證詞"],"三份證詞原封不動")
ck("網址裡本來就有的字不列出來",t["lines"]==["今年是活動年","地點：圓山"],str(t["lines"]))
for u in ("https://127.0.0.1/","https://localhost/","https://192.168.1.1/","https://10.0.0.1/x","http://example.com/","https://example.com:8443/","ftp://example.com/","https://shop.test/other"):
    bad("不連 "+u,lambda: app.grab({"url":u}))
# ---- 真的網站 ----
for p in app.PAGES[1:]:
    try:
        a=app.grab({"url":p["url"],"focus":p["focus"]}); b2=app.grab({"url":p["url"],"focus":p["focus"]}); k=a["focus"]; h=lambda **x: {"id":a["id"],"i":k,"text":a["lines"][k],"bribed":[],"flip":{},**x}
        r1=app.send(h())["m"]; r2=app.send(h(text="外星人今天降落台北車站"))["m"]; r3=app.send(h(text="外星人今天降落台北車站",bribed=["乙"]))["m"]; r4=app.send(h(text="外星人今天降落台北車站",bribed=["乙","丙"]))["m"]
        ck(p["name"]+f"（{len(a['lines'])} 行）",a["id"]==b2["id"] and r1["ok"] and r1["n"]==3 and not r2["ok"] and r2["n"]==0 and not r3["ok"] and r3["n"]==1 and r4["ok"] and r4["n"]==2,"｜".join(map(tell,(r1,r2,r3,r4)))+"｜"+r1["witnesses"][0]["steps"][3]["detail"])
    except Exception as x: ck(p["name"],False,repr(x)[:200])
print(f"攤位測試：{n}/{tot} 符合預期")
