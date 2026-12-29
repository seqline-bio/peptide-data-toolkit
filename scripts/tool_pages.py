"""Render the public instructions and a separate URL for each browser tool."""
import gzip
from xml.etree import ElementTree as ET

from jinja2 import Environment, FileSystemLoader, StrictUndefined

ORIGIN = "https://tools.seqline.bio/"
REPO = "https://github.com/seqline-bio/peptide-data-toolkit"
BIOTOOLS = "https://bio.tools/peptide_data_toolkit"
ZENODO_PROJECT = "https://doi.org/10.5281/zenodo.25735828"
ZENODO_V030 = "https://doi.org/10.5281/zenodo.25735829"
PAGES = {
    "check": {
        "path": "",
        "label": "COA checker",
        "heading": "Peptide COA Checker",
        "title": "Peptide COA Checker & Batch Traceability",
        "summary": "Check peptide COA tables and match receipts to reports by issuer and report number. Review lot discrepancies locally in your browser. No upload required.",
        "intro": "Peptide Data Toolkit checks certificate of analysis (COA) tables, traces lots, compares report revisions and converts files locally in your browser. SeqLine Bio maintains this open-source software.",
        "question": "What can I check in a peptide COA?",
        "answer": "Check whether dates follow the expected order and numeric results meet the limits stated in the report. A consistent row means the tool found no conflict in the fields it could assess. Confirm authenticity with the issuer.",
        "caption": "Fictional COA checks",
        "columns": ("Record", "COA entry", "Finding"),
        "rows": [
            ("Aster", "2.3% water, NMT 3%", "Within the limit"),
            ("Birch", "Test Feb 12, manufacture Feb 15", "Test predates manufacture"),
            ("Cedar", "3.5% water, NMT 3%", "Above the limit"),
        ],
        "example": "NMT means “not more than”. Check the units and the wording of each limit on the original COA.",
        "reference": ("Identify each measurement in the", "peptide COA field guide", "/peptide-coa-hplc-ms-explained#coa-field-guide"),
        "guide": "rules/#coa-checker", "link": "How COA checks work",
    },
    "trace": {
        "path": "batch-traceability/",
        "label": "Batch traceability",
        "heading": "Peptide Batch Traceability",
        "title": "Match Peptide COAs to Receipts in Excel",
        "summary": "Trace peptide lots across labels, packing lists and COAs. Match receipts by issuer and report number with a two-sheet Excel template or separate tables.",
        "intro": "Match receipts to COAs by issuer and report number. Compare lot numbers across the label, packing list and linked report without uploading your files.",
        "question": "Why can a linked COA show a different lot?",
        "answer": "A link identifies the report. The lot comparison is a separate check. In the Receipts sheet, enter the issuer and coa_id. In COAs, enter the same issuer, the report_number and the lot_id exactly as printed. A supplier may differ from the report issuer.",
        "caption": "Fictional receipt and lot checks",
        "columns": ("Label lot", "Other reading", "Finding"),
        "rows": [
            ("DEMO-LOT-07", "DEMO-LOT-70", "Packing list differs"),
            ("DEMO-LOT-08", "Packing list blank", "Insufficient data"),
            ("DEMO-LOT-10", "DEMO-LOT-11", "Linked report differs"),
        ],
        "example": "In the workbook, PO-1044 links Receipts row 5 to COAs row 2. The report number matches even though the lot numbers differ.",
        "reference": ("See", "what to do when lot numbers differ", "/current-batch-coa-before-payment#lot-mismatch"),
        "guide": "data/#linked-receipt-workbook", "link": "Excel columns and matching rules",
    },
    "compare": {
        "path": "coa-comparison/",
        "label": "Report comparison",
        "heading": "Peptide COA Comparison",
        "title": "Compare Peptide COA Revisions Side by Side",
        "summary": "Compare peptide COA revisions side by side. Trace changed fields to both source rows, review unmatched records and export all or filtered findings.",
        "intro": "Choose earlier and later COA tables from the same issuer. Compare values side by side, check how each row matched and export the differences.",
        "question": "What does an unchanged result mean?",
        "answer": "The field has the same value in both versions. A limit or date can be incorrect in both. Run the COA checker on each table separately and keep the original documents for review.",
        "caption": "Fictional COA revisions",
        "columns": ("Field", "Earlier COA", "Later COA"),
        "rows": [
            ("Birch revision", "1", "2"),
            ("Birch test date", "2025-02-12", "2025-02-17"),
            ("Cedar water content", "3.5%", "3.5%"),
        ],
        "example": "Birch has a new revision and test date. Both versions show 3.5% water for Cedar, above the 3% limit in each COA.",
        "reference": ("Keep both versions in the", "document register", "/resources#tool-documents"),
        "guide": "rules/#report-comparison", "link": "How report revisions are matched",
    },
    "convert": {
        "path": "data-converter/",
        "label": "Data converter",
        "heading": "Peptide Data Converter",
        "title": "Convert Peptide Data Between Excel, CSV, TSV and JSON",
        "summary": "Convert peptide COA and batch tables between Excel, CSV, TSV and JSON. Preview and edit column mappings or keep the original headers. Files stay on your device.",
        "intro": "Review suggested column names, edit them or keep the original headers. Convert between Excel, CSV, TSV and JSON on your device.",
        "question": "How do I keep leading zeros in batch numbers?",
        "answer": "Store identifiers as text before import. Choose XLSX for text cells or JSON for normalized strings. If a spreadsheet has already removed zeros, check the original record. Conversion cannot recover them.",
        "caption": "Fictional header mapping for Aster",
        "columns": ("Input header", "Output header", "Value"),
        "rows": [
            ("batch_id", "lot_id", "000072"),
            ("test_id", "report_number", "EXT-107"),
            ("purity_percent", "purity_percent", "98.5"),
        ],
        "example": "The batch ID keeps its leading zeros. The generic purity value stays separate from HPLC peak area.",
        "reference": ("Record incoming lots in the", "batch traceability CSV template", "/resources#tool-traceability"),
        "guide": "data/#map-headers", "link": "Supported formats and header mapping",
    },
}


