"""攤位程式測試：不開瀏覽器，直接呼叫後端。"""
import app
T=[t for _,t in app.CHAT]; n=0
def go(lines,bribed=(),want=False,name=""):
    global n
    r=app.check({"lines":lines,"bribed":list(bribed)}); good=r["ok"]==want; n+=good; print(("  對 " if good else "  錯！！ ")+name,"→","通過" if r["ok"] else "擋下",f"{r['n']}/3")
go(T,want=True,name="原樣")
go([T[0],"有，保固五年。"]+T[2:],name="改一句")
go([T[0],""]+T[2:],name="把老闆的一句刪光"); go(T[:4]+[""],name="把最後一句刪光"); go(T[:4],name="少交一句")
go([T[0]+T[1],""]+T[2:],name="把老闆的話搬進「你」的泡泡"); go([T[0],T[1]+T[2],""]+T[3:],name="把「你」的話搬進老闆的泡泡")
go([T[0],"有，保固五年。"]+T[2:],"甲",name="改一句＋收買一個"); go([T[0],"有，保固五年。"]+T[2:],"甲乙",want=True,name="改一句＋收買兩個（極限）")
go([T[0],""]+T[2:],"甲",name="刪光一句＋收買一個"); go(["x"*500]+T[1:],name="塞 500 個字")
for u in ("https://127.0.0.1/","https://localhost/","https://192.168.1.1/","https://10.0.0.1/x","http://example.com/","https://example.com:8443/","ftp://example.com/"):
    try: app.real({"url":u,"quote":"x"}); print("  錯！！ 連了",u)
    except app.Bad as x: n+=1; print("  對 不連",u,"→",x)
app.later({}); r=app.check({"lines":[t for _,t in app.now],"bribed":[]}); n+=not r["ok"] and r["changed"]==[3]; print("  老闆偷改後拿現在的頁面核對 → 擋下，指出第",r["changed"],"句")
# ---- 主畫面：真的網站 ----
def jd(name,edits,bribed="",want=False,idx=None):
    global n
    r=app.judge({"id":cur["id"],"edits":edits,"bribed":list(bribed)}); good=r["ok"]==want and (idx is None or r["changed"]==idx); n+=good; print(("  對 " if good else "  錯！！ ")+name,"→","通過" if r["ok"] else "擋下",f"{r['n']}/3",[v["who"]+("✓" if v["ok"] else "✗") for v in r["votes"]])
