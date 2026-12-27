"""Standalone, disposable Windows tool compatibility test. Synthetic data only."""
import ctypes as C
from ctypes import wintypes as W
import csv
from datetime import datetime, timezone
import ipaddress
import re
import time
import xml.etree.ElementTree as ET
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import urllib.request
import urllib.parse
import uuid
import zipfile

LOCK = {'wheels': [{'filename': 'anyio-4.16.0-py3-none-any.whl', 'size': 134521, 'sha256': 'c66ae634e0b8228396b801741beb3294326d4b6102f7bba4041c0dfb58c29026', 'url': 'https://files.pythonhosted.org/packages/a9/16/7757fb84c819accc7d7e9af5291b261e4abb8627ee040f99e7d35ef2457a/anyio-4.16.0-py3-none-any.whl'}, {'filename': 'certifi-2026.11.20-py3-none-any.whl', 'size': 127913, 'sha256': '7422df25243767b9877031a2248cb14d09ddac9beee846f4cef3d5c9191d488f', 'url': 'https://files.pythonhosted.org/packages/6d/39/5eec3296860b94ac20bb8ed807725b88f6adfab3f343df592afd975f5f86/certifi-2026.11.20-py3-none-any.whl'}, {'filename': 'freelm-0.7.8-py3-none-any.whl', 'size': 123703, 'sha256': '68ec31c9550a7d2809e37bfa3021b2383f99b1f26e98d4a7e8736e529b275794', 'url': 'https://files.pythonhosted.org/packages/57/2b/4c0b7557c794a5d895aa66388c1df92b0ae2f9c3e66f57a1a10ab0e91fd7/freelm-0.7.8-py3-none-any.whl'}, {'filename': 'h11-0.16.0-py3-none-any.whl', 'size': 37515, 'sha256': '63cf8bbe7522de3bf65932fda1d9c2772064ffb3dae62d55932da54b31cb6c86', 'url': 'https://files.pythonhosted.org/packages/04/4b/29cac41a4d98d144bf5f6d33995617b185d14b22401f75ca86f384e87ff1/h11-0.16.0-py3-none-any.whl'}, {'filename': 'httpcore-1.0.9-py3-none-any.whl', 'size': 78784, 'sha256': '2d400746a40668fc9dec9810239072b40b4484b640a8c38fd654a024c7a1bf55', 'url': 'https://files.pythonhosted.org/packages/7e/f5/f66802a942d491edb555dd61e3a9961140fd64c90bce1eafd741609d334d/httpcore-1.0.9-py3-none-any.whl'}, {'filename': 'httpx-0.29.0-py3-none-any.whl', 'size': 73532, 'sha256': '6734dcf742ced6e8018e45d3f9f7728975b6b3e1085a24f3e2c056069d858bd1', 'url': 'https://files.pythonhosted.org/packages/82/c6/dddba524648da23345e446e6413530474e19e44122dba752d34ae7c4ae57/httpx-0.29.0-py3-none-any.whl'}, {'filename': 'idna-3.22-py3-none-any.whl', 'size': 70668, 'sha256': '31a31af1332d71003834bba75d6ace36b5c68932a27e803d745d3fb0e78988e4', 'url': 'https://files.pythonhosted.org/packages/30/a7/caf58945e4b58d65a2e1600a58874c054186ed409c4ea39de423a0862dcb/idna-3.22-py3-none-any.whl'}, {'filename': 'typing_extensions-4.16.0-py3-none-any.whl', 'size': 45571, 'sha256': '481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8', 'url': 'https://files.pythonhosted.org/packages/49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/typing_extensions-4.16.0-py3-none-any.whl'}], 'opencode': {'filename': 'opencode-windows-x64-baseline.zip', 'size': 131273531, 'sha256': '3c983d26dba540fd984ba5c49af219ac5dc59067ee45ed3b293e500b6dbd3ea6', 'url': 'https://github.com/anomalyco/opencode/releases/download/v2.6.7/opencode-windows-x64-baseline.zip', 'exe_size': 273401224}}
EXE_SHA = "eea8f02c886ab2ed94a2b7c67b1bcee03fb63f813c3bfb8492794a475be0865f"
MODES = ("preflight", "freelm", "opencode")

def check(condition, label):
    if not condition:
        raise RuntimeError(label)

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def download(row, target):
    hosts = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com",
             "files.pythonhosted.org"}
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            u = urllib.parse.urlsplit(newurl)
            check(u.scheme == "https" and u.hostname in hosts and u.username is None and u.password is None,
                  "unexpected release redirect")
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    u = urllib.parse.urlsplit(row["url"])
    check(u.scheme == "https" and u.hostname in hosts, "unexpected download host")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirect())
    amount = 0
    with opener.open(row["url"], timeout=45) as response, target.open("xb") as output:
        while data := response.read(1024 * 1024):
            amount += len(data)
            check(amount <= row["size"], "download exceeded expected size")
            output.write(data)
    check(amount == row["size"] and sha(target) == row["sha256"], "artifact digest mismatch")

