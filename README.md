<p align="center"><img src="promo.gif" alt="proxy promo" width="100%"></p>

<p align="center"><img src="docs/assets/banner.svg" alt="proxy-routing — one rule source, five clients" width="100%"></p>

# proxy-routing

[中文](README.zh-CN.md)

**One rule source. Five clients. Every rule has a recorded source.**

A single, auditable split-routing (分流) rule set that generates matching configs for **Loon**, **Quantumult X**, **mihomo / Clash Meta**, **sing-box** and (since r16) **Stash** from one place. You edit rules once in `source/`; the generator builds every client's config, so the clients never drift apart.

![clients](https://img.shields.io/badge/clients-Loon%20%7C%20Quantumult%20X%20%7C%20mihomo%20%7C%20sing--box%20%7C%20Stash-blue)
![tests](https://img.shields.io/badge/tests-717%20passing%20%282026.12.28--1%29-brightgreen)
![python](https://img.shields.io/badge/python-3.10%2B-informational)
![status](https://img.shields.io/badge/real--device%20testing-partial-orange)

- **Built so that Claude does not leak** (design goal; not everything is confirmed on devices yet). The Claude group has no direct option and no Hong Kong; its domains are not sent to domestic DNS and no IPv6 addresses are handed out. If the region you picked is down, Claude stops working instead of moving elsewhere.
- **Works right after importing your provider's profile.** On Stash and FlClash the provider's own profile stays as it is and ours is layered on top, so the DNS it uses to resolve its own nodes keeps working.
- **China stays direct.** Mainland sites and your LAN connect directly, resolved by domestic DNS.
- **Every rule has a source.** Official docs, a pinned community snapshot or a maintainer note. Duplicate or shadowed rules stop the build.
- **Checked, and honest about the gaps.** See “Verification status”.

> **Bring your own subscription.** No nodes or subscription links ship with this repo. Every config uses the placeholder `https://REPLACE-ME.invalid/...`, and nothing connects until you replace it with your own subscription.

> This README describes r23 (config **2026.12.28-1**, branch `claude/r23-residential-groups`), which is still being tested on real devices. **`main` still carries r21b**, without the residential edition, the FlClash script and the Stash overrides.

---

## ✨ Features

- **One source, many outputs.** `source/*.yaml` → `python3 build.py` → everything under `dist/`.
- **Two editions.** *Residential* (`-jiakuan`): the node you picked is used first; if it dies, the group switches to another node **in the same region** and switches back when it recovers; Claude and PayPal only use residential, cellular or Starlink nodes, and PayPal stays on the one node you picked instead of switching. *Simple* (`-simple`): fully manual, a dead node simply stops working. Same groups, rules and DNS otherwise.
- **About 40 service groups** (39 in the residential edition, 40 in the simple one), each one switchable to a region:
  - **AI:** OpenAI, Claude, Grok (Cursor and xAI share one group), Google AI, Copilot (simple edition only), Apple AI, Other AI
  - **Streaming:** YouTube, Netflix, Disney+, Max, Prime Video, Hulu US, Hulu Japan, Abema, DMM, Japanese media, Spotify, TikTok, Twitch, Bilibili HK/MO/TW, Bahamut, Other streaming
  - **Social:** Telegram, X, Meta, WhatsApp, LINE, Discord, Reddit, LinkedIn
  - **Big tech and dev:** Apple, Apple Music/TV, Apple Push, Google, Microsoft, GitHub, Dev downloads, Remote control
  - **Payments:** PayPal, pinned to US residential nodes
- **One region per group.** Hong Kong, Taiwan, Japan, Singapore, Korea, US and “Other regions” each hold only their own nodes. **Foreign Default** offers the seven regions plus every node.
- **Nodes are sorted into regions by name**, from a word list in `source/regions.yaml` rather than hand-written regexes.
- **Fails closed.** A region with no nodes keeps only a placeholder that cannot connect (FlClash rejects), so it never turns into a direct connection.
- **Two providers at once.** Give each one a short name; it is added after the node names (`台湾 05 家宽·A`) and both sets sit in the same groups.
- **China direct and LAN direct.** Mainland domains and IPs and private ranges connect directly; LAN names are resolved by the system DNS.
- **Ad blocking.** A remote ad list per client family plus local block rules and false-positive exceptions. No rewrites or MITM.
- **Policy-group icons** from the owner's icon repository ([ixxooxo-alt/icon](https://github.com/ixxooxo-alt/icon)). Set `enabled: false` in `source/icons.yaml` and rebuild to drop them.
- **Private builds stay private.** Configs built with your subscription go to `dist/private/`. `dist/private/` and `source/local.yaml` are listed in `.gitignore`. Share only the files listed in `dist/manifest.json`, never the whole `dist/` folder.

## 📱 Supported clients

| Client | Residential edition | Simple edition | How |
|---|---|---|---|
| **Loon** (iPhone, iPad, Mac; iOS 3.5.2+) | `dist/loon/loon-jiakuan.conf` | `dist/loon/loon-simple.conf` | Import, fill in your subscription |
| **Stash** (iPhone, iPad, Mac; 5.1+) | `dist/stash/stash-jiakuan.stoverride` | `dist/stash/stash-simple.stoverride` | Import your provider's Clash / Stash profile first, then add this override |
| **FlClash** (Windows, Mac, Android; **0.9.7+**) | `dist/flclash/flclash-jiakuan.js` | `dist/flclash/flclash-simple.js` | Import your provider's profile first, then attach this extension script; use TUN mode on computers |
| **Quantumult X** (iPhone, iPad, Mac) | `dist/quantumultx/quantumultx-jiakuan.conf` | `dist/quantumultx/quantumultx-simple.conf` | Import, fill in your subscription |

Up to FlClash 0.9.6 a failing script meant everything went direct, hence the 0.9.7 requirement.

**Frozen** (still generated, client-specific problems are no longer fixed): `dist/mihomo/*.yaml` for Clash Verge Rev, Clash Meta for Android and the mihomo core (they only take the nodes from your subscription, so a provider that needs its own DNS may not connect); sing-box / SFA (build locally, nodes are written into the config); the full version and the strict variants (`-strict`).

## 🚀 Quick start

### Option A: import a ready-made file

1. Download the file for your client from the table above.
2. Loon, Quantumult X: replace `https://REPLACE-ME.invalid/请替换为你的订阅链接` with **your own** subscription URL (or import first and change it inside the app). Stash, FlClash: import your provider's profile as usual, then add our file on top.
3. Pick a node in each region you use. Step-by-step instructions are in `docs/01` (Chinese).

> Don't commit or share a file once your subscription is in it.

### Option B: build with your subscription (also needed for sing-box)

Requires Python 3.10+ and PyYAML.

```bash
pip install pyyaml

# "-": paste your subscription(s) (comma-separated) at a hidden prompt after it starts; nothing lands in shell history or the environment
python3 build.py --sub-url -                      # public outputs -> dist/, private outputs -> dist/private/

# sing-box (SFA): convert ONE Clash/mihomo subscription into sing-box outbounds. Don't join several providers' links here:
# they would all be sent to the first provider. Paste a single link; the generator refuses more than one before any network access
python3 build.py --singbox-sub-url -              # "-": paste the link at a hidden prompt after it starts (or: --singbox-nodes downloaded-sub.yaml,
                                                  # kept outside the project and deleted afterwards: it holds nodes and credentials)
```

A link written on the command line (`--sub-url URL`, `--singbox-sub-url URL`) can be seen by other programs on the same computer in the process list while the build runs. Write `-` instead and paste the link when asked: the input is hidden in a terminal, and when piped the links are read one per line (`--sub-url` first). On Windows this is also the way to avoid `Read-Host`, which shows what you paste on screen:

```powershell
python build.py --sub-url - --singbox-sub-url -   # two hidden prompts: your subscriptions (comma-separated), then ONE link for SFA
```

Since 2026-12-12 (`docs/08`, round 33, F11): the README no longer suggests `read -rs SUB_URLS && export SUB_URLS`, because every program started later from that shell inherits an exported variable. If you set it that way before, run `unset SUB_URLS` (PowerShell: `Remove-Item Env:SUB_URLS`). When `SUB_URLS` holds links and `--sub-url` is also given, the generator stops with "use only one" before any network access instead of merging the two. If a terminal cannot hide input (some editor consoles), the generator refuses to read the link and asks you to use the system terminal. The conversion report no longer echoes values from the subscription, and it ends with a section meant for sharing: no node names, only the entry number, type and reason. Correction (2026-12-12, external review D6-06): that section is not safe to forward as is — a numeric field such as `port` filled with an address-like string or a long number is copied into it verbatim. Read it and delete such numbers before sharing.

The node converter only accepts nodes it can represent exactly. Unsupported protocols or parameters, values sing-box does not accept and ambiguous values (such as a quoted `"false"` where a boolean belongs) are skipped and listed in `dist/private/sing-box-节点转换报告.txt`; TLS-only protocols such as Trojan keep TLS even when the subscription says `tls: false` (as mihomo does), with a note in the report. **Versions up to r21b did not manage this** (such a Trojan node lost TLS, a quoted `"false"` turned certificate checks off, and a few spellings broke the whole config; `docs/08`, rounds 21–23): if you used an SFA config built with an earlier version, rebuild it with this one and read the report.

### Customize without losing updates

Copy `source/local.example.yaml` to `source/local.yaml` to pin a PayPal node, add your own rules, or tell the generator which region an oddly named node belongs to. Updating the shared source won't overwrite it, and it only affects `dist/private/`.

To see which region group each of your nodes lands in, and why, run `python3 tools/check_node_names.py names.txt` (node names only; no subscription link needed).

## 🛠 Editing rules

1. Add or remove rules in `source/services/*.yaml`. Give each one an `ev` (evidence ID).
2. Run `python3 build.py`. If rules conflict, the build fails and no outputs change.
3. Run `python3 tools/run_tests.py` (the whole suite, several processes at once).

## 📂 Layout

```
source/      single source of truth (regions, groups, services, adblock, evidence, icons, strict-variant settings, domestic domain lists)
generator/   emitters for Loon, Quantumult X, mihomo, FlClash, sing-box, Stash
tests/       independent expectations + per-client match-semantics emulation
tools/       node-name report, official-core checks, upstream evidence checks, icon check, Clash connection-log analyzer
dist/        generated, shareable outputs (except dist/private/); loon/rules/ and quantumultx/rules/ hold the rule files the Loon / Quantumult X strict variants reference; stash/*.stoverride are the Stash overrides; flclash/ holds the FlClash extension scripts; backup/ holds the helpers that name the nodes of two providers
docs/        requirements, syntax/capability matrix, DNS decisions, rule list, test records, known limits (Chinese)
```

## 📚 Rule sources and credits

- [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community): pinned snapshot used as rule evidence, and as the source of the domestic domain list shipped for the strict variants (MIT; licence text in `source/data/`)
- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script): rule evidence, plus the *AdvertisingLite* ad list (Loon / Quantumult X) and *ChinaMax_Domain*, which the Loon strict variant subscribes to directly (the Stash strict variant subscribes to its Clash edition, *ChinaMax_Domain_For_Clash*); since r14 a copy of a pinned snapshot of it, converted to Quantumult X syntax, is shipped for the Quantumult X strict variant (`source/data/cn-domains-max.txt`, `dist/quantumultx/rules/cn-domains-max.list`; GPL-2.0, licence text in `source/data/LICENSE-ios_rule_script.txt`)
- [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat): GeoSite / GeoIP data for mihomo (downloaded at runtime via jsDelivr)
- [SagerNet/sing-geosite](https://github.com/SagerNet/sing-geosite) and [sing-geoip](https://github.com/SagerNet/sing-geoip): rule sets for sing-box
- Stash's `GEOSITE` rules use v2fly/domain-list-community data that the app itself downloads from github.com on first use (per its docs); its GeoIP database ships with the app
- Official service docs (OpenAI, Anthropic, Cursor, Google, Microsoft, GitHub, …), as recorded in `source/evidence.yaml`
- Policy-group icons: [ixxooxo-alt/icon](https://github.com/ixxooxo-alt/icon) (the images are not part of this repository)

Remote lists are fetched by the clients themselves and follow upstream, so the same config can match differently on different days.

## ✅ Verification status

**Checked on a computer** (config 2026.12.28-1, 2026-12-28):

- 717 automated tests, all passing; every build is checked again before it is written (`generator/verify.py`).
- Official programs: mihomo v1.19.31, sing-box 1.14.1 and 1.12.0 load every public config; the core bundled with FlClash 0.9.7 runs the extension scripts and produces the same groups as the matching YAML.
- FlClash 0.9.7's core with a mock provider and mock DNS: nodes that need the provider's own DNS resolve; two providers with identical node names both show up. The order inside every group was compared on that core and on official mihomo.
- Real upstream rule data: the official mihomo and sing-box cores routed all 330 targets as the hand-written expectations say. Loon, Quantumult X and Stash have no official core to run here; the simulator matched all 357 entries (the rules are shared by all editions).
- Mutation checks (code broken on purpose to see whether a test notices): the last full run was r21 (all 210 caught). Later additions were only trial-run.

**None of this equals testing in the apps.** On real devices so far:

| Client | What has been tested |
|---|---|
| Loon | Config 2026.12.22-10 on Mac and iPhone (2026-12-23): while Loon was on, Claude never went direct, never through Hong Kong, never to another region, and its domains never reached a domestic DNS server; two providers work side by side. Config 2026.12.25-1 on Mac (report of 2026-12-28, with made-up subscriptions and targets): no request went direct or to another region in either edition; the residential edition took turns with the provider's own config for two hours without a drop on either side; which DNS server was asked could not be shown. Not tested on iPhone: the simple edition and IPv6 on cellular. Changes since then have not been on a device |
| FlClash | Config 2026.12.24-1 on Windows (report of 2026-12-26): everything tested passed. Both providers connect as many nodes as with their own configs (174 of 174, 228 of 230); with the main provider down, all five regions switched to the backup provider's residential nodes; the same Claude checks pass; two hours of switching between this config and the provider's own showed no drops on either side. Not tested: real IPv6 (none on that machine), sleep, reboot, Mac and Android |
| Quantumult X | Simple edition, config 2026.12.27-1, on iPhone (2026-12-27): with no usable node, sites fail instead of going direct; every region and all five Claude regions leave from the right country; Claude's domains did not reach the domestic DNS. The main provider's nodes only connect after one line with the provider's own DNS is added by hand (`docs/01`). The residential edition failed to import; it was rewritten in 2026.12.27-2 and has not been retested |
| Stash | Config 2026.12.27-2 on iPhone (2026-12-27): both editions run without a memory warning; the backup provider's 230 nodes load; every region leaves from the right country, and a dead node is replaced only within its region; with no usable node, sites fail instead of going direct. Not tested: Claude itself, cellular only and IPv6, reconnecting, reboot. 2026.12.27-3 changes only the script that fetches the backup provider and has not been on a phone. **With the iOS setting “连接助理” (formerly Wi-Fi Assist) on, sites Stash refuses went out over cellular, Claude's included: turn it off** |

While the app is stopped or reconnecting, every site goes direct; no config can prevent that. Known limits are in `docs/06`.

## Version history

**r23 (2026-12-28, config 2026.12.28-2, generator 1.46.0, not released yet):** adds the residential edition and rewrites the Loon, Stash, FlClash and Quantumult X configs against one final list of requirements (`docs/06`): five regions for Claude and nothing else, one region per group, no Hong Kong for OpenAI, PayPal pinned to the US residential node you pick (no automatic switching), an extension script for FlClash and overrides for Stash so the provider's own node DNS keeps working, and support for two providers at once, each with its own node DNS (all of its servers, if it lists several). Nodes named 住宅 count as residential, and the groups used most come first. With two providers, every group lists all nodes of one provider before the next. In Loon, the renaming plugins come with the config, and they also restore the aliases and DNS servers a provider sets for its own nodes. When a provider sends Clash YAML, which Loon and Quantumult X cannot read, the same script now converts the nodes; before, none were imported. Node filters for the three phone apps are now short (the Stash residential edition went from about 381,000 characters to 59,000 after an iPhone refused to start it for lack of memory). In the Quantumult X residential edition every group is picked by hand, and a small scheduled script swaps a dead node for one of the same region (not for PayPal). If a provider blocks our Stash script, Stash downloads the backup subscription itself.

<details>
<summary>r12–r22: what changed in each version (click to expand)</summary>

Ninth r22 review draft (2026-12-13; source and simple-version 2026.12.13-3, generator 1.24.0; 2026.12.13-1 and 1.22.0 when the review prompt was first handed over, -2 and 1.23.0 for its second version): answers GPT's review of the eighth draft (round 36) and the owner's two Stash decisions of 2026-12-13; after the review prompt went out, the owner ruled that the Claude group must offer neither DIRECT nor Hong Kong, so it changes on all five clients and is checked when the rules are read and before writing; after the second version, the owner chose option ② of pending item 31, so the two FlClash (mihomo simple) configs also set group-level `exclude-type` on the ten groups that pull from the subscription, checked before writing. The two simple Stash configs also get `exclude-type: Direct` on the nine groups that pull from the subscription; every other file changes only its version line; new public file `stash/stash-simple-subscription.stoverride` (subscription override with an argument form, Stash 5.0+). Pre-write checks now cover Loon's domestic lists, `GEOIP,CN` and the 国内直连 group, the FlClash subscription, the PayPal filter and foreign DNS for proxied domains, and Stash's `exclude-type` and override; the connection-log checker's step 2 only accepts `claude.ai` and its report opens with a shareable summary; the private-output comparison is now line-by-line. **Handed over for review without running tests or checks**; only the generator was run.

Eighth r22 review draft (2026-12-12; source and simple-version 2026.12.12-2, generator 1.21.0; 2026.12.12-1 and 1.20.0 when first handed over): carries out the owner's decisions of 2026-12-12 (`docs/08`, round 35). Loon's domestic rules write `DIRECT` instead of the 国内直连 group (item 24, decided after the review prompt went out); mihomo subscriptions get `exclude-type: direct|dns|reject|rematch` (item 30); Stash gets `dns.ipv6: false` (item 27); Stripe, Intercom and Sift move into the Claude group as whole vendors, 28 suffixes (item 25); the generator's own check reads `exclude-type` the way mihomo does (no trimming). Importing through FlClash's custom-config path drops `exclude-type` (`docs/01`).

Seventh r22 review draft (2026-12-12; source and simple-version still 2026.12.08-1, generator 1.19.0): answers GPT's review of the sixth draft (round 34). By the owner's decision of 2026-12-12, only the simple configs for FlClash, Loon and Stash are maintained; the full configs, Quantumult X and SFA are frozen. The configs did not change; the connection-log checker's step verdicts, mutation checks counting only assertion failures, `docs/09` limited to those three apps, and a FlClash section in `docs/01`.

Sixth r22 review draft (2026-12-12; source and simple-version still 2026.12.08-1, generator 1.19.0): answers GPT's review of the fifth draft (round 33; all 17 findings confirmed). The configs did not change; the connection-log checker, the SFA converter's report no longer echoes subscription values, a subscription value that cannot be written as UTF-8 skips only that entry, the pre-write check covers ports, and `docs/09` section 0c now has four verdicts.

Fifth r22 review draft (2026-12-11; source and simple-version still 2026.12.08-1, generator 1.18.0): answers GPT's review of the fourth draft (round 32; all 12 findings confirmed). The configs did not change. The SFA converter skips only the affected node when a name is not text or contains a line break, or when an integer field is out of sing-box's range; duplicate-key errors no longer echo the key name and subscription URLs can be read from standard input with `-`; connection-log analysis judges each record on its own; two safeguards for future region patterns; the pre-write check matches mihomo's last two rules exactly; the rule list shows ad-exception targets per client; the device retest checklist (section 0c) was rewritten so that no UDP sample is not a pass. The load-balance groups and UDP await the owner's decision (pending item 29).

Fourth r22 review draft (2026-12-08; source version 2026.12.08-1, generator 1.17.0, simple-version 2026.12.08-1): answers a review of the third draft's simple configs (round 28), GPT's answers to our open-questions pack (round 29) and a GPT rewrite of the project (round 30; read only, not run, ten small issues found by comparison). mihomo now rejects UDP right after each proxied rule when the selected node cannot relay UDP (no fall-through to another group or DIRECT), and `override-expr` adds `udp: true` only to SS / VMess / VLESS / Trojan nodes without a `udp` key (an unconditional `override.udp`, written on 2026-12-07 and never shipped, made mihomo reject whole subscriptions containing Snell v1 / v2 nodes); `bun.sh` and `bun.com` go to the Claude group and `dhi.io` to developer downloads; the SFA converter takes one subscription URL checked before going online, does not echo subscription text in errors, skips only the bad node, treats Trojan h2 / http like mihomo does and skips h2 without TLS; source mistakes (a misspelled top level in a service file, a region pattern matching the empty string, a proxy rule identical to a LAN range) are reported; packing no longer leaves a half-written zip. Stash's UDP and `dns.ipv6` await the owner's decision.

Third r22 review draft (2026-12-06; source version 2026.12.06-1, generator 1.15.0, simple-version 2026.12.06-1): answers GPT's review of the second draft with tests on an iPhone (Loon, Stash) and a Mac (FlClash) using the owner's provider, and another AI's review of the same code (`docs/08`, rounds 26 and 27). By the owner's decisions, node server names resolve only through 223.5.5.5 and 119.29.29.29 on mihomo, Stash, Loon and sing-box (in GPT's comparison, changing only this brought the Japan and US nodes back; Quantumult X cannot do it), Apple AI gains `国内直连` as its default and Apple Push shows its direct entry as `国内直连`. The simple Stash `国外默认` group uses `use` (its seven region entries vanished on Stash 5.0.0); “港德 / 港英 / 港法 / 港欧 / 港歐” count at country level again; fixed direct rules are computed per client and LAN suffixes and IP ranges that hide a rule with a different exit are rejected; the SFA converter reads each field with mihomo's type and skips only a broken node; private outputs are owner-only; the packaging and check scripts run on macOS's bundled Bash 3.2.

Second r22 review draft (2026-11-20; source version 2026.11.20-1, generator 1.14.0, simple-version unchanged): answers two reviews of the first draft (another AI's, and GPT's in review PR #11; `docs/08`, rounds 24 and 25). Package verification no longer runs a package's code when it does not match the commit, judges tests by unittest's own result and checks every ZIP entry; the SFA converter follows go-yaml and mihomo for plain scalars, repeated keys, integer fields, SS2022 keys, VMess and VLESS spellings and fingerprints on QUIC protocols; a client-specific local direct rule stays on its client; a fixed-direct rule hiding a narrower rule is rejected; 港英/港德 no longer match inside full Hong Kong place names.

First r22 review draft (2026-11-18; source version 2026.11.18-1, generator 1.13.0, simple-version unchanged): answers three full-project reviews received the same day (review PR #10 and two reports pasted into the conversation; `docs/08`, rounds 21–23) and adds the owner's list of Claude domains. Changed: the SFA node converter (Trojan always keeps TLS, booleans and enumerated values are checked strictly, Reality and Hysteria2 spellings, multiplex only where sing-box has it, subscriptions parsed the way mihomo parses them); rules for Copilot, Max, Cursor and Claude; Loon's `ip-mode` value and deprecated parameters; mihomo's resolver for the connectivity-check names; sing-box `reverse_mapping`; node names such as “港台中转” and “港坡专线”; warnings about stale private files; packing and package verification; a few checking tools on Windows. The full checks run after the review; `main` is updated only when the owner says so.

r21 (2026-10-31) changed three test intervals at the owner's request: no periodic latency tests on the select groups of the full Stash configs (Stash's default would test every 600 s), hourly tests on every group of the simple Stash configs, and a 10-minute check for `境外DNS` in the simple sing-box configs; source version 2026.10.31-1, generator 1.12.1, simple-version 2026.10.31-2. A review draft was audited first: the three values were generated correctly; three statements were off (an SFA group idle for more than 30 minutes has not necessarily stopped its periodic checks yet; Stash's docs do say that latency results are shared between groups; a few notes still showed old values) and one suggestion (reject a positive interval for the full Stash select groups already when the source is read), all fixed. Before the code was frozen two more tests were added (one because a trial run showed that a newly added injected bug was not caught), then all checks were rerun. Tests 345 → 349, injected bugs 202 → 210. r21b (2026-11-17) changes documentation only: an external review of r21 found no config errors and one inaccurate sentence (the old timeline cannot simply be scaled by six, `docs/10` section 6.4), which was corrected; the same day the owner approved it and `main` moved to r21b.

r20 added the simple variant the owner asked for (manual selection only: one group per region, nodes listed directly, no automatic switching; ten new `-simple` configs next to the unchanged full ones). A review draft was audited first; the audit found five issues, all fixed: Stash still benchmarked every select group every 600 s by default (each group now sets `interval: -1`); a node literally named `境外DNS` was renamed in the full sing-box config generated with nodes (nodes are now converted separately for each variant, so the full output matches r19 again); and three statements went beyond the evidence (mihomo's fast recovery has conditions, SFA stops periodic checks when idle, and the full version's known DNS exceptions still apply). The rule data is unchanged from r19. r20b (2026-10-29) changes documentation only, after an external review of r20 found no config errors: when the internal `境外DNS` group's node fails, mihomo sends unrecognised sites through Foreign Default instead of failing them (so domestic sites may go through a proxy), the recovery times hold only for failures the speed test can see, this README's DNS summaries now name the item-21 exception, and a stale count and date here were fixed; it also notes that SFA's first start, before the rule sets are cached, depends on that group.

r19 answered two external reviews, one of r18 and one of a review draft of r19 (the owner chose to have the fixes reviewed before the long checks were run). They found three more problems in the checking tools and none in the configs: the stand-in DNS servers kept their stop flag under a name that hid a method of Python's own `Thread` class, so on Python 3.12 and earlier every normal stop raised an error (the tests had only been run on 3.13); the local SOCKS5 receiver could still count UDP packets that arrived after the association had ended; and the sing-box check attributed each DNS query by counting new records, so a late record could be credited to the next query. All three are fixed with deterministic tests, and the unit tests now also run on Python 3.12 and 3.11. In the configs only comments changed: the strict variants no longer promise that unlisted domestic sites “open, only slower” (that was never tested), and every header carries the new version; rules, DNS and groups are unchanged, and the two sing-box configs are byte-identical to r18. r18, the version before, answered an external review of r17 and ran the check the owner chose for item 22 of `docs/06`. The review found a race in the checking tools: the stand-in DNS servers were closed without waiting for their receiving thread, so a malformed query that had already arrived could be recorded only after the check had passed; the stand-ins and the local SOCKS5 receiver now finish what they have already received before the results are summarised (deterministic regression tests added), and the results with the fixed tools are the same as r17's. In the configs only comments changed: the header of the strict variants now says that domains matching no rule are not resolved locally *for rule matching* (the old wording promised more than that), and every header carries the new version; rules, DNS and groups are unchanged, and the two sing-box configs are byte-identical to r17. For item 22 the official sing-box 1.14.3 binary was run here: behind a selector or URL-test group it no longer drops UDP packets addressed to a domain name, and on the generated config everything else matches 1.14.1 (TUN was not tested); the owner then chose to keep the config unchanged (item 22 of `docs/06`): check which version SFA runs and upgrade it if it is older than 1.14.3. r17, the version before, answered an external review of r16: every region filter in the two Stash configs now starts by excluding the built-in policy names DIRECT, REJECT and REJECT-DROP (Stash's docs say an empty proxy provider is replaced by DIRECT, and r16's “other regions” filter, which takes every name that matches none of the six regions, would have taken that DIRECT too — unverified on a device whether the app ever does this); the checking tools now record every malformed SOCKS5 request and unreadable DNS query instead of dropping some silently; the Stash DNS notes were narrowed (the reasons for not using `follow-rule` are untested costs, not impossibilities). Routing and DNS on Loon, Quantumult X, mihomo and sing-box are unchanged — their six text configs differ from r16 only in the version string in the header comment, and the two sing-box configs are byte-identical to r16. r16, the version before, added **two Stash configs** (`dist/stash/stash.yaml`, and an optional strict variant `stash-strict.yaml`), written from Stash's official documentation and never imported into the app, and it answers an external review of r15. That review led to changes in the checking tools and the documentation only: routing and DNS on Loon, Quantumult X, mihomo and sing-box are unchanged — their six text configs differ from r15 only in the version string in the header comment, and the two sing-box configs are byte-identical to r15; the header of the Quantumult X copy of the large upstream domestic list now also gives the date of the last change. While checking the review, sing-box 1.14.1 was found to drop UDP packets addressed to a domain name when they pass through a selector or URL-test group (SOCKS, Shadowsocks and Trojan outbounds; not VMess; not on 1.12.0 behind a selector); whether to work around it in the config is item 22 of `docs/06`, still left to the owner (the r16 review added a source-level explanation and found a matching fix in sing-box 1.14.3's source, not yet verified by running it), and the config is unchanged. r15, the version before, blocked one more Alimama ad host, `afpapi.alimama.com`, on all four clients of the time. r14 changed every client's config: mihomo's DNS policy sends the names of proxied products to the foreign resolver; the “国内直连” (domestic direct) group is fixed to DIRECT with no other choice; the eight names that need real addresses (time servers, carrier sign-in) are routed DIRECT on every client; Bilibili HK/MO/TW defaults to DIRECT; Umeng and Alimama are blocked only on the subdomains upstream marks as ads/tracking; three broad Apple AI rules were dropped; the separate “Netflix unlock entry” group is gone; on mihomo, dotless names and the upstream `private` set go to the system resolver; the Quantumult X strict variant gets a copy of the large upstream domestic list. r12–r18 were not pushed to `main` straight away (each sat on a branch for review); on 2026-10-19 the owner approved r19 and `main` was fast-forwarded to it; r20 and r21 waited on the branch in the same way, and on 2026-11-17 the owner approved r21 and `main` was fast-forwarded to r21b. Go by `source_version` in `dist/manifest.json` on `main`. The badges above are static text, not a CI status: the tests were run on Linux (Python 3.13, 3.12 and 3.11) in a cloud session on 2026-11-18 (UTC), for the r22 review draft.

</details>

## ⚠️ Disclaimer

This project contains routing rules only, with no proxy servers, nodes or accounts. You are responsible for following the laws of your jurisdiction and the terms of service of the networks and services you use. Provided as-is, without warranty.