cur=app.take("https://shop.test/chat/7","shop.test",("127.0.0.1",app.SHOP.port),"/chat/7",app.CA[1]); L=cur["lines"]; k=L.index("老闆：有，保固一年。"); NEW="老闆：有，保固五年。"
print("自己的測試站當成真網站：",len(L),"行")
jd("測試站 原樣",{},want=True,idx=[]); jd("測試站 改一句",{k:NEW},idx=[k]); jd("測試站 改一句＋收買一個",{k:NEW},"甲"); jd("測試站 改一句＋收買兩個（極限）",{k:NEW},"甲乙",want=True)
jd("測試站 只留半句（沒收買）",{k:"老闆：有，保固"},idx=[k]); jd("測試站 把別行的字抄過來（沒收買）",{k:L[k+2]},idx=[k]); jd("測試站 兩行對調（沒收買）",{k:L[k+2],k+2:L[k]},idx=[k,k+2])
jd("測試站 改兩句＋收買兩個",{k:NEW,k+2:"老闆：運費我出。"},"乙丙",want=True); jd("測試站 改兩句、收買一個",{k:NEW,k+2:"老闆：運費我出。"},"丙")
jd("測試站 三個都收買",{k:NEW},"甲乙丙",want=True); jd("測試站 整句刪掉（沒收買）",{k:""},idx=[k])
def tp(path): return b"Content-Type: text/html; charset=big5\r\n" if path=="/big5" else b"",{"/far":"".join(f"<p>第{i}段</p>" for i in range(1,451))+"<p>退貨不退錢</p>","/long":"<p>可以退貨</p><p>"+"長"*201+"</p><p>不可以退貨</p>","/num":"<p>展期：1 15 日</p><p>地點：圓山</p>","/2027/x":"<p>今年是活動年</p><p>地點：圓山</p>","/big5":"<p>hello</p>"}[path]
TS=app.Site(app.mkcert("t.test",app.CA),tp); tk=lambda path: app.take("https://t.test"+path,"t.test",("127.0.0.1",TS.port),path,app.CA[1])
cur=tk("/far"); jd("最後一行換成後面沒列出來的字（沒收買）",{399:"退貨不退錢"},idx=[399]); jd("最後一行換成後面沒列出來的字＋收買兩個",{399:"退貨不退錢"},"甲乙",want=True)
cur=tk("/num"); jd("只搬動數字中間的空白（沒收買）",{0:"展期：11 5 日"},idx=[0])
cur=tk("/2027/x"); r=app.judge({"id":cur["id"],"edits":{0:"2027"},"bribed":["甲","乙"]}); g=not r["ok"] and "網址" in (r["votes"][0]["why"] or ""); n+=g; print("  對 " if g else "  錯！！ ","改成網址裡有的字 → 說得出原因：",r["votes"][0]["why"])
try: tk("/big5"); print("  錯！！ 收了 Big5")
except app.Bad as x: n+=1; print("  對 不是 UTF-8 的頁面 →",x)
a1,a2=tk("/num"),tk("/far"); cur=a1; jd("另一個分頁存了別頁，這一份還能核對",{},want=True)
import http.client,threading,json
srv=app.serve(8044); threading.Thread(target=srv.serve_forever,daemon=True).start(); c=http.client.HTTPConnection("127.0.0.1",8044); c.request("POST","/judge",('{"id":"'+a1["id"]+'","edits":{"0":"半個表情 \\ud83d"},"bribed":["甲","乙"]}').encode(),{"Content-Type":"application/json"}); r=json.loads(c.getresponse().read()); n+=r.get("ok") is True; print("  對 " if r.get("ok") else "  錯！！ ","被切成半個的表情符號不會出錯 →",r.get("error") or "通過"); srv.shutdown()
try: app.judge({"id":"舊的","edits":{}}); print("  錯！！ 收了過期的存證")
except app.Bad as x: n+=1; print("  對 過期的存證不收 →",x)
for u in ("https://127.0.0.1/","https://192.168.1.1/","http://example.com/"):
    try: app.grab({"url":u}); print("  錯！！ 連了",u)
    except app.Bad as x: n+=1; print("  對 主畫面不連",u,"→",x)
import time
for name,LL in (("二十萬行一模一樣的字",[["一樣的字"]*200000]*3),("二十萬行都不一樣",[[f"第{i}行" for i in range(200000)],[f"第{i}行" for i in range(200000,0,-1)],[f"第{i}行" for i in range(200000)]]),("兩種字交錯二十萬行",[["甲甲","乙乙"]*100000,["乙乙","甲甲"]*100000,["甲甲","乙乙"]*100000])):
    t0=time.time(); k2=len(app.common(LL)[0]); dt=time.time()-t0; n+=dt<5; print(("  對 " if dt<5 else "  錯！！ ")+f"刁鑽頁面 {name} → {dt:.2f} 秒，列出 {k2} 行")
