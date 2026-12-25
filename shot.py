"""跑真的攤位程式，照劇本點，截圖給文件用。"""
import app,subprocess,threading,tempfile,shutil,sys
base=app.index(); W='const w=ms=>new Promise(r=>setTimeout(r,ms));const go=()=>document.getElementById("go").click();const P=(i,t)=>{const b=document.querySelectorAll(".b")[i];b.textContent=t;b.dispatchEvent(new Event("input"))};const br=i=>document.querySelectorAll(".s button")[i].click();'
SC={"0_開始":"","1_被抓到":'P(1,"有，保固五年。");go();',"2_收買一個":'P(1,"有，保固五年。");br(0);go();',"3_收買兩個":'P(1,"有，保固五年。");br(0);br(1);go();',"4_是真的":'go();',"5_老闆偷改":'document.getElementById("later").click();await w(500);go();'}
srv=app.serve(8043); threading.Thread(target=srv.serve_forever,daemon=True).start(); E=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
import os; os.makedirs("圖",exist_ok=True)
for n,js in SC.items():
    app.reset({}); app.index=lambda js=js: base+("<style>*{animation:none!important}</style><script>(async()=>{"+W+"await w(500);"+js+"})()</script>").encode()
    d=tempfile.mkdtemp(); subprocess.run([E,"--headless=new","--disable-gpu","--no-first-run","--hide-scrollbars","--force-device-scale-factor=2","--window-size=1280,756","--virtual-time-budget=6000","--user-data-dir="+d,"--screenshot="+os.path.abspath(f"圖/{n}.png"),"http://127.0.0.1:8043/"],capture_output=True,timeout=40,creationflags=0x08000000); shutil.rmtree(d,ignore_errors=True); print(n,os.path.exists(f"圖/{n}.png"))
