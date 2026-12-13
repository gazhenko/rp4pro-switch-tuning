#!/usr/bin/env python3
"""Materialize the tested Mesa + RP4 source in a new directory, leaving both input trees intact."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

BASE = "cad5ef5553b83009f6e5c805011b653bd72a46db"
OVERLAY = "8813432f6d7c3dc7260acc9a4584186448d98f42"
PRE_LAYER_FIX = {
    "6g": "3300d0e9b1d6dc4a111e71242ce13a846287fd4d",
    "5m": "51b1a86c2b3a2607cd3cf2ed488874c2df9faff2",
}


TREES = {
    "6g": "d6a06add2bc1e34349ab1c0a1d79e8be9853d484",
    "5m": "a27225d0176b340dcdea81fea84cf51290ab9079",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mesa", type=Path, help="Git repository containing the pinned Mesa commit")
    parser.add_argument("android", type=Path, help="Prepared 6g Android Mesa source with patches 0003–0005")
    parser.add_argument("profile", choices=TREES)
    parser.add_argument("output", type=Path, help="New source directory")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    dest = args.output.resolve()
    if dest.exists():
        parser.error("Use a new output directory")
    with TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))

        def git(*command, data=None):
            return subprocess.run(
                ["git", *command], cwd=args.mesa, env=env, input=data,
                check=True, stdout=subprocess.PIPE,
            ).stdout.decode().strip()

        def check_tree(expected):
            tree = git("write-tree")
            if tree != expected:
                raise SystemExit(f"Unexpected source tree {tree}, expected {expected}")

        git("read-tree", BASE)
        updates = []
        for line in (here / "files.txt").read_text().splitlines():
            mode, expected, path = line.split()
            source = (args.android / path).read_bytes()
            sha = hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()
            if sha != expected:
                raise SystemExit(f"Wrong Android source for {path}, expected blob {expected}")
            git("hash-object", "-w", "--stdin", data=source)
            updates.append(f"{mode} {sha}\t{path}\n")
        for path in (here / "deletions.txt").read_text().splitlines():
            updates.append(f"0 {'0' * 40}\t{path}\n")
        git("update-index", "--index-info", data="".join(updates).encode())
        check_tree(OVERLAY)
        git("apply", "--cached", str(here / "mesa27.patch"))
        check_tree(PRE_LAYER_FIX["6g"])
        if args.profile == "5m":
            git("apply", "--cached", str(here / "mk5m.patch"))
            # The 5m source also trims one comment that had trailing whitespace.
            path = "src/panfrost/compiler/bifrost/bifrost_nir_algebraic.py"
            source = git("show", ":" + path).encode() + b"\n"
            source = source.replace(b"chain of fmuls, making it \n", b"chain of fmuls, making it\n")
            sha = git("hash-object", "-w", "--stdin", data=source)
            git("update-index", "--cacheinfo", "100644", sha, path)
            check_tree(PRE_LAYER_FIX["5m"])
        git("apply", "--cached", str(here / "layers.patch"))
        check_tree(TREES[args.profile])
        dest.mkdir(parents=True, exist_ok=False)
        git("checkout-index", "--all", f"--prefix={dest}/")
        print(f"Verified {args.profile} tree {TREES[args.profile]} in {dest}")


if __name__ == "__main__":
    main()