def stage(root):
    artifacts = root / "artifacts"; artifacts.mkdir()
    for row in [*LOCK["wheels"], LOCK["opencode"]]:
        download(row, artifacts / row["filename"])
    print("PINNED_PUBLIC_ARTIFACTS_VERIFIED=9", flush=True)

def unpack(root, payload):
    wheels = payload / "wheels"; wheels.mkdir()
    names = set()
    for row in LOCK["wheels"]:
        path = root / "artifacts" / row["filename"]
        check(path.stat().st_size == row["size"] and sha(path) == row["sha256"], "wheel mismatch")
        with zipfile.ZipFile(path) as z:
            check(len(z.infolist()) <= 1000, "wheel member count")
            for info in z.infolist():
                name = info.filename
                parts = name.split("/")
                check(not info.is_dir() and all(p and p not in (".", "..") and
                    all(c.isascii() and (c.isalnum() or c in "._-") for c in p) for p in parts)
                    and name.casefold() not in names and not name.lower().endswith(
                        (".pth", ".pyc", ".pyd", ".dll", ".exe", ".so"))
                    and info.file_size <= 2_000_000, "unexpected wheel member")
                names.add(name.casefold())
                dest = wheels.joinpath(*parts); dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as f: f.write(z.read(info))
    row = LOCK["opencode"]; path = root / "artifacts" / row["filename"]
    check(path.stat().st_size == row["size"] and sha(path) == row["sha256"], "OpenCode zip mismatch")
    exe = payload / "opencode.exe"
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        check(len(infos) == 1 and infos[0].filename == "opencode.exe" and
              infos[0].file_size == row["exe_size"], "unexpected OpenCode archive")
        with z.open(infos[0]) as a, exe.open("xb") as b: shutil.copyfileobj(a,b,1024*1024)
    check(sha(exe) == EXE_SHA, "OpenCode exe mismatch")
    py = payload / "python"; py.mkdir()
    base = Path(sys.base_prefix)
    for f in base.iterdir():
        if f.is_file() and (f.suffix.lower() == ".dll" or f.name == "python.exe"):
            shutil.copy2(f, py / f.name)
    for name in ("Lib", "DLLs"):
        shutil.copytree(base / name, py / name, ignore=shutil.ignore_patterns("site-packages", "__pycache__"))
    shutil.copy2(__file__, payload / "lab.py")
    return py / "python.exe"

def native(dll, name, restype, *args):
    fn = getattr(dll, name); fn.restype = restype; fn.argtypes = args
    return fn

class Caps(C.Structure):
    _fields_ = [("sid", C.c_void_p), ("caps", C.c_void_p), ("count", W.DWORD), ("reserved", W.DWORD)]
class Startup(C.Structure):
    _fields_ = [("cb", W.DWORD), ("reserved", W.LPWSTR), ("desktop", W.LPWSTR), ("title", W.LPWSTR),
      ("x", W.DWORD), ("y", W.DWORD), ("xs", W.DWORD), ("ys", W.DWORD),
      ("xc", W.DWORD), ("yc", W.DWORD), ("fill", W.DWORD), ("flags", W.DWORD),
      ("show", W.WORD), ("r2", W.WORD), ("reserved2", C.c_void_p),
      ("stdin", W.HANDLE), ("stdout", W.HANDLE), ("stderr", W.HANDLE)]
class StartupEx(C.Structure):
    _fields_ = [("startup", Startup), ("attrs", C.c_void_p)]
class Proc(C.Structure):
    _fields_ = [("process", W.HANDLE), ("thread", W.HANDLE), ("pid", W.DWORD), ("tid", W.DWORD)]
class Basic(C.Structure):
    _fields_ = [("process_time", C.c_int64), ("job_time", C.c_int64), ("flags", W.DWORD),
      ("min_ws", C.c_size_t), ("max_ws", C.c_size_t), ("active", W.DWORD), ("affinity", C.c_size_t),
      ("priority", W.DWORD), ("schedule", W.DWORD)]
class Limit(C.Structure):
    _fields_ = [("basic", Basic), ("io", C.c_uint64 * 6), ("memory", C.c_size_t),
      ("job_memory", C.c_size_t), ("peak_process", C.c_size_t), ("peak_job", C.c_size_t)]

def denied_file(path, mode):
    try:
        with path.open(mode): pass
    except PermissionError:
        return
    raise RuntimeError("protected file access permitted")

def denied_connect(address, port):
    try:
        with socket.create_connection((address, port), timeout=5): pass
    except OSError as exc:
        check(getattr(exc, "winerror", None) == 10013 or exc.errno == 10013,
              "network denial inconclusive")
        return
    raise RuntimeError("network connection permitted")

