"""Reproduce the opt-in parser checks and cache checks in an isolated copy of a local pinned tree.

Requires Python 3.12, PyYAML, Git and Node.js. The current client, its files,
the supplied repository, remotes and any untracked inputs are never modified.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


SOURCE_TABLES = {
    "d15aacca2bf6d23f7691c0405036e413da2adab14dcff6431a3ef0015843b73d": "base",
    "8d04db36d83d4b03c64c065488d455eb5ccb73bfaad83e0a94c2d132f34a2ca5": "development",
}
SCRIPT = "b4e955ef5e7848f094a7cad340ccffc83589ddec26452b86d1a5a61d24e244e5"
PATCHES = {
    "M2-loon-repeat-suffix-candidate.patch": "096ab7c9e7e225da276bac4e712b78e896c67b282a2864cf23e38d2f9294b168",
    "M3-loon-source-order.patch": "8c426a2bdc0beb189b356deff0837c94034db0c1b14f21f9efef87ad42779555",
    "M4-loon-native-v3-after-R26j.patch": "cc95ce1c141341d90689aaa78b31c96075bbebb7b6578507300de7a0fc2d8ed1",
    "M4-loon-native-v3-after-combined.patch": "ed361d71b503a7fa1a47b89e6b0eb92d063e77f639bca40a9628e70be14072dc",
    "M4-loon-parser-fields-after-M2.patch": "438e0527cad5886c7675f16f02561aadf3edf6fc5ad4cf0829fde1176bcb121b",
    "B5-loon-manual-after-v3.patch": "1a9f6f45edca3361feca0cc6015ef091840583c9d8c17fb08e972981db197315",
    "M4-loon-offline-stage-for-v3.patch": "b77dc23229f6563a4d0da61626325653f270fe811337f0c01f027ad3d47ae43a",
    "Mac-loon-cache-restore-candidate.patch": "5f26f2251d278c08319de6caacbf5a4107db68bf3744792ca8fa81df852ea5b7",
    "Mac-loon-return-check-after-cache.patch": "6814ce1f83f023e896f54b3b8e2b481d9c2b7dabe9eee64ec95681dac7077bb6",
    "Mac-loon-cache-pair-after-cache.patch": "3fa793364ba097ba7a7eedf75d48ea6dcd9ffbf096166c566b1f62b04e89b936"
}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="local checkout at a pinned commit")
    args = parser.parse_args()
    root = args.repository.resolve(strict=True)
    here = Path(__file__).resolve().parents[1]
    os.umask(0o077)
    git = shutil.which("git")
    require(git and shutil.which("node"), "Git and Node.js are required")
    with tempfile.TemporaryDirectory(prefix="loon-replay-") as name:
        temp = Path(name)
        tree = temp / "copy"
        tree.mkdir()
        env = dict(HOME=name, TMPDIR=name, PATH=os.environ["PATH"], LANG="en_US.UTF-8",
                   PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", GIT_ALLOW_PROTOCOL="file",
                   GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS="0")

        def run(argv, cwd=tree, data=b"", label="operation"):
            p = subprocess.run(argv, cwd=cwd, env=env, input=data, capture_output=True, timeout=240)
            require(p.returncode == 0, f"{label} failed (exit {p.returncode})")
            return p

        def read_git(*argv, data=b""):
            return run([git, "--no-replace-objects", "-c", "core.hooksPath=/dev/null", *argv],
                       cwd=root, data=data, label="reading pinned objects").stdout

        revision = read_git("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
        paths = ["build.py", "generator", "source", "tests", "tools"]
        table = read_git("ls-tree", "-rz", revision, "--", *paths)
        flavor = SOURCE_TABLES.get(digest(table))
        require(flavor in ("base", "development"), "Source tree differs from both reviewed starting points.")
        entries = table.split(b"\0")[:-1]
        objects = []
        for entry in entries:
            info, file_name = entry.split(b"\t", 1)
            mode, kind, oid = info.split()
            rel = Path(file_name.decode("utf-8"))
            require(kind == b"blob" and mode in (b"100644", b"100755") and rel.parts[0] in paths
                    and ".." not in rel.parts and not rel.is_absolute()
                    and rel.as_posix() != "source/local.yaml", "Unexpected source file")
            objects.append((oid, rel, mode))
        stream = io.BytesIO(read_git("cat-file", "--batch", data=b"".join(row[0] + b"\n" for row in objects)))
        for oid, rel, mode in objects:
            actual, kind, size = stream.readline().strip().split()
            require(actual == oid and kind == b"blob", "The local checkout lacks a required blob")
            data = stream.read(int(size))
            require(len(data) == int(size) and stream.read(1) == b"\n", "Invalid object stream")
            require(hashlib.sha1(b"blob " + size + b"\0" + data).hexdigest().encode() == oid, "Object mismatch")
            target = tree / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(data)
            target.chmod(0o700 if mode == b"100755" else 0o600)
        require(not stream.read(), "Extra data in the object stream")
        def contents():
            return {file.relative_to(tree).as_posix(): digest(file.read_bytes())
                    for file in tree.rglob("*") if file.is_file()}

        original = contents()
        patch_names = (["M4-loon-native-v3-after-R26j.patch"] if flavor == "development" else [
            "M3-loon-source-order.patch", "M2-loon-repeat-suffix-candidate.patch",
            "M4-loon-parser-fields-after-M2.patch", "M4-loon-native-v3-after-combined.patch"])
        patch_names.extend([
            "B5-loon-manual-after-v3.patch",
            "M4-loon-offline-stage-for-v3.patch",
            "Mac-loon-cache-restore-candidate.patch",
            "Mac-loon-return-check-after-cache.patch",
            "Mac-loon-cache-pair-after-cache.patch"
        ])
        verified = {}
        for patch in patch_names:
            data = (here / "fix" / patch).read_bytes()
            require(digest(data) == PATCHES[patch], "Patch digest mismatch")
            verified[patch] = data
            for opts in (["--check"], []):
                run([git, "-c", "core.hooksPath=/dev/null", "apply", "--whitespace=error", *opts, "-"],
                    data=data, label="checking or applying isolated patch")
        script = temp / "opt-in.js"
        emit = [sys.executable, "-B", "-m", "generator.loon_native", "--out", str(script)]
        run(emit, label="generating optional output")
        run(emit + ["--check"], label="reproducing optional output")
        require(digest(script.read_bytes()) == SCRIPT, "Unexpected candidate script")
        run(["node", "--check", str(script)], label="JavaScript syntax")
        result = run([sys.executable, "-B", "-m", "unittest", "-v",
                      "test_loon_native", "test_loon_native_fidelity", "test_loon_paypal_manual"], cwd=tree / "tests", label="unit tests")
        summary = result.stderr.decode("utf-8")
        require("Ran 35 tests in " in summary and summary.rstrip().endswith("OK"), "Missing or skipped tests")
        sample = "# Synthetic example, no working proxy\nproxies:\n"
        names = ["台湾 01 试样", "新加坡 02 试样", "日本 03 试样"]
        for i, s in enumerate(names):
            sample += (f'  - name: "{s}"\n    type: ss\n    server: {i+1}.invalid\n    port: {44000+i}\n'
                       '    cipher: aes-128-gcm\n    password: "synthetic-only"\n')
        sample_hash = digest(sample.encode())
        require(sample_hash == "a2b175b8b87e7627fefac76eb21a2190aaf7f3b3dc3317cd9d5c1fc94c35f28d", "Unexpected synthetic fixture")
        expected = "[Proxy]\n" + "".join(
            f'{s}·A = Shadowsocks,{i+1}.invalid,{44000+i},aes-128-gcm,"synthetic-only",udp=false\n'
            for i, s in enumerate(names))
        queries = [{"loon": {"type": 1, "argument": {"name": "A"}, "text": value}}
                   for value in (sample, expected)]
        outputs = run(["node", str(tree / "tests" / "backup_run.js"), str(script)],
                      data=json.dumps(queries).encode(), label="three-node fixture")
        require(json.loads(outputs.stdout) == [expected, expected], "Fixture or replay differs")
        env["ASTRA_PARSER"] = str(script)
        node_result = run(["node", "--test", "--test-reporter=tap", "device-tools/test_loon_native_stage.cjs"],
                          label="local staging tests")
        tests = node_result.stdout.decode("utf-8")
        require(all(re.search(rf"^# {key} {count}$", tests, re.MULTILINE)
                    for key, count in [("tests", 12), ("pass", 12), ("fail", 0), ("skipped", 0)]),
                "Unexpected Node test counts")
        cache = run([sys.executable, "-IB", "-m", "unittest", "discover", "-s", "device-tools",
                     "-p", "test_loon_*.py"], label="synthetic recovery tests")
        text = cache.stderr.decode("utf-8")
        require("Ran 102 tests in " in text and text.rstrip().endswith("OK"), "Recovery tests incomplete")
        for patch in reversed(patch_names):
            for opts in (["--check"], []):
                run([git, "-c", "core.hooksPath=/dev/null", "apply", "--reverse", *opts, "-"],
                    data=verified[patch], label="checking reverse application")
        require(contents() == original, "Temporary sources differ after reverse application")
        result = dict(commit=revision, base=flavor, applied=patch_names, synthetic_unittests=35,
                      local_staging_tests=12, cache_tests=102, reverse_verified=True, fixture_nodes=3,
                      exact_replay=True, parser_sha256=SCRIPT, loon_activated=False)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
