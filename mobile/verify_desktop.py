"""Run worktree code against existing fixtures without copying private audio.

Only test fixture roots are redirected. Product modules, test assertions, source
contracts and frozen expected outputs continue to come from this worktree.
"""
import argparse
import os
from pathlib import Path
import pytest


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--fixture-root",type=Path,required=True);args,rest=parser.parse_known_args()
    root=args.fixture_root.resolve()
    os.environ.setdefault("HEARVIS_DTLN_DIR",str(root/"external/DTLN-master/pretrained_model"))
    os.environ["HF_HUB_OFFLINE"]="1";os.environ["TRANSFORMERS_OFFLINE"]="1"
    class FixtureRoots:
        def pytest_collection_modifyitems(self,items):
            from benchmark.experiments import golden
            from benchmark import external_holdout_common
            golden.ROOT=root
            external_holdout_common.ROOT=root
            for item in items:
                if item.module.__name__.endswith("test_hud_awareness"):
                    item.module.ROOT=root
    raise SystemExit(pytest.main(rest or ["-q","-p","no:cacheprovider"],plugins=[FixtureRoots()]))


if __name__=="__main__":main()
