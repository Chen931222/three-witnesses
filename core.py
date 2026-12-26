"""截圖是你 P 的 — 核心。
見證人自己連到網站，站在使用者和網站中間，只看得到加密過的資料，原封不動記下來、蓋時間、簽名。
事後使用者只交出「網站→我」那一半的鑰匙，任何人都能自己解開核對。三個見證人裡兩個對得上才算。"""
import urllib.parse,shutil,socket,ssl,threading,json,hashlib,hmac,time,os,datetime,copy,struct,re,html,tempfile,difflib,ipaddress
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec,ed25519,padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM,ChaCha20Poly1305
PEM=serialization.Encoding.PEM
class Bad(Exception): pass

# ---------- 展場用的假憑證機構與網站 ----------
def mkcert(cn,issuer=None,ca=False,days=(-1,365)):
    now=datetime.datetime.now(datetime.timezone.utc); k=ec.generate_private_key(ec.SECP256R1()); n=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,cn)])
    b=(x509.CertificateBuilder().subject_name(n).issuer_name(issuer[1].subject if issuer else n).public_key(k.public_key()).serial_number(x509.random_serial_number())
       .not_valid_before(now+datetime.timedelta(days[0])).not_valid_after(now+datetime.timedelta(days[1])).add_extension(x509.BasicConstraints(ca,None),True))
    if not ca: b=b.add_extension(x509.SubjectAlternativeName([x509.DNSName(cn)]),False)
    return k,b.sign(issuer[0] if issuer else k,hashes.SHA256())
def pem(kc): return kc[1].public_bytes(PEM)+kc[0].private_bytes(PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())
class Site:
    """一個普通的 HTTPS 網站。它完全不知道有見證這回事。"""
    def __init__(s,kc,page):
        s.page=page; s.sock=socket.create_server(("127.0.0.1",0)); s.port=s.sock.getsockname()[1]; s.ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); s.ctx.minimum_version=ssl.TLSVersion.TLSv1_3
        f=tempfile.NamedTemporaryFile(delete=False,suffix=".pem"); f.write(pem(kc)); f.close(); s.ctx.load_cert_chain(f.name); os.remove(f.name)
        threading.Thread(target=s.run,daemon=True).start()
    def run(s):
        while True:
            c,_=s.sock.accept(); threading.Thread(target=s.one,args=(c,),daemon=True).start()
    def one(s,c):
        try:
            t=s.ctx.wrap_socket(c,server_side=True); path=t.recv(65536).decode().split()[1]; extra,body=s.page(path); body=body.encode()
            t.sendall(b"HTTP/1.1 200 OK\r\n"+(b"" if b"Content-Type" in extra else b"Content-Type: text/html; charset=utf-8\r\n")+extra+b"Connection: close\r\nContent-Length: %d\r\n\r\n"%len(body)+body); t.unwrap(); t.close()
        except Exception: pass

# ---------- 見證人 ----------
class Witness:
    def __init__(s,name,route=None,key=None): s.name=name; s.route=route or {}; s.key=key or ed25519.Ed25519PrivateKey.generate(); s.pub=s.key.public_key()
    def sign(s,p): return s.key.sign(json.dumps(p,sort_keys=True).encode()).hex()
    def session(s,host):
        up=socket.create_connection(s.route.get(host,(host,443)),timeout=10); l=socket.create_server(("127.0.0.1",0)); rec={"c":bytearray(),"s":bytearray()}; done=threading.Event(); out={}
        def pump(a,b,k):
            try:
                while True:
                    d=a.recv(65536)
                    if not d: break
                    if len(rec[k])>4_000_000: break   # 太大的頁面不收
                    rec[k]+=d; b.sendall(d)
            except OSError: pass
            try: b.shutdown(socket.SHUT_WR)
            except OSError: pass
        def go():
            c,_=l.accept(); t=[threading.Thread(target=pump,args=x,daemon=True) for x in ((c,up,"c"),(up,c,"s"))]; [x.start() for x in t]; t[1].join(15); c.close(); up.close(); l.close()
            p={"host":host,"t":int(time.time()),"c":bytes(rec["c"]).hex(),"s":bytes(rec["s"]).hex()}; out.update(p=p,sig=s.sign(p)); done.set()
        threading.Thread(target=go,daemon=True).start(); return l.getsockname()[1],done,out

