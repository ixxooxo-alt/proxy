# 出一版的步骤

这是 r10–r12 实际用的做法，照着做，下一版的证据和前几版就接得上。命令都在仓库根目录运行；先 `source` 过 `handoff/setup_env.sh` 写出的 `env.sh`。
工作文件（变异日志、旧版本的检出、打出来的包）放在仓库以外，下面用 `~/proxy-work/`。

## 一、改

1. 改 `source/`（规则、分组、DNS），需要时改 `generator/`、`tests/`、`tools/`。
   - 版本号：`source/project.yaml` 的 `source_version`（改了规则数据就递增，`年.月.日-序号`）；`build.py` 的 `GENERATOR_VERSION`（改了生成器就递增）。
   - 交付包 / 分支用 `rNN` 编号，接着上一版往下排（上一版是 r21，r22 没有出成正式版，2026-12-13 起做的是 r23）。r13 没有改规则数据和生成器，统一源版本和生成器版本都没有动——只改测试、工具、文档时不用递增；r14 改了生成器和规则数据（mihomo 的 DNS 段，加上使用者 2026-10-07 定下的各项），两个版本号都递增了（统一源 2026.10.07-2、生成器 1.7.0；只做了前一半、没有交付的那一次用过 2026.10.07-1 / 1.6.0，号不再复用），和 r11 的做法一样：产物变了就递增统一源版本，用户看配置头上的版本就知道换了一版。r16 加了 Stash（生成器 1.9.0、统一源 2026.10.13-2）。r18 只改了三份严格版配置里的注释，也照这个规矩递增了（生成器 1.10.1、统一源 2026.10.15-1）。
2. `python3 build.py`，`python3 tools/run_tests.py`（全部测试，几个进程同时跑，4 核约 10 分钟；2026-12-22 以前是 `python3 -m unittest discover -s tests`，一个进程约 40 分钟）。
3. 改了规则、DNS、出站，或者换了上游数据：重新生成快照
   `python3 tools/check_real_routes.py --mihomo "$MIHOMO_BIN" --singbox "$SINGBOX_BIN" --singbox-112 "$SINGBOX112_BIN" --geodata-dir "$GEODATA_DIR" --srs-dir "$SRS_DIR" --bm7 "$BM7_SRC" --dlc "$DLC_SRC" --geodata-origin "$GEODATA_ORIGIN" --srs-origin "$SRS_ORIGIN" --bm7-origin "$BM7_ORIGIN" --write-snapshot`
   （r12 时约 5–7 分钟，r14 约 15 分钟）。不重新生成的话，“记录对应现在的配置”那两项测试会失败——这是故意的：`tests/data/real_sets.json` 里是官方内核的实际结果，配置变了它就过期。有不符合时工具拒绝写快照，先看清楚是配置错了还是期望该改。
   其他会写文件的工具：`tools/check_upstream_evidence.py --dlc … --bm7 … --write`（规则证据变了）、`tools/update_cn_list.py --dlc … --bm7 …`（换了 domain-list-community 或 blackmatrix7 快照；r14 起它也生成 Quantumult X 用的大清单副本）、`tools/check_cursor_report.py --write`。
4. 新行为配测试；每修一类错，在 `tools/check_mutations.py` 里加一个把它改回去的变异（`Mnn`），`python3 tools/check_mutations.py --check-edits` 确认每个变异都还套得上当前代码。
5. 写文档（见 `CLAUDE.md` 里各文件的分工）。还没跑出来的数字先写占位符 `⟦名字⟧`，最后由核对脚本填，不要先估一个数写上去。

## 二、定稿，跑全部检查

6. **定稿**：代码不再改了，记下代码状态哈希：`bash handoff/release/code_state.sh`。定稿之前先跑一遍第 9 步的版本对比、看一眼报告（有没有“未知的正则”这种认不出来的地方；家宽版的筛选没有起名，它那四份里出现“未知的正则”加几位摘要是正常的）——r17 是定稿以后才跑的，报告认不出 Stash 的新筛选，只好改工具、重新定稿。从这里到打包，`build.py`、`generator/`、`source/`、`tests/`、`tools/`、`.gitignore` 一个字都不能动；动了就重新定稿，后面全部重来（r12 定稿了三次）。
7. **变异检查**：`bash handoff/release/run_mutations.sh ~/proxy-work/mut`（后台跑；`MUT_JOBS=4` 是同时跑几个）。2026-12-22 起每一类只跑说得出预设那句话的测试，不再每一类跑整套（测试多了以后整套一遍约 40 分钟，六百多类要好几天）；开跑前先把整套测试跑一遍当基线。2026-12-22 试跑 640 类连基线用了 41 分钟（4 核、4 个同时跑，当时别的活也在跑）。等它的时候可以写文档，不能改代码。
   云端机器闲置会被回收，后台进程跟着没了、日志还在：把剩下的编号再跑一段（脚本开头有说明）。
