"""跑真的攤位程式，照劇本點，截圖給文件用。"""
import app,subprocess,threading,tempfile,shutil,sys
base=app.index(); W='const w=ms=>new Promise(r=>setTimeout(r,ms));const $=i=>document.getElementById(i);const go=async()=>{$("go").click();await w(1500)};const pick=async i=>{await w(3000);$("chips").children[i].click();await w(3000)};const E=t=>{const h=document.querySelector(".ln.hint");h.textContent=t;h.dispatchEvent(new Event("input"))};const br=async i=>{document.querySelectorAll(".s button")[i].click();await w(1500)};'
FAKE='E("截止日期：即日起至 2027 年 12 月 31 日（五）23:59");await go();'
SC={"0_開始":"await pick(2);","1_被抓到":"await pick(2);"+FAKE,"2_收買一個":"await pick(2);"+FAKE+"await br(0);","3_收買兩個":"await pick(2);"+FAKE+"await br(0);await br(1);","4_是真的":"await pick(2);await go();","5_老闆偷改":'await w(3000);$("tc").click();await w(1000);$("later").click();await w(800);await go();',"6_新聞":'await w(3000);E("即時外星人今天降落台北車站");await go();'}
srv=app.serve(8043); threading.Thread(target=srv.serve_forever,daemon=True).start(); E=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
import os; os.makedirs("圖",exist_ok=True)
for n,js in SC.items():
    app.reset({}); app.index=lambda js=js: base+("<style>*{animation:none!important}</style><script>(async()=>{"+W+""+js+"})()</script>").encode()
    d=tempfile.mkdtemp(); subprocess.run([E,"--headless=new","--disable-gpu","--no-first-run","--hide-scrollbars","--force-device-scale-factor=2","--window-size=1280,756","--virtual-time-budget=30000","--user-data-dir="+d,"--screenshot="+os.path.abspath(f"圖/{n}.png"),"http://127.0.0.1:8043/"],capture_output=True,timeout=40,creationflags=0x08000000); shutil.rmtree(d,ignore_errors=True); print(n,os.path.exists(f"圖/{n}.png"))