REQ={"user-agent":"Mozilla/5.0","accept":"text/html","accept-encoding":"identity","connection":"close"}   # 存證程式固定送的標頭
def fetch(w,host,path,ca=None,cookie=None,hosthdr=None,_extra=""):
    """使用者透過一個見證人開一次網頁，回傳一份證詞。（_extra 只給測試用）"""
    name=r"[A-Za-z0-9.-]{1,253}"
    if not re.fullmatch(r"/[!-~]{0,2000}",path) or path.startswith("//") or not re.fullmatch(name,host) or not re.fullmatch(name,hosthdr or host) or re.search(r"[\r\n]",cookie or ""): raise Bad("網址裡有不能用的字")
    port,done,out=w.session(host); td=tempfile.mkdtemp(); kl=os.path.join(td,"k"); t=ctx=None; K={}   # mkdtemp 的資料夾只有自己讀得到
    try:
        ctx=ssl.create_default_context()
        if ca: ctx.load_verify_locations(cadata=ca)
        ctx.minimum_version=ssl.TLSVersion.TLSv1_3; ctx.keylog_filename=kl
        t=ctx.wrap_socket(socket.create_connection(("127.0.0.1",port),timeout=15),server_hostname=host)
        t.sendall((f"GET {path} HTTP/1.1\r\nHost: {hosthdr or host}\r\n"+(f"Cookie: {cookie}\r\n" if cookie else "")+_extra+"User-Agent: Mozilla/5.0\r\nAccept: text/html\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n").encode())
        try:
            while t.recv(65536): pass
        except OSError: pass
        t.close(); done.wait(16)
        for ln in open(kl):
            a=ln.split()
            # 有登入時，「我→網站」那一半的鑰匙絕對不交；沒登入才交，讓核對的人看得到是哪個網址
            if len(a)==3 and a[0] in ("SERVER_HANDSHAKE_TRAFFIC_SECRET","SERVER_TRAFFIC_SECRET_0","CLIENT_HANDSHAKE_TRAFFIC_SECRET")+(() if cookie else ("CLIENT_TRAFFIC_SECRET_0",)): K[a[0]]=a[2]
    finally:
        t=ctx=None; import gc; gc.collect(); shutil.rmtree(td,ignore_errors=True)   # 不管成功失敗，鑰匙檔都要刪掉
    return {"who":w.name,"p":out["p"],"sig":out["sig"],"keys":K}

# ---------- 核對 ----------
def xp(sec,lab,n,h):
    l=b"tls13 "+lab; info=struct.pack(">H",n)+bytes([len(l)])+l+b"\0"; o=b"";t=b"";i=1
    while len(o)<n: t=hmac.new(sec,t+info+bytes([i]),h).digest(); o+=t; i+=1
    return o[:n]
def records(b):
    i=0
    while i<len(b):
        if i+5>len(b): raise Bad("加密資料被截斷")
        n=struct.unpack(">H",b[i+3:i+5])[0]
        if i+5+n>len(b): raise Bad("加密資料被截斷")
        yield b[i],b[i:i+5],b[i+5:i+5+n]; i+=5+n
def msgs(b):
    i=0;o=[]
    while i+4<=len(b):
        n=int.from_bytes(b[i+1:i+4],"big")
        if i+4+n>len(b): break   # 還沒收完的訊息不算
        o.append((b[i],b[i:i+4+n])); i+=4+n
    return o
SUITES={b"\x13\x01":(AESGCM,16,"sha256"),b"\x13\x02":(AESGCM,32,"sha384"),b"\x13\x03":(ChaCha20Poly1305,32,"sha256")}
def suite(p):
    sh=[d for t,_,d in records(bytes.fromhex(p["s"])) if t==22][0]; return sh,SUITES[sh[39+sh[38]:41+sh[38]]]
