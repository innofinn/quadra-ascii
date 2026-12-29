"""Exécute les exemples Python du README, pour qu'ils restent justes."""

import re
from pathlib import Path


def test_exemples_du_readme(tmp_path, monkeypatch):
    readme = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
    blocs = re.findall(r"```python\n(.*?)```", readme, re.S)
    assert blocs
    monkeypatch.chdir(tmp_path)
    contexte = {}
    for bloc in blocs:
        exec(bloc, contexte)
