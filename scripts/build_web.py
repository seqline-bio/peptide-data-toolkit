"""Package a standalone static app using installed dependencies. No network I/O."""
from hashlib import sha256
import importlib.metadata as meta
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

# Build both demo layouts from one set of fictional records.
sys.path.insert(0, str(Path("src").resolve()))
from peptide_data_toolkit import __version__, export_records, load_trace_records
from tool_pages import PAGES, render_tools, discovery_files

site = Path("site")
web = Path("web")
modules = Path("node_modules")
runtime = site / "runtime"
runtime.mkdir(exist_ok=True)
for name in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip"):
    shutil.copyfile(modules / "pyodide" / name, runtime / name)
if json.loads(Path("package.json").read_text())["version"] != __version__:
    raise ValueError("Web and Python version mismatch")
render_tools(site, __version__)
for name in ("share.png", "style.css", "lattice.svg", "mark.svg", "bridge.py"):
    shutil.copyfile(web / name, site / name)
font = modules / "@fontsource-variable/inter"
shutil.copyfile(font / "files/inter-latin-wght-normal.woff2", site / "inter.woff2")
(site / "examples").mkdir(exist_ok=True)
for name in ("trace.csv", "trace-demo.xlsx", "trace-template.xlsx", "coa.csv", "revised.csv",
             "earlier.csv", "later.csv", "vendor.csv"):
    shutil.copyfile(Path("examples") / name, site / "examples" / name)
trace_demo = site / "examples" / "trace-demo.xlsx"
receipts, reports = load_trace_records(trace_demo.read_bytes(), trace_demo.name)
if not reports:
    raise ValueError("The trace demo needs both Receipts and COAs.")
for name, rows in (("trace-receipts.csv", receipts), ("trace-coas.csv", reports)):
    (site / "examples" / name).write_bytes(export_records(rows, "csv"))

def include(archive, f, name):
    info = ZipInfo(str(name).replace(chr(92), "/"))
    info.compress_type = ZIP_DEFLATED
    archive.writestr(info, Path(f).read_bytes())

licenses = [Path("LICENSE"), font / "LICENSE", *sorted(Path("licenses").glob("*.txt"))]
with ZipFile(site / "toolkit.zip", "w") as archive:
    for f in sorted(Path("src/peptide_data_toolkit").glob("*.py")):
        include(archive, f, f.relative_to("src"))
    for package in ("openpyxl", "et_xmlfile"):
        dist = meta.distribution(package)
        for f in sorted(dist.files):
            if f.suffix == ".py" and f.parts[0] == package:
                include(archive, dist.locate_file(f), f)
            if f.name.lower().startswith(("licence", "license")):
                licenses.append(dist.locate_file(f))

notice = "Peptide Data Toolkit, MIT. Inter, SIL OFL. openpyxl and et_xmlfile, see below.\n"
notice += "Unmodified Pyodide runtime (MPL-2.0) and Python standard library. Sources:\n"
notice += "https://github.com/pyodide/pyodide/tree/314.0.8\nhttps://github.com/python/cpython/tree/v3.14.2\n"
for p in licenses:
    notice += "\n" + p.parent.name + "/" + p.name + "\n" + p.read_text()
(site / "licenses.txt").write_text(notice)
subprocess.run([sys.executable, "-m", "mkdocs", "build", "--strict"], check=True)
discovery_files(site)

# An explicit release manifest keeps local working files out of the public source download.
with ZipFile(site / "source.zip", "w") as archive:
    for f in sorted(Path("web/source-files.txt").read_text().splitlines()):
        if f:
            include(archive, f, "peptide-data-toolkit/" + f)
assets = [p["path"] + "index.html" for p in PAGES.values()]
assets += ["app.js","worker.js","share.png","robots.txt","llms.txt","sitemap.xml","inter.woff2","mark.svg","lattice.svg",
          "style.css","bridge.py","toolkit.zip","licenses.txt","source.zip"]
assets += sorted(p.as_posix()[5:] for folder in ["examples","runtime","docs"]
                 for p in (site / folder).rglob("*") if p.is_file())
digest = sha256()
for asset in assets:
    digest.update(asset.encode())
    digest.update((site / asset).read_bytes())
sw = (web / "sw.js").read_text()
(site / "sw.js").write_text(sw.replace("RELEASE_QUERY", json.dumps("?v=" + __version__)).replace(
    "ASSET_LIST", json.dumps(assets)).replace(
    "RELEASE_HASH", json.dumps(digest.hexdigest()[:16])))
(site / ".nojekyll").touch()