def opener(sec,S): A,kl,h=S; s=bytes.fromhex(sec); return A(xp(s,b"key",kl,h)),int.from_bytes(xp(s,b"iv",12,h),"big")
BIG=1_000_000
def dechunk(r):
    o=[];i=0
    while True:
        j=r.find(b"\r\n",i); m=re.fullmatch(rb"([0-9A-Fa-f]{1,8})(;[^\r\n]*)?",r[i:j]) if j>=0 else None
        if not m: raise Bad("頁面不完整")
        n=int(m[1],16); i=j+2
        if n==0:
            if r[i:]!=b"\r\n": raise Bad("頁面後面多接了東西")
            return b"".join(o)
        if i+n+2>len(r) or r[i+n:i+n+2]!=b"\r\n": raise Bad("頁面不完整")
        o.append(r[i:i+n]); i+=n+2
NAMES={b"\x13\x01":"TLS_AES_128_GCM_SHA256",b"\x13\x02":"TLS_AES_256_GCM_SHA384",b"\x13\x03":"TLS_CHACHA20_POLY1305_SHA256"}
SIGN={b"\x04\x03":"ECDSA P-256",b"\x05\x03":"ECDSA P-384",b"\x08\x04":"RSA-PSS SHA-256",b"\x08\x05":"RSA-PSS SHA-384",b"\x08\x06":"RSA-PSS SHA-512"}
def unlock(d,pub,ca=None,info=None):
    """核對一份證詞。過了就回傳網站當時送出的完整回應。ca=None 用這台電腦信任的憑證機構。
    info（dict）會記下每一步查到什麼：info["done"]=[(步驟,查到的東西)…]；出錯時 info["at"] 是壞在哪一步。"""
    I={} if info is None else info; done=I.setdefault("done",[]); p=d["p"]; K=d["keys"]
    I["at"]="見證人簽名"
    try: pub.verify(bytes.fromhex(d["sig"]),json.dumps(p,sort_keys=True).encode())
    except Exception: raise Bad("見證人的簽名對不上，證詞被動過")
    if type(p.get("t")) is not int: raise Bad("證物格式壞掉了")
    done.append(("見證人簽名","Ed25519，簽名 "+str(d["sig"])[:12]+"…"))
    T=datetime.datetime.fromtimestamp(p["t"],datetime.timezone.utc)   # 憑證有沒有過期，要看存證當時
    I["at"]="解開握手"
    ch=msgs(b"".join(x for t,_,x in records(bytes.fromhex(p["c"])) if t==22))[0][1]; sh,S=suite(p); h=S[2]; R=[(hd,x) for t,hd,x in records(bytes.fromhex(p["s"])) if t==23]
    def op(k,iv,seq,r):
        try: x=k.decrypt((iv^seq).to_bytes(12,"big"),r[1],r[0]).rstrip(b"\0")
        except Exception: raise Bad("鑰匙解不開這份加密資料")
        if not x: raise Bad("加密資料是空的")
        return x[-1],x[:-1]
    k,iv=opener(K["SERVER_HANDSHAKE_TRAFFIC_SECRET"],S); hs=b""; nh=0
    while not any(t==20 for t,_ in msgs(hs)):   # 握手那一段：一直解到網站的 Finished 為止
        if nh>=len(R): raise Bad("握手不完整")
        ty,x=op(k,iv,nh,R[nh]); nh+=1
        if ty==22: hs+=x
    M=msgs(hs)
    if M[-1][0]!=20 or sum(len(m) for _,m in M)!=len(hs): raise Bad("握手後面多接了東西")
    done.append(("解開握手",NAMES[sh[39+sh[38]:41+sh[38]]]+f"，握手紀錄 {nh} 筆"))
    I["at"]="網站親自簽名"; tr=ch+sh; certs=[]; proved=fin=False; alg=b""
    for t,m in M:
        if t==11:
            j=8+m[4]
            while j<len(m): n=int.from_bytes(m[j:j+3],"big"); certs.append(x509.load_der_x509_certificate(m[j+3:j+3+n])); j+=3+n; j+=2+int.from_bytes(m[j:j+2],"big")
        if t==15:
            alg,sg=m[4:6],m[8:]; txt=b" "*64+b"TLS 1.3, server CertificateVerify\0"+hashlib.new(h,tr).digest()
            try:
                pk=certs[0].public_key()
                if alg==b"\x04\x03": pk.verify(sg,txt,ec.ECDSA(hashes.SHA256()))
                elif alg==b"\x05\x03": pk.verify(sg,txt,ec.ECDSA(hashes.SHA384()))
                else: H={4:hashes.SHA256,5:hashes.SHA384,6:hashes.SHA512}[alg[1]](); pk.verify(sg,txt,padding.PSS(padding.MGF1(H),H.digest_size),H)
                proved=True
            except Exception: raise Bad("對方沒有這個網站的私鑰")
        if t==20:   # 握手的結尾：用握手鑰匙對前面所有訊息算的檢查碼
            fk=xp(bytes.fromhex(K["SERVER_HANDSHAKE_TRAFFIC_SECRET"]),b"finished",hashlib.new(h).digest_size,h)
            if not hmac.compare_digest(m[4:],hmac.new(fk,hashlib.new(h,tr).digest(),h).digest()): raise Bad("握手的結尾對不上")
            fin=True
        tr+=m
    if not proved or not fin: raise Bad("網站沒有證明自己的身分")
    done.append(("網站親自簽名",SIGN.get(alg,"0x"+alg.hex())+"，握手結尾（Finished）也對得上"))
    I["at"]="網站憑證"
    if ca is not None:
        try: certs[0].verify_directly_issued_by(ca)
        except Exception: raise Bad("這個網站的憑證是假的")
        if not certs[0].not_valid_before_utc<=T<=certs[0].not_valid_after_utc: raise Bad("憑證在存證當時不在有效期內")
        if p["host"] not in certs[0].extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName): raise Bad("憑證是別的網站的")
    else:
        from cryptography.x509.verification import PolicyBuilder,Store
        import warnings; rs=[]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for c in ssl.create_default_context().get_ca_certs(binary_form=True):
                try: rs.append(x509.load_der_x509_certificate(c))
                except Exception: pass
        try: PolicyBuilder().time(T).store(Store(rs)).build_server_verifier(x509.DNSName(p["host"])).verify(certs[0],certs[1:])
        except Exception: raise Bad("這個網站的憑證不可信")
    who=certs[0].issuer.get_attributes_for_oid(NameOID.COMMON_NAME) or certs[0].issuer.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)
    done.append(("網站憑證",f"發給 {p['host']}，簽發者 {who[0].value if who else '不明'}，有效到 {certs[0].not_valid_after_utc:%Y-%m-%d}"))
    I["at"]="解開內容"; k,iv=opener(K["SERVER_TRAFFIC_SECRET_0"],S); app=b"";post=b"";first=None
    for seq,r in enumerate(R[nh:]):
        ty,x=op(k,iv,seq,r)
        if ty==23: first=first or r[1]; app+=x
        elif ty==22: post+=x
    PM=msgs(post)
    if any(t!=4 for t,_ in PM) or sum(len(m) for _,m in PM)!=len(post): raise Bad("連線中途換過鑰匙，不收")
    head,_,body=app.partition(b"\r\n\r\n"); low=head.lower(); m=re.search(rb"(?m)^content-length: *(\d+)",low)
    if m and int(m[1])!=len(body): raise Bad("頁面不完整")
    if b"transfer-encoding: chunked" in low: body=dechunk(body)
    if len(body)>BIG: raise Bad("頁面太大")
    st=head.split(b"\r\n")[0].decode("latin1")[:40]
    done.append(("解開內容",f"{len(R)-nh} 筆、{len(app):,} 位元組。密文 {first[:8].hex(' ')}… 解開是「{st}」" if first else "裡面沒有內容"))
    return head.decode("latin1"),body.decode("utf8","replace")