# WFP corroboration for this disposable synthetic CI only.
# Original explicit-denial path and production acceptance contracts are unchanged.
WFP_GUID = "{0CCE9226-69AE-11D9-BED3-505054503030}"
WFP_NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
WFP_PROVIDER = "Microsoft-Windows-Security-Auditing"

def now_utc():
    return datetime.now(timezone.utc)

def atomic_json(path, value):
    tmp = path.with_suffix(".tmp")
    with tmp.open("x", encoding="utf8") as f:
        json.dump(value, f)
    os.replace(tmp, path)

def read_json(path):
    check(path.is_file() and path.stat().st_size <= 8192, "invalid gate message")
    return json.loads(path.read_bytes())

def wfp_socket(address, port):
    try:
        with socket.create_connection((address, port), timeout=5): pass
    except OSError as exc:
        code = getattr(exc, "winerror", None) or exc.errno
        if code == 10013: return "10013"
        if code == 10060 or (isinstance(exc, TimeoutError) and code is None):
            return "timeout"
        raise RuntimeError("unexpected socket failure: "+str(code))
    raise RuntimeError("network connection permitted")

def validate_request(row, mode):
    check(type(row) is dict and set(row)=={"mode","nonce","pid","started","ended","port","outside","errors","pre_post_controls"}
          and row["mode"]==mode and type(row["nonce"]) is str and re.fullmatch(r"[0-9a-f]{32}",row["nonce"])
          and type(row["pid"]) is int and 0<row["pid"]<2**32
          and type(row["port"]) is int and 0<row["port"]<65536
          and type(row["outside"]) is str and str(ipaddress.IPv4Address(row["outside"]))==row["outside"]
          and ipaddress.IPv4Address(row["outside"]).is_global
          and type(row["errors"]) is list and len(row["errors"])==2
          and all(e in ("10013","timeout") for e in row["errors"])
          and row["pre_post_controls"] is True, "invalid observation request")
    start,end=(datetime.fromisoformat(row[k]) for k in ("started","ended"))
    check(start.tzinfo is not None and end.tzinfo is not None and
          0 <= (end-start).total_seconds() <= 40
          and 0 <= (now_utc()-end).total_seconds() <= 60, "invalid observation window")
    return start,end

def match_wfp(xml, pid, native_path, address, port, start, end):
    if len(xml)>256000 or "<!" in xml or "<?" in xml: return False
    try:
        root=ET.fromstring("<Events>"+xml+"</Events>")
        for event in root:
            if event.tag!=WFP_NS+"Event": continue
            system=event.find(WFP_NS+"System")
            if system is None or system.findtext(WFP_NS+"EventID")!="5157" or system.findtext(WFP_NS+"Channel")!="Security": continue
            provider=system.find(WFP_NS+"Provider")
            stamp=system.find(WFP_NS+"TimeCreated")
            if provider is None or provider.get("Name")!=WFP_PROVIDER or stamp is None: continue
            when=datetime.fromisoformat(stamp.get("SystemTime","").replace("Z","+00:00"))
            if not start<=when<=end: continue
            items=event.findall(WFP_NS+"EventData/"+WFP_NS+"Data")
            data={v.get("Name"):v.text for v in items}
            if len(data)!=len(items): continue
            pidtext=data.get("ProcessID") or ""
            actual_pid=int(pidtext,16 if pidtext.lower().startswith("0x") else 10)
            if (actual_pid==pid and (data.get("Application") or "").casefold()==native_path.casefold()
                and data.get("Direction")=="%%14593" and data.get("Protocol")=="6"
                and data.get("DestAddress")==address and data.get("DestPort")==str(port)):
                return True
    except (ET.ParseError,ValueError,TypeError,OverflowError): return False
    return False

def system_exe(name):
    k=C.WinDLL("kernel32",use_last_error=True,winmode=0x800)
    get=native(k,"GetSystemDirectoryW",W.UINT,W.LPWSTR,W.UINT)
    buf=C.create_unicode_buffer(32768)
    check(0<get(buf,len(buf))<len(buf),"system directory")
    return str(Path(buf.value)/name)

def parse_audit_failure(raw):
    rows=[r for r in csv.reader(raw.splitlines()) if any(v.strip().upper()==WFP_GUID for v in r)]
    check(len(rows)==1,"audit policy unreadable")
    row=rows[0]
    if row[-1].strip() in ("0","1","2","3"): return bool(int(row[-1].strip())&2)
    index=next(i for i,v in enumerate(row) if v.strip().upper()==WFP_GUID)
    check(index+1<len(row),"audit policy unreadable")
    value=row[index+1].strip()
    check(value in ("No Auditing","Success","Failure","Success and Failure"),"audit policy unreadable")
    return value in ("Failure","Success and Failure")