8. 变异跑完以后：`bash tools/run_checks.sh`（2026-12-22 在 4 核的机器上实测 33 分钟，当时别的活也在跑：测试 16 分钟、逐个网址核对 15 分钟；同时跑的活少一些时测试 11 分钟；重写 `docs/evidence/*.log`）。最后一行必须是“全部检查通过。”。
   **FlClash 的内核实验**（2026-12-22 起；以前那条“用 FlClash 0.9.5 的内核读一遍家宽版”作废：使用者用的是 0.9.7，配置也换成了扩展脚本）：
   ```
   source ~/proxy-vendor/env.sh                       # 里面有 FLCLASH097_CORE_BIN；没有这一行就是这台机器没取到，写“没做”
   D=~/proxy-work/nodedns-$(date -u +%Y%m%d-%H%M%S); mkdir -p ~/proxy-work
   env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY SECOND=1 \
     python3 -I handoff/notes/r23_design/flclash_live/nodedns.py "$D" "$FLCLASH097_CORE_BIN" > "$D.txt" 2>&1
   echo "退出码 $?"; grep -c '^  PASS' "$D.txt"; grep '^  FAIL' "$D.txt"
   ```
   - 要 root、`ip` 命令、`/dev/net/tun`。没有的机器写“没做”，不能当作通过。
   - 脚本开头写着能换的情形：只有一个机场、两个机场、备用机场过期、主机场没有节点、五种机场写法、改用官方 mihomo。2026-12-22 那次跑了 11 种，
     记录在 `handoff/notes/r23_design/review-2026-12-22/实验记录/2026.12.22-12/`。
   - 它用的是编出来的机场和假节点：说明内核照配置办，不说明 App 的界面、真的节点没问题。
9. **版本对比**（旧版本从 git 里检出来，见 `handoff/README.md` 第 2 节）：
   - `python3 tools/compare_versions.py --old ~/proxy-work/r12 --old-label r12 --new-label r13 --write`
   - `python3 tools/compare_versions.py --old ~/proxy-work/r7 --old-label r7 --new-label r13 --write --out docs/evidence/与r7的对比.md`
   `--old` 指向的目录里的生成器会被执行，只用这个仓库自己历史里的版本。
10. **汇总变异日志**成 `docs/evidence/mutations.log`：全部编号都在、都是“发现”、没有超时；开头写明运行时间、Python / PyYAML 版本、统一源摘要、代码状态哈希在运行前后相同、有没有分段。`r12-as-used/assemble.py`、`write_mutlog.py` 是 r12 用的，可以照着改（日志文件名、类数、说明文字要换）。
    还要看一眼：有没有哪一类**只**靠“记录对应现在的配置”那两项测试发现（r12 有两类：M91、M92，已经如实写进文档，并列为下一版要补的断言）。
11. **核对文档里的数字**：每个数字都要能在日志或产物里找到。`r12-as-used/finalize.py` 是 r12 的核对脚本——它读日志和产物，断言文档里的说法与之一致，再填占位符；每一版按当版的内容重写一份。断言失败时改文档或者查原因，不要改断言去迁就。
12. 再算一次代码状态哈希，必须和第 6 步相同。

## 三、打包，交付

13. **先提交**（r22 起：交付包只从 Git 提交里取文件，2026-11-18 全项目复核 F05），工作区要干净。
14. 打包、验包（2026-12-18 改成能直接粘贴，审核第 6 轮 F07 ②；`R=` 后面先改成这一版的编号）：
    ```
    R=rNN; Z=~/proxy-work/proxy-rules-review-$(date -u +%Y%m%d)-$R.zip
    python3 handoff/release/pack.py "$Z" && bash handoff/release/verify_package.sh "$Z"
    ```
    `pack.py` 打的是 HEAD（同一个提交打两次逐字节相同）。`verify_package.sh` 查的是：和提交逐个文件相同、没有私密产物和缓存、`build.py --check` 通过、测试通过、扫描没有命中，最后一行是“核对通过”、退出码 0（任何一项不通过退出码 1，解出来的文件留在工作目录下的 `run-*` 里给你看；它不删任何不是这一轮自己建的目录；2026-11-19 起包和提交对不上时不运行包里的任何程序，只做静态扫描）。在设了 `PYTHONUNBUFFERED` 的环境里，用 `env -u PYTHONUNBUFFERED` 跑，和别的机器一样。
    打包、验包脚本改过的话，先跑 `python3 -B handoff/release/selftest_package.py`（好包、坏包、删除前的判断，最后一行“自测通过”）。
    包的文件数、字节数、SHA-256 写在给使用者的消息里（审核方的报告通常会写明它审的是哪个包）；不要写进包里的文档——写进去包就变了。r10–r12 都是这样做的。
15. 推送、交给使用者（`handoff/README.md` 第 5 节）。`main` 等使用者说可以再更新。

## 这个目录里的脚本