def asked(d):
    """使用者當時要的是哪個網站的哪個網址。沒交出「我→網站」那一半鑰匙就看不到，回傳 None。"""
    K=d["keys"]; X="交出來的要求不是存證程式送的那一種"
    if "CLIENT_TRAFFIC_SECRET_0" not in K: return None
    if "CLIENT_HANDSHAKE_TRAFFIC_SECRET" not in K: raise Bad("少了握手那一把鑰匙")
    _,S=suite(d["p"]); k,iv=opener(K["CLIENT_HANDSHAKE_TRAFFIC_SECRET"],S); hs=b"";out=b"";seq=0;fin=False
    for t,hd,x in records(bytes.fromhex(d["p"]["c"])):
        if t!=23: continue
        try: x=k.decrypt((iv^seq).to_bytes(12,"big"),x,hd).rstrip(b"\0")
        except Exception: raise Bad("鑰匙解不開這份加密資料")
        seq+=1; ty,x=x[-1],x[:-1]
        if not fin:
            if ty!=22: raise Bad(X)
            hs+=x
            if any(m[0]==20 for m in msgs(hs)): fin=True; k,iv=opener(K["CLIENT_TRAFFIC_SECRET_0"],S); seq=0
        elif ty==23: out+=x
        elif ty!=21: raise Bad("連線中途換過鑰匙，不收")   # 21 是關閉連線的通知
    if not fin: raise Bad(X)
    host=str(d["p"]["host"]).lower()
    try: txt=out.decode("ascii")
    except UnicodeDecodeError: raise Bad(X)
    if not txt.endswith("\r\n\r\n") or txt.count("\r\n\r\n")!=1: raise Bad(X)   # 只能有一個要求，後面不能再接東西
    L=txt[:-4].split("\r\n"); m=re.fullmatch(r"GET (/[!-~]{0,2000}) HTTP/1\.1",L[0])
    if not m or m[1].startswith("//") or any("\r" in l or "\n" in l for l in L): raise Bad(X)
    H={}
    for l in L[1:]:
        k,sep,v=l.partition(": ")
        if not sep or not re.fullmatch(r"[A-Za-z-]+",k) or k.lower() in H: raise Bad(X)
        H[k.lower()]=v.lower() if k.lower()=="host" else v
    if {k:v for k,v in H.items() if k!="host"}!=REQ or "host" not in H: raise Bad(X)
    if H["host"]!=host: raise Bad("當時要的是別的網站的頁面")
    return m[1]
