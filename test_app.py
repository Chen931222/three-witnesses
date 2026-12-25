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
    r=app.judge({"id":app.RS["id"],"edits":edits,"bribed":list(bribed)}); good=r["ok"]==want and (idx is None or r["changed"]==idx); n+=good; print(("  對 " if good else "  錯！！ ")+name,"→","通過" if r["ok"] else "擋下",f"{r['n']}/3",[v["who"]+("✓" if v["ok"] else "✗") for v in r["votes"]])
app.take("https://shop.test/chat/7","shop.test",("127.0.0.1",app.SHOP.port),"/chat/7",app.CA[1]); L=app.RS["lines"]; k=L.index("老闆：有，保固一年。"); NEW="老闆：有，保固五年。"
print("自己的測試站當成真網站：",len(L),"行")
jd("測試站 原樣",{},want=True,idx=[]); jd("測試站 改一句",{k:NEW},idx=[k]); jd("測試站 改一句＋收買一個",{k:NEW},"甲"); jd("測試站 改一句＋收買兩個（極限）",{k:NEW},"甲乙",want=True)
jd("測試站 只留半句（沒收買）",{k:"老闆：有，保固"},idx=[k]); jd("測試站 把別行的字抄過來（沒收買）",{k:L[k+2]},idx=[k]); jd("測試站 兩行對調（沒收買）",{k:L[k+2],k+2:L[k]},idx=[k,k+2])
jd("測試站 改兩句＋收買兩個",{k:NEW,k+2:"老闆：運費我出。"},"乙丙",want=True); jd("測試站 改兩句、收買一個",{k:NEW,k+2:"老闆：運費我出。"},"丙")
try: app.judge({"id":"舊的","edits":{}}); print("  錯！！ 收了過期的存證")
except app.Bad as x: n+=1; print("  對 過期的存證不收 →",x)
for u in ("https://127.0.0.1/","https://192.168.1.1/","http://example.com/"):
    try: app.grab({"url":u}); print("  錯！！ 連了",u)
    except app.Bad as x: n+=1; print("  對 主畫面不連",u,"→",x)
import time
for name,LL in (("二十萬行一模一樣的字",[["一樣的字"]*200000]*3),("二十萬行都不一樣",[[f"第{i}行" for i in range(200000)],[f"第{i}行" for i in range(200000,0,-1)],[f"第{i}行" for i in range(200000)]]),("兩種字交錯二十萬行",[["甲甲","乙乙"]*100000,["乙乙","甲甲"]*100000,["甲甲","乙乙"]*100000])):
    t0=time.time(); k2=len(app.common(LL)); dt=time.time()-t0; n+=dt<5; print(("  對 " if dt<5 else "  錯！！ ")+f"刁鑽頁面 {name} → {dt:.2f} 秒，列出 {k2} 行")
for p in app.PAGES:   # 四個預設頁：真的連出去，改掉重點那一句，再收買
    try:
        t0=time.time(); g=app.grab({"url":p["url"],"focus":p["focus"]}); f=g["focus"]; old=g["lines"][f]; new=old[:len(old)//2]+"（這句是我改的）"+old[len(old)//2:]
        print(f"{p['name']} {g['host']}：{len(g['lines'])} 行，{time.time()-t0:.1f} 秒，重點句＝{old[:40]}")
        jd(p["name"]+" 原樣",{},want=True); jd(p["name"]+" 改重點句",{f:new},idx=[f]); jd(p["name"]+" 只留半句（沒收買）",{f:old[:len(old)//2]},idx=[f]); jd(p["name"]+" 把別行的字抄過來（沒收買）",{f:g["lines"][f+3]},idx=[f]); jd(p["name"]+" 改＋收買一個",{f:new},"乙"); jd(p["name"]+" 改＋收買兩個",{f:new},"甲丙",want=True)
    except Exception as x: print("  錯！！",p["name"],repr(x)[:200])
print(f"攤位測試：{n}/59 符合預期")