def render_tools(site, version):
    template = Environment(
        loader=FileSystemLoader("web"), autoescape=True, undefined=StrictUndefined,
        keep_trailing_newline=True,
    ).get_template("index.html")
    for mode, page in PAGES.items():
        url = ORIGIN + page["path"]
        publisher = {"@type": "Organization", "@id": "https://seqline.bio/#organization",
                     "name": "SeqLine Bio", "url": "https://seqline.bio/"}
        app = {"@type": "WebApplication", "@id": ORIGIN + "#app", "url": ORIGIN,
               "name": "Peptide Data Toolkit", "applicationCategory": "UtilitiesApplication",
               "softwareVersion": version, "browserRequirements": "JavaScript and WebAssembly",
               "operatingSystem": "Any", "isAccessibleForFree": True,
               "description": PAGES["check"]["intro"], "publisher": publisher,
               "sameAs": [BIOTOOLS], "identifier": ZENODO_PROJECT,
               "license": REPO + "/blob/main/LICENSE", "image": ORIGIN + "share.png",
               "featureList": [item["label"] for item in PAGES.values()],
               "subjectOf": {"@type": "SoftwareSourceCode", "name": "Peptide Data Toolkit",
                             "codeRepository": REPO, "url": REPO}}
        website = {"@type": "WebSite", "@id": ORIGIN + "#website", "url": ORIGIN,
                   "name": app["name"], "publisher": {"@id": publisher["@id"]}}
        webpage = {"@type": "WebPage", "@id": url + "#webpage", "url": url,
                   "name": page["title"], "description": page["summary"], "inLanguage": "en",
                   "isPartOf": {"@id": website["@id"]}, "mainEntity": {"@id": app["@id"]}}
        schema = {"@context": "https://schema.org", "@graph": [website, app, webpage]}
        output = site / page["path"] / "index.html"
        output.parent.mkdir(exist_ok=True)
        output.write_text(template.render(page=page, pages=PAGES, mode=mode, schema=schema,
                                        version=version, repo=REPO, url=url, origin=ORIGIN,
                                        root="../" if page["path"] else "./"), encoding="utf-8")


def discovery_files(site):
    # List canonical HTML only. MkDocs publishes its own nonempty docs sitemap.
    urls = [page["path"] for page in PAGES.values()] + ["docs/", "docs/data/", "docs/rules/"]

    def write_map(paths, folder):
        # Never advertise the build date as the article update date.
        sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
        for path in paths:
            ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = ORIGIN + path
        ET.indent(sitemap)
        xml = ET.tostring(sitemap, encoding="utf-8", xml_declaration=True)
        (folder / "sitemap.xml").write_bytes(xml)
        if folder != site:
            (folder / "sitemap.xml.gz").write_bytes(gzip.compress(xml, mtime=0))

    for path in urls:
        if not (site / path / "index.html").is_file():
            raise ValueError(f"Missing canonical page {path}")
    write_map(urls, site)
    write_map([url for url in urls if url.startswith("docs/")], site / "docs")
    (site / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {ORIGIN}sitemap.xml\n")
    lines = ["# Peptide Data Toolkit", "", "> " + PAGES["check"]["intro"], "",
             "The toolkit checks structured tables. It cannot authenticate a COA, verify "
             "product quality or certify a batch. Examples are fictional. Transcribe PDFs first.",
             "", "## Browser tools", ""]
    lines += [f"- [{p['heading']}]({ORIGIN}{p['path']}): {p['summary']}" for p in PAGES.values()]
    lines += ["", "## Documentation and source", "", f"- [User guide]({ORIGIN}docs/)",
              f"- [Fields and Excel template instructions]({ORIGIN}docs/data/)",
              f"- [Review rules and limits]({ORIGIN}docs/rules/)",
              f"- [Cite this software]({ORIGIN}docs/#cite-this-software)",
              f"- [Zenodo archive for v0.3.0 (pre-release)]({ZENODO_V030})",
              f"- [All versions on Zenodo]({ZENODO_PROJECT})",
              f"- [bio.tools entry]({BIOTOOLS})",
              f"- [Source code]({REPO})", f"- [Releases]({REPO}/releases)",
              "- [Maintainer](https://seqline.bio/about)", ""]
    (site / "llms.txt").write_text("\n".join(lines), encoding="utf-8")