def when(t): return time.strftime("%Y-%m-%d %H:%M:%S",time.localtime(t))
_NAME=re.compile(r"[a-zA-Z][^\s/>]*+")
_ATTR=re.compile(r'''(?>[\s/]++|[^\s/>=]++(?:\s*+=\s*+(?>"[^"]*+"|'[^']*+'|[^\s>"'][^\s>]*+|(?=>)))?+)*+>''')   # 引號只在 = 後面才算數
_RAW={n:re.compile("</"+n+r"(?=[\s/>])",re.I) for n in ("script","style","title","textarea","noscript","template")}
_BR=set("address article aside blockquote body button caption center dd details dialog div dl dt fieldset figcaption figure footer form h1 h2 h3 h4 h5 h6 header hr li main menu nav ol optgroup option p pre search section select summary table tbody td tfoot th thead tr ul".split())   # 這些標籤前後都換行，免得兩格的字黏成一句
def visible(h):
    """把網頁變成人看得到的一行一行字。註解和 script、style、title 等裡面的字不算。
    手寫的簡化版，一路往前掃、不回頭；遇到沒關好的註解或標籤，後面全部不算。跟瀏覽器不保證完全一樣。"""
    if len(h)>BIG: raise Bad("頁面太大")
    out=[];i=0; T=lambda s: re.sub(r"[\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]"," ",html.unescape(s))   # 原始碼裡的換行，瀏覽器當成空白；只有標籤才會換行
    while True:
        j=h.find("<",i)
        if j<0: out.append(T(h[i:])); break
        out.append(T(h[i:j])); c=h[j+1:j+2]
        if h.startswith("<!--",j):
            if h.startswith(">",j+4): i=j+5; continue
            if h.startswith("->",j+4): i=j+6; continue
            k=j+4
            while True:
                k=h.find("--",k)
                if k<0 or h.startswith(">",k+2) or h.startswith("!>",k+2): break
                k+=1
            if k<0: break
            i=k+(3 if h.startswith(">",k+2) else 4); continue
        end=c=="/"; n=_NAME.match(h,j+1+end)
        if c in ("!","?") or (end and not n):   # 瀏覽器當成註解的東西
            if h.startswith("</>",j): i=j+3; continue
            k=h.find(">",j+1)
            if k<0: break
            i=k+1; continue
        if not n: out.append("<"); i=j+1; continue   # 後面不是字母的 <，就是普通的字
        m=_ATTR.match(h,n.end())
        if not m: break
        i=m.end(); name=n[0].lower()
        if name in _BR or name=="br": out.append("\n")
        elif not end and name in _RAW:
            e=_RAW[name].search(h,i); m=_ATTR.match(h,e.end()) if e else None
            if not m: break
            i=m.end()
    return [x for x in (re.sub(r"[ \t\u3000]+"," ",l).strip() for l in "".join(out).split("\n")) if x]
