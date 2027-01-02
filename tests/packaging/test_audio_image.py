from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMAGE = ROOT / "deploy" / "images" / "audio"
IMPORTS_AV = re.compile(r"^\s*(?:import|from)\s+av\b", re.M)
REQUIRES_AV = re.compile(r"""(?im)^[\s"'-]*(?:av|pyav)\s*(?:$|[=<>~!\[;@"',])""")


def _requirements(path: Path) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if not line.lstrip().startswith("#"))


def test_audio_image_installs_only_pyav_by_hash() -> None:
    lock = _requirements(IMAGE / "requirements.lock").replace("\\\n", " ")
    lines = [line.split() for line in lock.splitlines() if line.strip()]
    assert [line[0] for line in lines] == ["av==19.2.0"]
    hashes = lines[0][1:]
    assert len(hashes) == 2
    assert all(re.fullmatch(r"--hash=sha256:[0-9a-f]{64}", item) for item in hashes)

    versions = (ROOT / "deploy" / "versions.env").read_text(encoding="utf-8")
    base = re.search(r"^PYTHON_IMAGE=(\S+)$", versions, re.M)
    assert base is not None
    source = (IMAGE / "Dockerfile").read_text(encoding="utf-8")
    assert re.findall(r"^FROM (\S+)", source, re.M) == [base[1], base[1]]
    assert "--require-hashes" in source
    assert "--only-binary=:all:" in source
    assert "USER 10001:10001" in source


def test_pyav_stays_out_of_everything_that_is_distributed() -> None:
    """PyAV carries a GPL build of FFmpeg, so it must not reach the .deb or npm packages."""
    assert REQUIRES_AV.search(_requirements(ROOT / "requirements.lock")) is None
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    groups = [project["dependencies"], *project["optional-dependencies"].values()]
    assert REQUIRES_AV.search("\n".join(item for group in groups for item in group)) is None

    for path in (ROOT / "packaging").rglob("*"):
        if path.is_file() and "node_modules" not in path.parts:
            text = path.read_text(encoding="utf-8", errors="replace")
            assert REQUIRES_AV.search(text) is None, path
            assert not re.search(r"pip3? install[^\n]*\b(?:py)?av\b", text), path
            assert "images/audio" not in text, path
    for package in ROOT.glob("media_bridge*"):
        for path in package.rglob("*.py"):
            assert IMPORTS_AV.search(path.read_text(encoding="utf-8")) is None, path


def test_other_images_do_not_contain_pyav() -> None:
    for service in ("data", "control"):
        source = (ROOT / "deploy" / "images" / service / "Dockerfile").read_text(encoding="utf-8")
        assert "images/audio" not in source
        assert not re.search(r"pip install[^\n]*\bav\b", source)
