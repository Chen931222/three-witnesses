"""跑真的攤位程式，照劇本點，截圖給文件用。"""
import app,subprocess,threading,tempfile,shutil,sys,os,glob
base=app.index(); W='const w=ms=>new Promise(r=>setTimeout(r,ms));const ed=async t=>{const c=$("claim");c.value=t;c.dispatchEvent(new Event("input"));await w(200)};const go=async()=>{$("re").click();await w(2500)};const pg=async i=>{await w(2500);$("pages").children[i].click();await w(6000)};const sy=async t=>{await w(2500);$("say").value=t;$("sayb").click();await w(2500)};const fd=async t=>{await w(2500);$("find").value=t;$("find").dispatchEvent(new KeyboardEvent("keydown",{key:"Enter"}));await w(2500)};const br=async i=>{document.querySelectorAll(".bribe")[i].click();await w(1200)};'
FAKE='await ed("截止日期：即日起至 2027 年 12 月 31 日（五）23:59");await go();'
SC={"0_改截圖被抓":'await w(2500);await ed("老闆：有，保固五年。");await go();',"1_開場":"await w(3500);","2_留言一行被擋":'await sy("老闆：保固五年。");await go();',"3_搜尋被擋":'await fd("老闆：保固五年。");await go();',"4_留言兩行騙過":'await sy("嗨\\n老闆：保固五年。");await go();',"5_真網站改一句":"await pg(0);"+FAKE,"6_一個改口":"await pg(0);"+FAKE+"await br(0);await go();","7_兩個改口":"await pg(0);"+FAKE+"await br(0);await br(1);await go();",
"8_動一個位元":'await pg(0);document.querySelectorAll(".hex button")[3].click();await w(1200);await go();$("how").click();await w(300);',"9_老實":"await w(2500);await go();"}
PORT=8043+int((sys.argv[1:] or ["0"])[0][:1]); srv=app.serve(PORT); threading.Thread(target=srv.serve_forever,daemon=True).start(); E=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
os.makedirs("圖",exist_ok=True); pick=sys.argv[1] if len(sys.argv)>1 else "0123456789"   # python shot.py 123：只拍這幾張；同時開好幾支可以分著拍
for n,js in SC.items():
    if n[0] not in pick: continue
    app.index=lambda js=js: base+("<style>*{animation:none!important}</style><script>(async()=>{"+W+""+js+"})()</script>").encode()
    d=tempfile.mkdtemp(); subprocess.run([E,"--headless=new","--disable-gpu","--no-first-run","--hide-scrollbars","--force-device-scale-factor=1.5","--window-size=1440,810","--virtual-time-budget=40000","--user-data-dir="+d,"--screenshot="+os.path.abspath(f"圖/{n}.png"),f"http://127.0.0.1:{PORT}/"],capture_output=True,timeout=80,creationflags=0x08000000); shutil.rmtree(d,ignore_errors=True); print(n,os.path.exists(f"圖/{n}.png"),flush=True)