norm=lambda s: re.sub(r"(?<![0-9A-Za-z]) | (?![0-9A-Za-z])","",re.sub(r"\s+"," ",s.strip()))   # 空白不算，但英數字中間的要留（「1 15」和「11 5」不一樣）
flat=lambda s: re.sub(r"\s+","",s).casefold()   # 查網址用：空白和大小寫都不管
def stamp(pubs):
    """三個見證人的公鑰合起來算一組指紋（32 碼）。合在一起，就不能一個一個分開去湊。"""
    h=hashlib.sha256("截圖是你P的/見證人".encode()+b"".join(pubs[n].public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw) for n in "甲乙丙")).hexdigest()[:32]; return " ".join(h[k:k+4] for k in range(0,32,4))

def capture(ws,host,path,quote,ca=None,cookie=None,hosthdr=None,_extra=""):
    """存證：同一頁分別透過每個見證人開一次。quote 可以是一句話，也可以是整頁每一行（list）。"""
    out=[None]*len(ws); capem=ca.public_bytes(PEM).decode() if ca is not None else None
    def one(i):
        try: out[i]=fetch(ws[i],host,path,capem,cookie,hosthdr,_extra)
        except Exception: pass
    T=[threading.Thread(target=one,args=(i,)) for i in range(len(ws))]; [t.start() for t in T]; [t.join(25) for t in T]; ok=[d for d in out if d]
    if len(ok)<2: raise Bad("連不上這個網站，或它不支援 TLS 1.3")
    if cookie:   # 匯出前檢查：回應有 Set-Cookie，或頁面裡原樣出現 cookie 的值，就不匯出
        for d in ok:
            head,body=unlock(d,next(w.pub for w in ws if w.name==d["who"]),ca)
            if re.search(r"(?im)^set-cookie:",head) or any(v and len(v)>5 and v in body for v in re.findall(r"=([^;]+)",cookie)): raise Bad("這一頁的回應裡夾帶你的登入資料，交出去別人就能登入你的帳號，所以不匯出")
    return {"格式":"截圖是你P的/2","quote":quote,"證詞":ok}
def grams(s): return {s[k:k+3] for k in range(len(s)-2) if not s[k:k+3].isascii()}|{s[k:k+6] for k in range(len(s)-5) if s[k:k+6].isascii()}
def urltext(path):
    """網址解開後的樣子，給 echo() 查。帶角括號的一律不收，免得用標籤躲檢查。"""
    U=urllib.parse.unquote_plus(urllib.parse.unquote_plus(path)); V=html.unescape(U)
    if any(c in t for c in "<>" for t in (path,U,V)): raise Bad("網址裡帶了角括號，分不出頁面上的字是不是它帶進去的")
    vals=set()
    for kv in re.split(r"[&;#]",path.partition("?")[2]):   # 問號後面每一個值，還有值裡用空白隔開的每一段
        k,sep,v=kv.partition("="); x=html.unescape(urllib.parse.unquote_plus(urllib.parse.unquote_plus(v if sep else k)))
        for t in [x,*x.split()]:
            if flat(t): vals.add(flat(t))
    if len(vals)>60: raise Bad("網址裡的參數太多，分不出頁面上的字是不是它帶進去的")
    F="\n".join(flat(t) for t in (path,U,V)); return F,vals,grams(F)
