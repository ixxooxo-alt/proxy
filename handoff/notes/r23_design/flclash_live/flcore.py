"""在 FlClash 自带的内核上跑实验（0.9.5 的 FlClashCore；2026-12-18 起也能跑 0.9.6 的，12-22 起 0.9.7，见 Concord、compose）：和 mh.Mihomo 一样的用法（get、req、select、group、stop），
live.py、race2.py 设环境变量 CORE=flclash 时用它（2026-12-14，借独立稿“用 FlClash 自带内核验断线”的做法）。

FlClashCore 从官方发布的 FlClash-0.9.5-linux-amd64.deb 里取（opt/FlClash/FlClashCore），只按下面登记的校验值用。
  下载：https://github.com/concord-net/FlClash/releases/download/v0.9.5/FlClash-0.9.5-linux-amd64.deb；
  取出：dpkg-deb -x <deb> <新的空目录>（不用安装）。这次的 deb 和 FlClashCore 的 SHA-256 与独立稿记的发布页摘要一致；
  这个会话里 GitHub 的发布接口用不了，没能自己再从发布页取一次摘要。
它不像 mihomo 那样读命令行参数里的配置，而是连回启动它的程序，收发带长度的 JSON（按 FlClash v0.9.5 的 core/ 源码写，
没有照抄别人的脚本）：
  - 启动：FlClashCore <端口>，它连 127.0.0.1:<端口>（core/cmd/core/main.go、core/dial_socket.go）；
  - 每一帧是 4 字节小端长度 + JSON（core/server.go readFrame / writeFrame）；
    调用 {"id", "method", "arguments"}，回 {"id", "result"} 或 {"id", "error": {"code", "message"}}（core/method.go）；
    内核主动发的事件是 {"method": "message", "arguments": [...]}，没有 id（core/message.go），这里读到就丢掉；
  - 顺序：core.init（home-dir）→ config.setup（读 <home-dir>/config.yaml，core/config.go runningConfigPath）→ listener.start
    （listener.start 之前 setup 不开端口，core/lifecycle.go updateListeners）。
  - config.setup 读不懂配置时会换成内置的默认配置继续跑，同时回 config_rejected（core/config.go applyConfig）；这里遇到就报错停下。
配置里的 external-controller 照样生效，组的状态用和 mihomo 一样的 HTTP 接口读；内核日志照样打到标准输出，写进 <home>/mihomo.log。
只验证内核对这份配置的行为。FlClash App 把配置交给内核前自己还会改哪些设置（端口、DNS、TUN 等），不在这里。"""
import fcntl
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

import mh

FLCLASH_CORE_SHA256 = "000446f706e3199021736c7a82163cc619bd636faf2a3d336bd34f43c8481fd5"
FLCLASH_DEB_SHA256 = "360fee8e12d3434d199e773fa3494d064695bbb6b66f3d10bec503017323ffd8"   # FlClash-0.9.5-linux-amd64.deb
# FlClash 0.9.6（2026-12-18 加，全套检查计划第二节第 5 项）：内核换成 Rust 写的 concord（1a5fa60）。安装包的值和官方发布页
# “Expanded assets”列的相同（GPT 第 7 轮 G07 读到）；FlClashCore 的值是维护方算的，和安装包里 manifest.json 的 coreSha256 相同
FLCLASH096_CORE_SHA256 = "15288884d553803db751a2fbcad40c3c8b815b145f32002c3a4bb86b76a613f6"
FLCLASH096_DEB_SHA256 = "e5ebe87a9132f01922796ca0c36bebc8f57a669e66c853ec2e5e50afaceed239"  # FlClash-0.9.6-linux-amd64.deb
# FlClash 0.9.7（2026-12-22 加）：内核仍是 concord（75f4014），多了扩展脚本由内核跑（compose）。两个值都是维护方下载时算的
FLCLASH097_CORE_SHA256 = "9d10f29844c47e3275500195256e649436a878eecd6d094cc4923da4800a9daa"
FLCLASH097_DEB_SHA256 = "e4a6f40e77fd4d8653c98675012f2290602e8af73bde0f6e3750c62de740a999"  # FlClash-0.9.7-linux-amd64.deb