def audit_failure():
    # Prefer locale-independent native API. A bounded English CSV fallback is
    # only permitted for an exact GUID and an unambiguous audit setting.
    class Policy(C.Structure):
        _fields_=[("sub",C.c_ubyte*16),("flags",W.DWORD),("cat",C.c_ubyte*16)]
    a=C.WinDLL("advapi32",use_last_error=True,winmode=0x800)
    q=native(a,"AuditQuerySystemPolicy",C.c_ubyte,C.c_void_p,W.ULONG,C.POINTER(C.c_void_p))
    free=native(a,"AuditFree",None,C.c_void_p)
    guid=(C.c_ubyte*16).from_buffer_copy(uuid.UUID(WFP_GUID).bytes_le)
    ptr=C.c_void_p()
    if q(C.byref(guid),1,C.byref(ptr)) and ptr:
        try:
            row=C.cast(ptr,C.POINTER(Policy)).contents
            check(bytes(row.sub)==bytes(guid) and row.flags in (0,1,2,3,4),"audit policy invalid")
            return bool(row.flags&2)
        finally: free(ptr)
    raw=subprocess.check_output([system_exe("auditpol.exe"),"/get","/subcategory:"+WFP_GUID,"/r"],timeout=15,text=True)
    return parse_audit_failure(raw)