def echo(q,u):
    """這句話裡有沒有網址自己帶進去的字：整句在網址裡、含有問號後面的某個值，或跟網址有一段一樣（中文三個字、英數六個字）。
    寧可錯擋。網站若把網址裡的字換過寫法（例如簡繁轉換）再印出來，還是查不到。"""
    if not u: return False
    F,vals,G=u; x=flat(q); return (len(x)>=2 and x in F) or any(v in x for v in vals) or not G.isdisjoint(grams(x))
def verify(e,pubs,ca=None,need=2,need_url=True,exact=False,at=None):
    """核對一份證物：要有 need 個見證人在差不多的時間、同一個網址看到這句話。
    quote 是字串：exact=True 要剛好等於頁面上完整的一行；exact=False 只要整句出現在同一行裡（比較鬆，可以斷章取義）。
    quote 是 list：整頁每一行都要一樣。
    need_url=False 才接受看不到網址的證物（登入後的頁面），這種證物比較弱。
    每一票的 steps 記下每一步查到什麼、壞在哪一步；line 是那個見證人的紀錄裡對上的（或最接近的）那一行。"""
    votes=[];seen=set(); q=e.get("quote"); whole=isinstance(q,list); Q=[norm(str(x)) for x in q] if whole else [norm(str(q or ""))]
    for d in e.get("證詞",[]):
        v={"who":str(d.get("who")),"ok":False}; votes.append(v); I={"at":"見證人簽名"}
        try:
            if v["who"] not in pubs: raise Bad("不認識這個見證人")
            if v["who"] in seen: raise Bad("同一個見證人重複作證")
            seen.add(v["who"]); _,body=unlock(d,pubs[v["who"]],ca,I); L=visible(body); N=[norm(l) for l in L]; v["t"]=d["p"]["t"]; v["time"]=when(v["t"]); v["host"]=str(d["p"]["host"]).lower(); v["url"]=None
            I["at"]="當時開的網址"; a=asked(d)
            if a is None:
                if need_url: raise Bad("沒交出網址那一半的鑰匙，分不出這句是不是網址自己帶進去的")
            else:
                v["url"]="https://"+v["host"]+a; I["done"].append(("當時開的網址",urllib.parse.unquote(v["url"])))
                I["at"]="不是網址帶進去的"; u=urltext(a)
                if any(echo(x,u) for x in Q): raise Bad("這句話裡有網址自己帶進去的字，分不出是不是網站說的")
                I["done"].append(("不是網址帶進去的","這句話裡沒有網址上的字"))
            I["at"]="紀錄裡有這一句"
            if whole: hit=bool(Q) and all(Q) and (N==Q if at is None else len(at[v["who"]])==len(Q) and all(i<len(N) and N[i]==x for i,x in zip(at[v["who"]],Q)))   # at：每個見證人那份裡，這幾句各在第幾行
            elif exact: hit=bool(Q[0]) and Q[0] in N
            else: hit=bool(Q[0]) and any(Q[0] in n for n in N)
            part=next((l for l,n in zip(L,N) if Q[0] and Q[0] in n),None) if not whole else None   # 包含這句話的那一行
            if whole: v["line"]=""
            elif hit: v["line"]=next(l for l,n in zip(L,N) if Q[0]==n) if exact else part
            else: v["line"]=part or max(L[:3000],key=lambda l:difflib.SequenceMatcher(None,norm(l),Q[0]).ratio(),default="")
            if hit and exact and not whole: k=N.index(Q[0]); v["around"]=[L[k-1] if k else "",L[k+1] if k+1<len(L) else ""]   # 這一行的前一行和後一行
            if hit: v["ok"]=True; I["done"].append(("紀錄裡有這一句","有，一字不差" if exact or whole else "有"))
            else: v["why"]="只對上那一行的一部分，不算" if part else "這個時候網站送出的不是這句"
        except Bad as x: v["why"]=str(x)
        except Exception: v["why"]="證物格式壞掉了"
        v["steps"]=[{"name":n,"ok":True,"detail":t} for n,t in I.get("done",[])]+([] if v["ok"] else [{"name":I["at"],"ok":False,"detail":v["why"]}])
    # 見證人各自報時間，所以要有 need 個人的時間、網站、網址互相對得上
    oks=sorted((v for v in votes if v["ok"]),key=lambda v:v["t"]); best=[]
    for a in oks:
        g=[v for v in oks if 0<=v["t"]-a["t"]<=300 and v["host"]==a["host"] and v["url"]==a["url"]]
        if len(g)>len(best): best=g
    ok=len(best)>=need
    if ok:
        for v in oks:
            if v not in best: v.update(ok=False,why="時間或網址跟其他見證人對不上"); v["steps"].append({"name":"跟其他見證人對得上","ok":False,"detail":v["why"]})
    # 回報的時間取「倒數第 need 個」：三個人都對得上時是中間那個，一個人亂報也拉不動
    return {"ok":ok,"n":len(best),"votes":votes,"quote":q,"time":when(best[len(best)-need]["t"]) if ok else None,"span":[when(best[0]["t"]),when(best[-1]["t"])] if ok else None,"url":best[0]["url"] if ok else None,"line":next((v["line"] for v in (best if ok else votes) if v.get("line")),None)}