def _core(var, ver, want):
    path = os.environ.get(var, "")
    if not path or not os.path.isfile(path):
        raise SystemExit(f"要设 {var}，指向从 FlClash-{ver}-linux-amd64.deb 取出的 FlClashCore（handoff/setup_env.sh 会写进 env.sh）")
    with open(path, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != want:
        raise SystemExit(f"{ver} 的 FlClashCore 的 SHA-256 不对：{got}，应是 {want}")
    return path


def core_bin():
    return _core("FLCLASH_CORE_BIN", "0.9.5", FLCLASH_CORE_SHA256)


def core096_bin():
    return _core("FLCLASH096_CORE_BIN", "0.9.6", FLCLASH096_CORE_SHA256)


def core097_bin():
    return _core("FLCLASH097_CORE_BIN", "0.9.7", FLCLASH097_CORE_SHA256)


def concord_bin():
    """CORE=concord 是 0.9.6 的，CORE=concord097 是 0.9.7 的。"""
    return core097_bin() if os.environ.get("CORE") == "concord097" else core096_bin()


def compose(home, airport, script):
    """像 FlClash 0.9.7 那样，用它的内核把机场的配置（dict）和扩展脚本（文件路径）合成一份，返回合成好的配置（dict）。
    App 自己再套的那些设置（端口、TUN 等）不在这里，见 nodedns.py。"""
    import yaml
    os.makedirs(home, exist_ok=True)
    with open(os.path.join(home, "airport.yaml"), "w", encoding="utf-8") as f:
        yaml.safe_dump(airport, f, allow_unicode=True, sort_keys=False)
    shutil.copyfile(script, os.path.join(home, "script.js"))
    recipe = os.path.join(home, "recipe.yaml")
    with open(recipe, "w", encoding="utf-8") as f:
        json.dump({"compose": {"source": {"path": "airport.yaml", "inbounds": False, "system": False}, "script": "script.js",
                               "providers": "providers"}}, f, ensure_ascii=False)
    # 必须把标准输入关上：别的参数它会当成“等启动它的程序连过来”
    r = subprocess.run([core097_bin(), "-t", "-c", recipe, "--document"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=60, env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
    made = json.loads(r.stdout)
    if r.returncode or "error" in made:
        raise RuntimeError(f"0.9.7 的内核合成失败：{str(made)[:600]}")
    return yaml.safe_load(made["document"])


def lo_up():
    """新网络命名空间里的 lo 默认是关着的；用 ioctl 打开（同 yi/recheck.py；有的机器上没有 ip 命令）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    ifr = struct.pack("16sH22x", b"lo", 0)
    flags = struct.unpack("16sH22x", fcntl.ioctl(s, 0x8913, ifr))[1]           # SIOCGIFFLAGS
    fcntl.ioctl(s, 0x8914, struct.pack("16sH22x", b"lo", flags | 1))         # SIOCSIFFLAGS, IFF_UP
    s.close()


# 实验台的境外 DNS 替身把名字解析成这两个地址（lab.py answer：cn 开头的 223.5.5.5，其余 93.184.216.34）。新网络命名空间里本来没有它们，
# 直连到它们的包、连接发不出去也看不见（2026-12-18 查 UDP 同一会话多个目的地时发现的盲点）；进命名空间以后把它们挂到 lo 上，
# 直连过去就落在本机，实验台另开的接收端看得到
LAB_FOREIGN_IPS = ("93.184.216.34", "223.5.5.5")


def lo_alias(ips=LAB_FOREIGN_IPS):
    """把 ips 挂到 lo 的别名（lo:1、lo:2…）上，掩码 /32（SIOCSIFADDR、SIOCSIFNETMASK）。只在新网络命名空间里用。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for k, ip in enumerate(ips, 1):
        name = f"lo:{k}".encode()
        fcntl.ioctl(s, 0x8916, struct.pack("16s", name) + struct.pack("HH4s8x", socket.AF_INET, 0, socket.inet_aton(ip)))
        fcntl.ioctl(s, 0x891c, struct.pack("16s", name) + struct.pack("HH4s8x", socket.AF_INET, 0, socket.inet_aton("255.255.255.255")))
    s.close()


def catch_direct(port, ips=LAB_FOREIGN_IPS):
    """在 lo 别名的地址上开“接直连的”小服务（只在新网络命名空间里用，先 lo_alias）。实验台的境外 DNS 替身把外国名字答成这些地址，
    内核要是把这样的名字直连了，连接落到这里：记一条（时刻、地址、对端），回 HTTP 200、正文 node=direct-alias，
    请求方看到的就是一个“直连成功”，不会混在“连不上”里（以前地址上没人听，直连只会表现成拒绝连接）。返回记录用的列表。"""
    hits = []
    for ip in ips:
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((ip, port))
        s.listen(64)

        def loop(s=s, ip=ip):
            while True:
                try:
                    c, a = s.accept()
                except OSError:
                    return
                hits.append({"t": round(time.time(), 3), "ip": ip, "peer": list(a)})
                try:
                    c.settimeout(2)
                    c.recv(65536)
                    c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 17\r\nConnection: close\r\n\r\nnode=direct-alias")
                except OSError:
                    pass
                c.close()
        threading.Thread(target=loop, daemon=True).start()
    return hits


def interfaces():
    with open("/proc/net/dev") as f:
        return [ln.split(":")[0].strip() for ln in f.readlines()[2:]]


def isolate(script):
    """CORE=concord、concord097 时：不在新的网络命名空间里就用 unshare -n 重新启动自己（同 yi/recheck.py），进去以后打开 lo、
    核对只有 lo 这一块网卡，不是就退出 2（没跑内核）。别的内核不动（以前的 live.py 结果都是这样跑的，保持可比）。
    为什么 0.9.6 要隔离：concord 的兼容说明写着配置不合法时换成内置的空配置、全部直连（家宽版审核第 6 轮 F04、第 7 轮 §3.2）。"""
    if not os.environ.get("CORE", "mihomo").startswith("concord"):
        return None
    if os.environ.get("FL_IN_NETNS") != "1":
        concord_bin()
        env = dict(os.environ, FL_IN_NETNS="1")
        os.execvpe("unshare", ["unshare", "-n", sys.executable, "-I", os.path.abspath(script)] + sys.argv[1:], env)
    lo_up()
    ifs = interfaces()
    if ifs != ["lo"]:
        print(f"隔离没做成：网络命名空间里有 {ifs}，没有跑内核")
        sys.exit(2)
    lo_alias()
    return {"网卡": ifs, "lo 上另挂的地址（实验台境外 DNS 替身的答案）": list(LAB_FOREIGN_IPS)}


class Concord(mh.Mihomo):
    """FlClash 0.9.6、0.9.7 自带的内核（concord；用哪个看 concord_bin）。不像 0.9.5 那样连回启动它的程序，直接 `FlClashCore run -c <配置> -d <目录>`
    （程序里的帮助：配置复制成 <目录>/config.yaml，内核自己管；SIGHUP 重新读）。控制口和 mihomo 一样，组的状态用同一套 HTTP 接口读。
    传进来的 cfg 先复制成 <目录>/exp-src.yaml 再交给它：cfg 常常就是 <目录>/config.yaml，不让它把文件复制到自己身上。
    只验证内核对这份配置的行为；FlClash App 交给内核前自己改的设置（端口、DNS、TUN 等）不在这里。
    日志：0.9.6 的日志行不带时间（例如 “[INFO] [TCP] 127.0.0.1:37034 --> en.wikipedia.org:21000 match … using 国外默认[香港 01]”），
    逐请求对账（reqtrace.py）要按时间把行分给请求。所以内核的输出不直接写文件，由一个线程一直读，每读到一行记下当时的时刻，
    原样存进 concord-raw.log，同时照 mihomo 的格式（time="…" level=… msg="…"）写进 mihomo.log，logcheck.py、reqtrace.py 照旧读。
    时刻是读到这一行的时刻，比内核写的时刻稍晚（同一台机器、一直在读；没量具体晚多少）。
    另一处不同：拨号失败的行只写错误（“Connection refused (os error 111)”），不写最后拨的地址，看不出拨的是哪个节点（reqtrace.py、logcheck.py 单列）。"""
    LEVEL = {"[INFO]": "info", "[WARNING]": "warning", "[ERROR]": "error", "[DEBUG]": "debug"}

    def __init__(self, home, cfg, api_port):
        self.home, self.api = home, api_port
        src = os.path.join(home, "exp-src.yaml")
        shutil.copyfile(cfg, src)
        self.logf = open(os.path.join(home, "mihomo.log"), "a", encoding="utf-8")
        self.rawf = open(os.path.join(home, "concord-raw.log"), "a", encoding="utf-8")
        self.p = subprocess.Popen([concord_bin(), "run", "-c", src, "-d", os.path.abspath(home)], cwd=home, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
        self.reader = threading.Thread(target=self._stamp, daemon=True)
        self.reader.start()
        if not mh.wait_port(api_port, 60):
            raise RuntimeError("concord 内核的控制口没起来，看 mihomo.log")

    def _stamp(self):
        from datetime import datetime, timezone
        for raw in iter(self.p.stdout.readline, b""):
            t = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f") + "000Z"
            line = raw.decode("utf-8", errors="replace").rstrip("\n")
            lvl = next((v for k, v in self.LEVEL.items() if line.startswith(k)), "info")
            body = line.split("] ", 1)[1] if line.startswith("[") and "] " in line else line
            self.rawf.write(line + "\n")
            self.rawf.flush()
            self.logf.write(f'time="{t}" level={lvl} msg="{body}"\n')
            self.logf.flush()

    def stop(self):
        self.p.terminate()
        try:
            self.p.wait(10)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
        self.reader.join(10)
        self.logf.close()
        self.rawf.close()


def check096(home, cfg, android=False):
    """0.9.6、0.9.7 内核的检查模式：FlClashCore -t -c <文件> [--android]，读得进来打印 {"warnings": [...]}，读不进来 {"error": ...}、退出码 1。"""
    os.makedirs(os.path.join(home, "home-check"), exist_ok=True)
    r = subprocess.run([concord_bin(), "-t", "-c", cfg] + (["--android"] if android else []), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=300, env={"HOME": os.path.join(home, "home-check"), "PATH": "/usr/bin:/bin"})
    try:
        out = json.loads(r.stdout)
    except ValueError:
        out = r.stdout[-2000:]
    return {"退出码": r.returncode, "输出": out, "stderr 末尾": r.stderr[-800:]}


class FlClashCore(mh.Mihomo):
    def __init__(self, home, cfg, api_port, selected_map=None):
        if os.path.abspath(cfg) != os.path.join(os.path.abspath(home), "config.yaml"):
            raise ValueError("FlClashCore 只读 <home>/config.yaml")
        self.home, self.api = home, api_port
        self.logf = open(os.path.join(home, "mihomo.log"), "a")
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        srv.settimeout(30)
        self.p = subprocess.Popen([core_bin(), str(srv.getsockname()[1])], cwd=home, stdout=self.logf,
                                  stderr=subprocess.STDOUT, env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
        self.c, _ = srv.accept()
        srv.close()
        self.seq = 0
        self.lock = threading.Lock()
        self.cond = threading.Condition()
        self.replies, self.events, self.closed = {}, 0, False
        # 桌面版内核一直往这条连接发事件（core/server.go hasEventListener 恒为真），不读的话写满了内核会卡住，
        # 所以另起一个线程一直读：有 id 的是回复，没有的是事件，只计数
        threading.Thread(target=self._pump, daemon=True).start()
        self.call("core.init", {"home-dir": os.path.abspath(home), "version": 0})
        # selected-map：App 启动时把上次的选择随配置一起交给内核（FlClash v0.9.5 lib/providers/actions/setup.dart 构造选择表，
        # core/config.go 先应用配置、再按组名 ForceSet，再开监听）。默认空表；startup.py、migrate.py 传上次的选择
        # （家宽版审核第 3 轮 C02、C09：贴近 App 恢复选择的路径，以前实验只用 API 在控制口一通就点）
        self.setup_result = self.call("config.setup", {"selected-map": selected_map or {}, "options": {}})
        self.call("listener.start")
        if not mh.wait_port(api_port, 30):
            raise RuntimeError("FlClashCore 的控制口没起来，看 mihomo.log")

    def _read(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.c.recv(n - len(buf))
            if not chunk:
                raise EOFError("FlClashCore 断开了")
            buf += chunk
        return buf

    def _pump(self):
        try:
            while True:
                msg = json.loads(self._read(struct.unpack("<I", self._read(4))[0]))
                with self.cond:
                    if msg.get("id"):
                        self.replies[msg["id"]] = msg
                    else:
                        self.events += 1
                    self.cond.notify_all()
        except (OSError, EOFError, ValueError):
            with self.cond:
                self.closed = True
                self.cond.notify_all()

    def call(self, method, arguments=None, timeout=60):
        with self.lock:
            self.seq += 1
            key = f"c{self.seq}"
            data = json.dumps({"id": key, "method": method, "arguments": arguments}).encode()
            self.c.sendall(struct.pack("<I", len(data)) + data)
        with self.cond:
            if not self.cond.wait_for(lambda: key in self.replies or self.closed, timeout):
                raise RuntimeError(f"FlClashCore {method}：{timeout} 秒没回")
            if key not in self.replies:
                raise RuntimeError(f"FlClashCore {method}：连接断了")
            msg = self.replies.pop(key)
        if msg.get("error"):
            raise RuntimeError(f"FlClashCore {method}：{msg['error']}")
        return msg.get("result")

    def stop(self):
        try:
            self.call("listener.stop")
        except Exception:
            pass
        try:
            self.c.close()
        except OSError:
            pass
        super().stop()


def make(home, cfg, api_port, selected_map=None):
    """CORE=flclash 时用 FlClash 0.9.5 的 FlClashCore，CORE=concord 时用 0.9.6 的，concord097 时用 0.9.7 的，否则用 MIHOMO_BIN 指的 mihomo。
    selected_map 只有 0.9.5 的 FlClashCore 收（原版内核没有这条路，它恢复选择靠 store-selected 的缓存文件，实验里关着；
    concord 的 run 模式也没有这条路）"""
    if os.environ.get("CORE", "mihomo") == "flclash":
        return FlClashCore(home, cfg, api_port, selected_map)
    if os.environ.get("CORE", "mihomo").startswith("concord"):
        if selected_map:
            raise ValueError("concord 的 run 模式不收 selected-map")
        return Concord(home, cfg, api_port)
    if selected_map:
        raise ValueError("原版内核不收 selected-map")
    return mh.Mihomo(home, cfg, api_port)


def describe():
    if os.environ.get("CORE", "mihomo") == "flclash":
        return {"内核": "FlClashCore（FlClash 0.9.5 Linux 官方 deb 里的）", "sha256": FLCLASH_CORE_SHA256,
                "deb_sha256": FLCLASH_DEB_SHA256}
    if os.environ.get("CORE", "mihomo") == "concord":
        return {"内核": "FlClashCore（FlClash 0.9.6 Linux 官方 deb 里的，concord 1a5fa60）", "sha256": FLCLASH096_CORE_SHA256,
                "deb_sha256": FLCLASH096_DEB_SHA256, "隔离": "unshare -n，只有 lo"}
    if os.environ.get("CORE", "mihomo") == "concord097":
        return {"内核": "FlClashCore（FlClash 0.9.7 Linux 官方 deb 里的，concord 75f4014）", "sha256": FLCLASH097_CORE_SHA256,
                "deb_sha256": FLCLASH097_DEB_SHA256, "隔离": "unshare -n，只有 lo"}
    out = subprocess.run([mh.MIHOMO, "-v"], capture_output=True, text=True).stdout.strip()
    return {"内核": out.splitlines()[0] if out else "mihomo"}
