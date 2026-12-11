"""make scholar-copy NAME=<name>: a paper's Scholar copy, built here from the public release its record deposits.

It needs TeX (pdflatex and latexmk) and poppler, and is never part of make check or the workflow. The record's zip,
which make fetch kept in the ignored cache/<name>/, is checked against the record's md5 again and unpacked into a
fresh temporary directory, read as data: nothing in it is run but the TeX build below, latexmk reading no rc file
and pdflatex running no shell command (on MiKTeX, installing no package either, so a missing one fails the build).

1. The plain rebuild: the paper's source as released, built in the folder that holds the deposited PDF, from the
   .tex file of the same name, with SOURCE_DATE_EPOCH and FORCE_SOURCE_DATE=1 set from the deposited PDF's
   CreationDate. Its words must equal the deposited PDF's, furniture aside (pdfcheck.words), or the copy stops: it
   would not be from the same source. Whether its bytes are the deposited ones is recorded.
2. The copy: the flag file scholar/<name>/scholar.tex is put beside the source and built with
   -jobname=<name>-scholar in the same environment.

It writes records/<name>/scholar/<name>.pdf and records/<name>/scholar/copy.json: the zip's key and md5, the flag
file's sha256, the commands, the engine (the copy's Producer), and whether the plain rebuild reproduced the
deposited bytes. make check then holds the copy to the deposited PDF offline.

    python -I tools/scholarcopy.py NAME
"""
from __future__ import annotations

import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import pdfcheck  # noqa: E402


def creation_epoch(pdf: Path) -> int:
    """The PDF's CreationDate, as seconds since 1970 (pdfinfo -isodates)."""
    for line in pdfcheck._run("pdfinfo", "-isodates", str(pdf)).splitlines():
        if line.startswith("CreationDate:"):
            return int(datetime.fromisoformat(line.split(":", 1)[1].strip()).timestamp())
    raise SystemExit(f"{pdf.name} has no CreationDate")


def producer(pdf: Path) -> str:
    for line in pdfcheck._run("pdfinfo", str(pdf)).splitlines():
        if line.startswith("Producer:"):
            return line.split(":", 1)[1].strip()
    return ""


def unpack(data: bytes, into: Path) -> None:
    """Every member of the zip under `into`, none outside it, none a link."""
    root = into.resolve()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            target = (root / info.filename).resolve()
            if root not in target.parents and target != root:
                raise SystemExit(f"refused: the zip's member {info.filename} lies outside the folder")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise SystemExit(f"refused: the zip's member {info.filename} is a link")
        z.extractall(root)


def latexmk(tex: str, jobname: str | None, miktex: bool) -> list[str]:
    engine = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error"]
    engine += ["-disable-installer", "-disable-write18"] if miktex else ["-no-shell-escape"]
    command = ["latexmk", "-pdf", "-norc", f"-pdflatex={' '.join(engine)} %O %S"]
    if jobname:
        command.append(f"-jobname={jobname}")
    return command + [tex]


def build(command: list[str], folder: Path, env: dict) -> None:
    result = subprocess.run(command, cwd=folder, env=env, capture_output=True)
    if result.returncode != 0:
        log = result.stdout.decode("utf-8", "replace")[-3000:]
        raise SystemExit(f"{' '.join(command)} failed in {folder.name}/:\n{log}")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: scholarcopy.py NAME")
    name = sys.argv[1]
    paper = next((p for p in common.config()["papers"] if p["name"] == name), None)
    if paper is None or paper["route"] != "scholar-copy" or not paper.get("member"):
        raise SystemExit(f"{name}: not a paper on the scholar-copy route deposited in a zip, in papers.yaml")
    stored = common.Stored.of(paper)
    record = common.load_json(stored.paper)
    data = common.cached_file(paper).read_bytes()
    if common.md5(data) != common.record_md5(record, paper["file"]):
        raise SystemExit(f"{name}: the cached zip's md5 is not the record's; run make fetch NAME={name}")
    member = common.load_json(stored.member_ids)["member"]
    deposited = stored.pdf.read_bytes()
    flag = common.flag_file(paper)
    if not flag.is_file():
        raise SystemExit(f"{name}: no flag file {flag.relative_to(common.ROOT).as_posix()}")
    miktex = "MiKTeX" in subprocess.run(["pdflatex", "--version"], capture_output=True).stdout.decode(errors="replace")
    epoch = creation_epoch(stored.pdf)
    env = dict(os.environ, SOURCE_DATE_EPOCH=str(epoch), FORCE_SOURCE_DATE="1")
    source = PurePosixPath(member)
    tex = source.stem + ".tex"
    jobname = f"{name}-scholar"
    plain_command, copy_command = latexmk(tex, None, miktex), latexmk(flag.name, jobname, miktex)
    with tempfile.TemporaryDirectory(prefix="scholar-copy-") as tmp:
        unpack(data, Path(tmp))
        folder = Path(tmp).joinpath(*source.parent.parts)
        build(plain_command, folder, env)
        plain = (folder / source.name).read_bytes()
        reproduced = plain == deposited
        rebuilt = Path(tmp) / "plain.pdf"
        rebuilt.write_bytes(plain)
        if pdfcheck.words(rebuilt) != pdfcheck.words(stored.pdf):
            raise SystemExit(f"{name}: the plain rebuild's words are not the deposited PDF's; no copy is made")
        shutil.copyfile(flag, folder / flag.name)
        build(copy_command, folder, env)
        copy = (folder / f"{jobname}.pdf").read_bytes()
    stored.copy.parent.mkdir(parents=True, exist_ok=True)
    stored.copy.write_bytes(copy)
    ids = {
        "zip": paper["file"],
        "zip_md5": common.md5(data),
        "member": member,
        "flag": flag.relative_to(common.ROOT).as_posix(),
        "flag_sha256": common.sha256(flag.read_bytes()),
        "folder": source.parent.as_posix().split("/", 1)[1] if "/" in source.parent.as_posix() else ".",
        "source_date_epoch": epoch,
        "plain": shlex.join(plain_command),
        "copy": shlex.join(copy_command),
        "engine": producer(stored.copy),
        "plain_rebuild_md5": common.md5(plain),
        "plain_rebuild_is_deposited_bytes": reproduced,
        "copy_md5": common.md5(copy),
    }
    stored.copy_ids.write_text(json.dumps(ids, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{name}: the plain rebuild {'reproduced' if reproduced else 'did not reproduce'} the deposited bytes and "
          f"gave its words; the copy {stored.copy.relative_to(common.ROOT).as_posix()} ({len(copy)} bytes, "
          f"md5 {ids['copy_md5']}), {ids['engine']}")


if __name__ == "__main__":
    main()