# ---------- 給觀眾用的造假工具 ----------
def bribe(d,w,*swaps,t=None,page=None):
    """被收買的見證人：用使用者的鑰匙把網站的回應解開、改掉、重新加密成一份假的，再幫它簽名。
    swaps 是把某一段換成另一段；page 是整頁直接換成這份內容。"""
    x=copy.deepcopy(d); _,S=suite(x["p"]); k,iv=opener(x["keys"]["SERVER_TRAFFIC_SECRET_0"],S); R=[list(r) for r in records(bytes.fromhex(x["p"]["s"]))]; enc=[i for i,r in enumerate(R) if r[0]==23]
    for st in range(len(enc)):   # 前面幾筆是握手用的鑰匙，解不開就往後找
        try: pts=[k.decrypt((iv^q).to_bytes(12,"big"),R[i][2],R[i][1]).rstrip(b"\0") for q,i in enumerate(enc[st:])]; break
        except Exception: continue
    app=b"".join(p[:-1] for p in pts if p[-1]==23); head,sep,body=app.partition(b"\r\n\r\n"); raw=dechunk(body) if re.search(rb"(?im)^transfer-encoding: *chunked",head) else body; new=raw
    for old,nw in swaps:
        o,n=old.encode(),nw.encode()
        if not o or len(new)+new.count(o)*max(0,len(n)-len(o))>BIG: raise Bad("改出來的頁面太大")
        new=new.replace(o,n)
    if page is not None:
        if len(page)>BIG: raise Bad("改出來的頁面太大")
        new=page
    if new!=raw:
        if any(r[0]!=23 for r in R[enc[st]:]): raise Bad("這份證詞改不動")
        head=re.sub(rb"(?im)^(?:transfer-encoding|content-length):[^\r\n]*(?:\r\n|$)",b"",head).rstrip(b"\r\n")+b"\r\nContent-Length: "+str(len(new)).encode(); out=head+sep+new; inner=[]; first=True
        for p in pts:   # 頁面內容整份換掉，其他（下次連線用的票、關閉通知）留在原位
            if p[-1]!=23: inner.append(p)
            elif first: inner+=[out[j:j+16000]+b"\x17" for j in range(0,len(out),16000)]; first=False
        new_r=[]
        for q,p in enumerate(inner): hd=b"\x17\x03\x03"+struct.pack(">H",len(p)+16); new_r.append([23,hd,k.encrypt((iv^q).to_bytes(12,"big"),p,hd)])
        R=R[:enc[st]]+new_r
    x["p"]["s"]=b"".join(r[1]+r[2] for r in R).hex(); x["p"]["t"]=x["p"]["t"] if t is None else t; x["sig"]=w.sign(x["p"]); return x