| 文件 | 作用 | 状态 |
|---|---|---|
| `code_state.sh` | 算代码状态哈希 | 通用。2026-10-06 在 r12 的工程目录上算出的值与 r12 定稿时记录的相同 |
| `run_mutations.sh` | 在后台跑变异检查，记开始时间、代码状态和进程号；看进度、判断跑完、接着跑的办法写在它开头 | 通用。2026-12-22 简化：几个同时跑交给 `tools/check_mutations.py --jobs`，不再分批（以前的 `MUT_BATCHES` 没有了） |
| `pack.py` | 打交付包 | 通用。2026-11-18 起只从 Git 提交里取文件、要求工作区干净（全项目复核 F05；以前遍历工作目录，2026-10-06 在 r12 的工程目录上重打过、与发出去的包逐字节相同） |
| `verify_package.sh`、`package_check.py` | 解包核对 | 通用。2026-11-18 起看每一项的真实退出码、和提交逐个文件比、私密文件和扫描命中都算不通过、只在本轮新建的目录里解包（全项目复核 F06、F07）。2026-10-06 用旧版核对过 r12 的包 |
| `selftest_package.py` | 打包、验包脚本的自测 | 通用（2026-11-18 新加）：从当前提交的克隆打一个好包、改出几种坏包（看退出码、报出的原因、对不上时不运行包里的程序），“构建失败、测试失败、测试会在汇总后打印文字”这几种从克隆里的临时提交打包（2026-11-19 起）；判断删除目标和仓库是否相交（只判断，不删） |
| `r12-as-used/assemble.py`、`write_mutlog.py`、`finalize.py` | r12 汇总变异日志、写 `mutations.log`、核对文档数字用的脚本 | **原样存档，不能直接用**：里面的类数、日志文件名、数字、说明文字都是 r12 的，路径假定日志和它放在同一个目录。当作下一版的样子来改 |
| `r13-as-used/assemble.py`、`write_mutlog.py`、`finalize.py` | r13 用的同样三个脚本（日志目录作为参数传入，代码状态从 `run_mutations.sh` 写的文件读） | 同上，原样存档；下一版照着改类数、数字和说明文字 |
| `r14-as-used/assemble.py`、`write_mutlog.py`、`finalize.py` | r14 用的同样三个脚本（照 r13 的改：类数 118、三批日志、新的用例和数字、出站时的解析、使用者 2026-10-07 定下的各项） | 同上，原样存档 |
| `r15-as-used/assemble.py`、`write_mutlog.py`、`finalize.py` | r15 用的同样三个脚本（照 r14 的改：类数 122、节点实际收到的目标、默认直连的组切到代理以后、一次性核对换成 `handoff/notes/r14_review_probes.py`） | 同上，原样存档；`r15-as-used/README.md` 记了实际运行的命令 |
| `r16-as-used/assemble.py`、`write_mutlog.py`、`finalize.py` | r16 用的同样三个脚本（照 r15 的改：类数 141、Stash 的两份配置和它的数字、一次性核对换成 `handoff/notes/r15_review_probes.py`） | 同上，原样存档；`r16-as-used/README.md` 记了实际运行的命令 |
| `r17-as-used/assemble.py`、`write_mutlog.py`、`finalize.py` | r17 用的同样三个脚本（照 r16 的改：类数 154、Stash 筛选排除内置策略名以后的数字、改严以后的接收端重跑的一次性核对） | 同上，原样存档；`r17-as-used/README.md` 记了实际运行的命令 |
| `r18-as-used/assemble.py`、`write_mutlog.py`、`finalize.py` | r18 用的同样三个脚本（照 r17 的改：类数 162、核对工具收尾以后重跑的数字、一次性核对多了 `handoff/notes/r18_close_race_probe.py` 和 `r18_singbox_1143_probes.py`） | 同上，原样存档；`r18-as-used/README.md` 记了实际运行的命令 |
| `r19-as-used/assemble.py`、`write_mutlog.py`、`finalize.py`、`vendor_check.py` | r19 用的（照 r18 的改：类数 170；先审后跑，送审稿以后定稿一次；全部测试另在 Python 3.12、3.11 上跑） | 同上，原样存档；`r19-as-used/README.md` 记了实际运行的命令 |
| `r20-as-used/assemble.py`、`write_mutlog.py`、`finalize.py`、`vendor_check.py`、`chain20.sh`、`after20.sh` | r20 用的（照 r19 的改：类数 202；简易版的十份配置；快照没有重新生成；一次性核对多了 `handoff/notes/r20_full_private_same.py`；定稿以后和变异检查同时跑的那一串写成了一个脚本 `chain20.sh`，变异跑完以后的汇总和第二遍全部检查是 `after20.sh`） | 同上，原样存档；`r20-as-used/README.md` 记了实际运行的命令 |
| `r21-as-used/assemble.py`、`write_mutlog.py`、`finalize.py`、`vendor_check.py`、`chain21.sh`、`after21.sh` | r21 用的（照 r20 的改：类数 210；快照没有重新生成；一次性核对换成 `handoff/notes/r21_private_vs_r20.py`（私密产物按解析结果和 r20 比）；`after21.sh` 带段名和定稿时间两个参数，第二遍全部检查前先等第一遍那一串跑完） | 同上，原样存档；`r21-as-used/README.md` 记了实际运行的命令。另有 `recheck_r21b.py`：2026-11-17 只改文档（r21b）时用的复核——那时出 r21 的机器已经回收、工作文件不在，`finalize.py` 没法整份重跑，就核对代码、产物、日志相对 r21 没变，再跑 `finalize.py` 的文档核对部分 |