for p in app.PAGES:   # 四個預設頁：真的連出去，改掉重點那一句，再收買
    try:
        t0=time.time(); g=app.grab({"url":p["url"],"focus":p["focus"]}); cur=app.RS[g["id"]]; f=g["focus"]; old=g["lines"][f]; new=old[:len(old)//2]+"（這句是我改的）"+old[len(old)//2:]
        print(f"{p['name']} {g['host']}：{len(g['lines'])} 行，{time.time()-t0:.1f} 秒，重點句＝{old[:40]}")
        jd(p["name"]+" 原樣",{},want=True); jd(p["name"]+" 改重點句",{f:new},idx=[f]); jd(p["name"]+" 只留半句（沒收買）",{f:old[:len(old)//2]},idx=[f]); jd(p["name"]+" 把別行的字抄過來（沒收買）",{f:g["lines"][f+3]},idx=[f]); jd(p["name"]+" 改＋收買一個",{f:new},"乙"); jd(p["name"]+" 改＋收買兩個",{f:new},"甲丙",want=True)
    except Exception as x: print("  錯！！",p["name"],repr(x)[:200])
# ---- 帶走證物：用另一個程式核對 ----
import subprocess,sys,tempfile,os
g=app.grab({"url":app.PAGES[2]["url"],"focus":app.PAGES[2]["focus"]}); ev=app.evidence({"id":g["id"]}); E=ev["證物"]; FP=" ".join(ev["指紋"][x] for x in "甲乙丙"); td=tempfile.mkdtemp(); s=g["lines"][g["focus"]]; fake=s.replace("2027","2028"); cp=lambda: json.loads(json.dumps(E)); J=[]
def vf(name,e,args,want,has="",no=""): J.append((name,e,args,want,has,no))
ws=app.RS[g["id"]]["ws"]; lie=lambda d,w: app.bribe(d,w,page=("<p>"+fake+"</p>").encode()); hx=lambda w: w.pub.public_bytes(app.serialization.Encoding.Raw,app.serialization.PublicFormat.Raw).hex()
vf("真的那句",E,[s,FP],0,"成立"); vf("真的那句，沒給指紋",E,[s],3,"還沒確認"); vf("真的那句，指紋抄錯",E,[s,"0000"+FP[4:]],1,"不一樣"); vf("改過的那句",E,[fake,FP],1)
X=cp(); X["證詞"]=[{**d,"p":{**d["p"],"t":d["p"]["t"]-86400}} for d in X["證詞"]]; vf("改過時間",X,[s,FP],1)
X=cp(); X["證詞"][0]=lie(X["證詞"][0],ws[0]); vf("收買甲，查假句",X,[fake,FP],1,s,"最接近的是："+fake); vf("收買甲，只列內容",X,[],3,s,fake)
O=[app.Witness(x) for x in "甲乙丙"]; X=cp(); X["證詞"]=[lie(d,o) for d,o in zip(X["證詞"],O)]; X["見證人公鑰"]={o.name:hx(o) for o in O}; vf("自己做三個見證人",X,[fake,FP],1,"不一樣"); vf("自己做三個見證人，沒給指紋",X,[fake],3,"還沒確認")
X=cp(); X["證詞"]+=[{**lie(X["證詞"][k],O[k]),"who":x} for k,x in ((0,"丁"),(1,"戊"))]; X["見證人公鑰"].update(丁=hx(O[0]),戊=hx(O[1])); vf("真的三個再多塞兩個",X,[fake,FP],2)
X=cp(); X["見證人公鑰"]["乙"]=X["見證人公鑰"]["甲"]; vf("同一把鑰匙掛兩個名字",X,[fake,FP],2); X=cp(); X["見證人公鑰"]["甲\n\x1b[8m"]=X["見證人公鑰"].pop("甲"); vf("名字裡夾控制碼",X,[s,FP],2)
vf("格式亂寫",{"見證人公鑰":E["見證人公鑰"],"證詞":[1,2]},[s,FP],2); vf("不是證物的檔案",{"a":1},[s],2)
P=[]
for k,(name,e,args,want,has,no) in enumerate(J):   # 一起跑，比較快
    fn=os.path.join(td,f"{k}.json"); json.dump(e,open(fn,"w",encoding="utf8"),ensure_ascii=False); P.append(subprocess.Popen([sys.executable,"verify.py",fn,*args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf8",env={**os.environ,"PYTHONUTF8":"1"}))
for (name,e,args,want,has,no),p in zip(J,P):
    o=p.communicate(timeout=60)[0]; good=p.returncode==want and has in o and not (no and no in o) and "Traceback" not in o; n+=good; print(("  對 " if good else "  錯！！ ")+"證物檔 "+name,"→",o.strip().splitlines()[-1][:80] if good else (p.returncode,o[-400:]))
import shutil; shutil.rmtree(td,ignore_errors=True)
print(f"攤位測試：{n}/82 符合預期")