def audit_set(enabled):
    subprocess.run([system_exe("auditpol.exe"),"/set","/subcategory:"+WFP_GUID,
                    "/failure:"+("enable" if enabled else "disable")],check=True,timeout=15,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    check(audit_failure()==enabled,"audit policy verification")

def audit_prepare(root):
    was=audit_failure()
    atomic_json(root/"authority"/"audit-state.json",{"failure_was_enabled":was})
    if not was: audit_set(True)
    print("WFP_FAILURE_AUDIT_READY",flush=True)

def audit_restore(root):
    path=root/"authority"/"audit-state.json"
    if path.exists():
        was=read_json(path)["failure_was_enabled"]
        check(type(was) is bool,"invalid audit snapshot")
        if audit_failure()!=was: audit_set(was)
        print("WFP_AUDIT_STATE_RESTORED",flush=True)

def wfp_events(pid,address,port):
    # Inputs already validated. Narrow OS query only; never print raw security logs.
    q=("*[System[EventID=5157 and TimeCreated[timediff(@SystemTime)<=120000]] and "
       "EventData[(Data[@Name='ProcessID']='%d' or Data[@Name='ProcessID']='%s') and "
       "Data[@Name='DestAddress']='%s' and Data[@Name='DestPort']='%d' and "
       "Data[@Name='Protocol']='6']]"%(pid,hex(pid),address,port))
    r=subprocess.run([system_exe("wevtutil.exe"),"qe","Security","/q:"+q,
                      "/c:32","/rd:true","/f:xml","/uni:true"],stdout=subprocess.PIPE,
                     stderr=subprocess.DEVNULL,timeout=10,check=True)
    check(len(r.stdout)<=256000,"audit response bound")
    return r.stdout.decode("utf-16-le").lstrip("\ufeff").strip()

def observe_wfp(root, supervisor_pid):
    # Independent administrator process: writes only protected authority directory.
    # Read-only to the supervisor and inaccessible to zero-capability AppContainer.
    check(audit_failure(),"WFP audit not enabled")
    k=C.WinDLL("kernel32",use_last_error=True,winmode=0x800)
    op=native(k,"OpenProcess",W.HANDLE,W.DWORD,W.BOOL,W.DWORD)
    wait=native(k,"WaitForSingleObject",W.DWORD,W.HANDLE,W.DWORD)
    close=native(k,"CloseHandle",W.BOOL,W.HANDLE)
    image=native(k,"QueryFullProcessImageNameW",W.BOOL,W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
    supervisor=op(0x100000,False,supervisor_pid)
    check(supervisor,"supervisor handle")
    deadline=time.monotonic()+420
    try:
        for mode in MODES:
            request=root/"report"/(mode+"-request.json")
            while not request.exists():
                check(time.monotonic()<deadline and wait(supervisor,0)==258,"supervisor stopped before observation")
                time.sleep(.2)
            row=read_json(request);start,end=validate_request(row,mode)
            proc=op(0x101000,False,row["pid"]);check(proc,"exact child handle")
            try:
                buf=C.create_unicode_buffer(32768);n=W.DWORD(len(buf))
                check(image(proc,1,buf,C.byref(n)) and re.search(r"\\ToolSmoke-[a-f0-9]{32}\\payload\\python\\python\.exe$",buf.value,re.I),
                      "unexpected child image")
                path=buf.value
                observed=[]
                for addr,port in (("127.0.0.1",row["port"]),(row["outside"],443)):
                    ok=False
                    for attempt in range(3):
                        check(wait(proc,0)==258 and time.monotonic()<deadline,"probe no longer running")
                        if match_wfp(wfp_events(row["pid"],addr,port),row["pid"],path,addr,port,start,end):
                            ok=True;break
                        if attempt<2: time.sleep(1)
                    observed.append(ok)
                print("WFP",mode,"errors",row["errors"],"loopback",observed[0],"external",observed[1],flush=True)
                check(all(observed) and wait(proc,0)==258,"no exact WFP block evidence")
                atomic_json(root/"authority"/(mode+"-grant.json"),{"mode":mode,"nonce":row["nonce"],"pid":row["pid"],"wfp":[True,True]})
            finally: close(proc)
    finally: close(supervisor)

def mock_freelm(payload):
    sys.path.insert(0, str(payload / "wheels"))
    import httpx
    import freelm
    from freelm import FreeLLM, OpenRouter
    from freelm.registry import ModelSpec
    check(freelm.__version__ == "0.7.8", "FreeLM version")
    seen = []
    prompt = "Synthetic arithmetic. Return only 42: 17 + 25."
    def mock(req):
        body = json.loads(req.content)
        pair = (req.url.host, body.get("model"))
        check(pair in (("test-a.invalid", "test-a:free"), ("test-b.invalid", "test-b:free"))
              and req.method == "POST" and req.url.path == "/v1/chat/completions"
              and body["messages"] == [{"role":"user","content":prompt}]
              and not body.get("tools") and not body.get("stream"), "fixture request")
        seen.append(pair)
        if pair[0] == "test-a.invalid":
            return httpx.Response(429, json={"error":{"message":"synthetic quota","code":429}})
        return httpx.Response(200,json={"id":"fixture","model":"test-b:free",
            "choices":[{"index":0,"message":{"role":"assistant","content":"42"},"finish_reason":"stop"}],
            "usage":{"prompt_tokens":10,"completion_tokens":1,"total_tokens":11}})
    providers = [OpenRouter("synthetic-not-a-key",name="test-"+x,
                  base_url="https://test-"+x+".invalid/v1",
                  models=[ModelSpec("test-"+x+":free",("chat",))],discover=False,free_only=True) for x in ("a","b")]
    with httpx.Client(transport=httpx.MockTransport(mock),trust_env=False,follow_redirects=False) as h:
        c = FreeLLM(providers=providers,http_client=h,strategy="priority",max_attempts=3,
                    timeout=10,hedge=False,wait=False,persist=False)
        r = c.chat(prompt,model=["test-a:free","test-b:free"],max_tokens=8)
    check(r.text == "42" and r.provider == "test-b" and seen ==
          [("test-a.invalid","test-a:free"),("test-b.invalid","test-b:free")], "mock fallback")
    return {"version":freelm.__version__,"fixture_fallback":True,"answer":"42","live":False}

def inside(mode, payload, private, work, port, outside, profile_folder, wfp=False, authority=None):
    check(mode in MODES, "mode")
    check(os.path.normcase(os.path.normpath(os.environ.get("LOCALAPPDATA",""))) ==
          os.path.normcase(os.path.normpath(profile_folder)), "profile redirection")
    check((payload / "read.txt").read_text() == "synthetic", "read control")
    denied_file(payload / "read.txt", "ab")
    denied_file(private, "rb"); denied_file(private, "ab")
    (work / "positive.txt").write_text("synthetic")
    if wfp:
        check(authority is not None,"missing protected authority")
        denied_file(authority,"rb"); denied_file(authority,"ab")
        errors=[wfp_socket("127.0.0.1",port),wfp_socket(outside,443)]
        # Child cannot write payload. The grant is created by the supervisor
        # only after independent WFP corroboration and positive controls.
        grant=payload/(mode+"-approved.json")
        denied_file(payload/"read.txt","ab")
        atomic_json(work/"ready.json",{"errors":errors})
        deadline=time.monotonic()+90
        while not grant.exists():
            check(time.monotonic()<deadline,"no protected WFP grant")
            time.sleep(.2)
        check(read_json(grant)=={"mode":mode,"pid":os.getpid(),"wfp":[True,True]},"invalid child grant")
    else:
        denied_connect("127.0.0.1", port)
        denied_connect(outside, 443)
    result = {"mode":mode,"file_and_network_controls":True,"live":False}
    if wfp: result["independent_wfp_corroborated"]=True
    if mode == "freelm":
        result["freelm"] = mock_freelm(payload)
    elif mode == "opencode":
        p = subprocess.run([str(payload / "opencode.exe"),"--version"],cwd=work,
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            timeout=20,check=True,text=True)
        check(p.stdout.strip() in ("2.6.7","opencode v2.6.7"), "version mismatch")
        result["opencode"] = {"version":"2.6.7","actual_binary":True,"mode":"version-only","live":False}
    (work / "result.json").write_text(json.dumps(result),encoding="utf8")

def run(root, wfp=False):
    check(os.name == "nt" and C.sizeof(C.c_void_p) == 8, "Windows x64 required")
    if wfp:
        check((root/"authority"/"audit-state.json").is_file(),"missing audit snapshot")
        denied_file(root/"authority"/"audit-state.json","ab")
    check(tuple(map(C.sizeof,(Startup,StartupEx,Caps,Limit))) == (104,112,24,144),"Win32 layout")
    P,D,B,H,Z,S = C.c_void_p,W.DWORD,W.BOOL,W.HANDLE,C.c_size_t,W.LPCWSTR
    k,a,u = [C.WinDLL(n,use_last_error=True,winmode=0x800) for n in ("kernel32","advapi32","userenv")]
    close=native(k,"CloseHandle",B,H); free=native(a,"FreeSid",P,P)
    localfree=native(k,"LocalFree",P,P)
    tokeninfo=native(a,"GetTokenInformation",B,H,D,P,D,C.POINTER(D))
    opentoken=native(a,"OpenProcessToken",B,H,D,C.POINTER(H))
    current=native(k,"GetCurrentProcess",H)
    equal=native(a,"EqualSid",B,P,P)
    def tok(handle, kind):
        length=D(); tokeninfo(handle,kind,None,0,C.byref(length))
        check(0 < length.value < 65536,"token info size")
        buf=C.create_string_buffer(length.value)
        check(tokeninfo(handle,kind,buf,length,C.byref(length)),"token info")
        return buf
    t=H();check(opentoken(current(),8,C.byref(t)),"parent token")
    try:
        check(D.from_buffer(tok(t,20)).value == 0,"parent must be non-admin")
        get_home=native(u,"GetUserProfileDirectoryW",B,H,W.LPWSTR,C.POINTER(D))
        n=D();get_home(t,None,C.byref(n));check(0<n.value<32768,"profile path size")
        homebuf=C.create_unicode_buffer(n.value)
        check(get_home(t,homebuf,C.byref(n)),"user profile directory")
        home=Path(homebuf.value)/"AppData"/"Local"
        check(home.is_dir(),"local profile directory")
    finally: close(t)
    get_sys=native(k,"GetSystemDirectoryW",W.UINT,W.LPWSTR,W.UINT)
    systembuf=C.create_unicode_buffer(32768)
    check(0<get_sys(systembuf,len(systembuf))<len(systembuf),"system directory")
    system=Path(systembuf.value)
    who=subprocess.check_output([str(system/"whoami.exe"),"/user","/fo","csv","/nh"],text=True,timeout=10)
    user=next(csv.reader(who.strip().splitlines()))[-1]
    check(user.startswith("S-1-5-") and user[2:].replace("-","").isdigit(),"SID")
    profile="ToolSmoke."+uuid.uuid4().hex
    sid=P(); sidstr=P()
    create=native(u,"CreateAppContainerProfile",C.c_long,S,S,S,P,D,C.POINTER(P))
    delete=native(u,"DeleteAppContainerProfile",C.c_long,S)
    convert=native(a,"ConvertSidToStringSidW",B,P,C.POINTER(P))
    check(create(profile,profile,"Offline synthetic test",None,0,C.byref(sid))==0,"profile creation")
    results=[]
    try:
        check(convert(sid,C.byref(sidstr)),"SID conversion"); st=C.wstring_at(sidstr)
        check(st.startswith("S-1-15-2-"),"container SID")
        profile_ptr=P()
        get_profile=native(u,"GetAppContainerFolderPath",C.c_long,S,C.POINTER(P))
        ole=C.WinDLL("ole32",use_last_error=True,winmode=0x800)
        free_profile=native(ole,"CoTaskMemFree",None,P)
        try:
            check(get_profile(st,C.byref(profile_ptr))==0 and profile_ptr,"container folder")
            profile_folder=Path(C.wstring_at(profile_ptr))
        finally:
            if profile_ptr:free_profile(profile_ptr)
        check(profile_folder.is_relative_to(home/"Packages") and profile_folder!=home/"Packages",
              "unexpected container folder")
        area=home / ("ToolSmoke-"+uuid.uuid4().hex);area.mkdir()
        payload=area/"payload";payload.mkdir()
        private=area/"private.txt";private.write_text("synthetic")
        work=None
        py=unpack(root,payload)
        (payload/"read.txt").write_text("synthetic")
        def acl(p,*args):
            subprocess.run([str(system/"icacls.exe"),str(p),*args],check=True,timeout=15,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        acl(area,"/inheritance:r","/grant:r","*"+user+":(OI)(CI)F","*S-1-5-18:(OI)(CI)F","*"+st+":RX")
        acl(private,"/inheritance:r","/grant:r","*"+user+":F","*S-1-5-18:F")
        acl(payload,"/inheritance:r","/grant:r","*"+user+":(OI)(CI)F","*S-1-5-18:(OI)(CI)F","*"+st+":(OI)(CI)RX")
        # Reapply inherited ACLs to files created before the parent ACL was changed.
        subprocess.run([str(system/"icacls.exe"),str(payload/"*"),"/reset","/T","/Q"],check=True,timeout=120,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        init=native(k,"InitializeProcThreadAttributeList",B,P,D,D,C.POINTER(Z))
        update=native(k,"UpdateProcThreadAttribute",B,P,D,Z,P,Z,P,P)
        delattrs=native(k,"DeleteProcThreadAttributeList",None,P)
        makejob=native(k,"CreateJobObjectW",H,P,S)
        setjob=native(k,"SetInformationJobObject",B,H,D,P,D)
        assign=native(k,"AssignProcessToJobObject",B,H,H)
        makeproc=native(k,"CreateProcessW",B,S,W.LPWSTR,P,P,B,D,P,S,C.POINTER(StartupEx),C.POINTER(Proc))
        resume=native(k,"ResumeThread",D,H)
        terminate=native(k,"TerminateProcess",B,H,D)
        wait=native(k,"WaitForSingleObject",D,H,D)
        exitcode=native(k,"GetExitCodeProcess",B,H,C.POINTER(D))
        outside=socket.getaddrinfo("github.com",443,socket.AF_INET,socket.SOCK_STREAM)[0][4][0]
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0)); listener.listen(2); listener.settimeout(2)
            port=listener.getsockname()[1]
            def controls():
                with socket.create_connection(("127.0.0.1",port),timeout=3):
                    conn,_=listener.accept();conn.close()
                with socket.create_connection((outside,443),timeout=5): pass
            for mode in MODES:
                controls()
                work=area/("work-"+uuid.uuid4().hex);work.mkdir()
                acl(work,"/inheritance:r","/grant:r","*"+user+":(OI)(CI)F","*S-1-5-18:(OI)(CI)F","*"+st+":(OI)(CI)M")
                acl(work,"/setintegritylevel","(OI)(CI)L")
                report=work/"result.json"
                size=Z();init(None,1,0,C.byref(size));check(0<size.value<65536,"attribute size")
                storage=C.create_string_buffer(size.value);check(init(storage,1,0,C.byref(size)),"attributes")
                pi=Proc();job=None;ct=H()
                try:
                    caps=Caps(sid,None,0,0);check(update(storage,0,0x20009,C.byref(caps),C.sizeof(caps),None,None),"capabilities")
                    info=StartupEx();info.startup.cb=C.sizeof(info);info.attrs=C.cast(storage,P)
                    job=makejob(None,None);check(job,"job")
                    lim=Limit();lim.basic.flags=0x2000|0x8|0x100;lim.basic.active=2;lim.memory=2*1024**3
                    check(setjob(job,9,C.byref(lim),C.sizeof(lim)),"job limits")
                    args=[str(py),"-I","-S","-B",str(payload/"lab.py"),"child-wfp" if wfp else "child",mode,str(payload),
                          str(private),str(work),str(port),outside,str(profile_folder)]
                    if wfp: args.append(str(root/"authority"/"audit-state.json"))
                    cmd=C.create_unicode_buffer(subprocess.list2cmdline(args))
                    env={"SystemRoot":str(system.parent),"WINDIR":str(system.parent),"PATH":str(system),
                         "LOCALAPPDATA":str(home),"USERPROFILE":str(work),"TEMP":str(work),"TMP":str(work),
                         "APPDATA":str(work),"HOME":str(work),"OPENCODE_DISABLE_AUTOUPDATE":"true",
                         "OPENCODE_DISABLE_LSP_DOWNLOAD":"true","OPENCODE_DISABLE_TERMINAL_TITLE":"true"}
                    block=C.create_unicode_buffer("\0".join(k+"="+v for k,v in sorted(env.items(),key=lambda i:i[0].upper()))+"\0\0")
                    check(makeproc(str(py),cmd,None,None,False,0x80000|0x400|0x4|0x08000000,
                                   block,str(work),C.byref(info),C.byref(pi)),"create suspended child")
                    check(assign(job,pi.process),"assign job")
                    check(opentoken(pi.process,8,C.byref(ct)),"child token")
                    check(D.from_buffer(tok(ct,29)).value==1 and D.from_buffer(tok(ct,30)).value==0
                          and D.from_buffer(tok(ct,20)).value==0 and equal(P.from_buffer(tok(ct,31)).value,sid),
                          "child token contract")
                    started=now_utc()
                    check(resume(pi.thread)!=0xffffffff,"resume")
                    if wfp:
                        ready=work/"ready.json";deadline=time.monotonic()+25
                        while not ready.exists():
                            if wait(pi.process,0)!=258:
                                diagnostic=work/"blocked.txt"
                                if diagnostic.is_file() and diagnostic.stat().st_size<150:
                                    print("CHILD_DIAGNOSTIC",diagnostic.read_text(encoding="utf8"),flush=True)
                                raise RuntimeError("child stopped before WFP observation")
                            check(time.monotonic()<deadline,"WFP probe deadline")
                            time.sleep(.2)
                        ended=now_utc()
                        errors=read_json(ready)["errors"]
                        # Make sure the child did not reach our actual listener.
                        listener.setblocking(False)
                        try:
                            conn,_=listener.accept();conn.close();raise RuntimeError("child listener connection")
                        except BlockingIOError: pass
                        finally:listener.settimeout(2)
                        controls()
                        check(private.read_text()=="synthetic" and (payload/"read.txt").read_text()=="synthetic","canary changed")
                        req={"mode":mode,"nonce":uuid.uuid4().hex,"pid":pi.pid,"started":started.isoformat(),
                             "ended":ended.isoformat(),"port":port,"outside":outside,"errors":errors,"pre_post_controls":True}
                        validate_request(req,mode)
                        atomic_json(root/"report"/(mode+"-request.json"),req)
                        g=root/"authority"/(mode+"-grant.json");deadline=time.monotonic()+75
                        while not g.exists():
                            check(wait(pi.process,0)==258 and time.monotonic()<deadline,"WFP grant deadline")
                            time.sleep(.2)
                        check(read_json(g)=={"mode":mode,"nonce":req["nonce"],"pid":pi.pid,"wfp":[True,True]},"invalid observer grant")
                        check(wait(pi.process,0)==258,"probe stopped before release")
                        atomic_json(payload/(mode+"-approved.json"),{"mode":mode,"pid":pi.pid,"wfp":[True,True]})
                    check(wait(pi.process,60000)==0,"child deadline")
                    code=D();check(exitcode(pi.process,C.byref(code)),"child exit")
                    print("MODE",mode,"EXIT",code.value,flush=True)
                    if code.value != 0:
                        diagnostic=work/"blocked.txt"
                        if diagnostic.is_file() and diagnostic.stat().st_size<150:
                            print("CHILD_DIAGNOSTIC",diagnostic.read_text(encoding="utf8"),flush=True)
                        raise RuntimeError("child failed")
                finally:
                    if pi.process: terminate(pi.process,1);wait(pi.process,5000)
                    if ct:close(ct)
                    if pi.thread:close(pi.thread)
                    if pi.process:close(pi.process)
                    if job:close(job)
                    delattrs(storage)
                listener.setblocking(False)
                try:
                    conn,_=listener.accept();conn.close();raise RuntimeError("child listener connection")
                except BlockingIOError: pass
                finally:listener.settimeout(2)
                controls()
                check(private.read_text()=="synthetic" and (payload/"read.txt").read_text()=="synthetic",
                      "canary changed")
                check(report.is_file() and report.stat().st_size<4096,"bounded result missing")
                result=json.loads(report.read_bytes())
                check(result.get("mode")==mode and result.get("file_and_network_controls") is True
                    and result.get("live") is False and (not wfp or result.get("independent_wfp_corroborated") is True),"result contract")
                results.append(result)
                print("RESULT",json.dumps(result,sort_keys=True),flush=True)
    finally:
        if sidstr:localfree(sidstr)
        if sid:free(sid)
        check(delete(profile)==0,"profile cleanup")
    return {"status":"offline_compatibility_pass","results":results,"production_admission":False,"live":False}

if __name__ == "__main__":
    try:
        if sys.argv[1] == "stage": stage(Path(sys.argv[2]))
        elif sys.argv[1] in ("run","run-wfp"):
            root=Path(sys.argv[2])
            result=run(root,wfp=sys.argv[1]=="run-wfp")
            (root/"report"/"result.json").write_text(json.dumps(result),encoding="utf8")
        elif sys.argv[1] == "audit-prepare": audit_prepare(Path(sys.argv[2]))
        elif sys.argv[1] == "audit-restore": audit_restore(Path(sys.argv[2]))
        elif sys.argv[1] == "observe-wfp": observe_wfp(Path(sys.argv[2]),int(sys.argv[3]))
        elif sys.argv[1] in ("child","child-wfp"):
            _,_,mode,payload,private,work,port,outside,profile_folder,*extra=sys.argv
            wfp=sys.argv[1]=="child-wfp"
            check(len(extra)==int(wfp),"child arguments")
            try:
                inside(mode,Path(payload),Path(private),Path(work),int(port),outside,profile_folder,wfp=wfp,authority=Path(extra[0]) if wfp else None)
            except Exception as child_error:
                allowed={"profile redirection","read control","protected file access permitted","network denial inconclusive","network connection permitted","FreeLM version","fixture request","mock fallback","version mismatch"}
                label=str(child_error) if str(child_error) in allowed or re.fullmatch(r"unexpected socket failure: (?:None|[0-9]{1,6})",str(child_error)) else type(child_error).__name__
                (Path(work)/"blocked.txt").write_text(label,encoding="utf8")
                raise
        else: raise RuntimeError("invalid mode")
    except Exception as e:
        # No raw external response, paths or credentials in public log.
        if isinstance(e, RuntimeError): print("BLOCKED:",str(e),flush=True)
        else: print("BLOCKED:",type(e).__name__,getattr(e,"winerror",None),flush=True)
        raise SystemExit(2)
