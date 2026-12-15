"""在 FlClash 0.9.5 自带的内核（FlClashCore）上跑实验：和 mh.Mihomo 一样的用法（get、req、select、group、stop），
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
import hashlib
import json
import os
import socket
import struct
import subprocess
import threading

import mh

FLCLASH_CORE_SHA256 = "000446f706e3199021736c7a82163cc619bd636faf2a3d336bd34f43c8481fd5"
FLCLASH_DEB_SHA256 = "360fee8e12d3434d199e773fa3494d064695bbb6b66f3d10bec503017323ffd8"   # FlClash-0.9.5-linux-amd64.deb


def core_bin():
    path = os.environ.get("FLCLASH_CORE_BIN", "")
    if not path or not os.path.isfile(path):
        raise SystemExit("要设 FLCLASH_CORE_BIN，指向从 FlClash-0.9.5-linux-amd64.deb 取出的 FlClashCore")
    with open(path, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != FLCLASH_CORE_SHA256:
        raise SystemExit(f"FlClashCore 的 SHA-256 不对：{got}，应是 {FLCLASH_CORE_SHA256}")
    return path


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
    """CORE=flclash 时用 FlClashCore，否则用 MIHOMO_BIN 指的 mihomo。selected_map 只有 FlClashCore 收（原版内核没有这条路，
    它恢复选择靠 store-selected 的缓存文件，实验里关着）"""
    if os.environ.get("CORE", "mihomo") == "flclash":
        return FlClashCore(home, cfg, api_port, selected_map)
    if selected_map:
        raise ValueError("原版内核不收 selected-map")
    return mh.Mihomo(home, cfg, api_port)


def describe():
    if os.environ.get("CORE", "mihomo") == "flclash":
        return {"内核": "FlClashCore（FlClash 0.9.5 Linux 官方 deb 里的）", "sha256": FLCLASH_CORE_SHA256,
                "deb_sha256": FLCLASH_DEB_SHA256}
    out = subprocess.run([mh.MIHOMO, "-v"], capture_output=True, text=True).stdout.strip()
    return {"内核": out.splitlines()[0] if out else "mihomo"}
