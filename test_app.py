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
print(f"攤位測試：{n}/19 符合預期")
