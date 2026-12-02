"""Print a JBrowse 2 configuration for an indexed FASTA and an optional indexed VCF.

Pass HTTP(S) URLs for remote assets. For local files, give --data-root and the
HTTP(S) --base-url serving that directory. Relative filenames resolve under
the root. Host the resulting JSON and open JBrowse with ?config=<config URL>.
The asset server must support byte-range requests and allow the browser origin.
"""

import argparse
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

from _common import run_cli


def is_remote(value):
    parsed = urlsplit(value)
    if parsed.scheme and (parsed.scheme not in {"http", "https"} or not parsed.netloc):
        raise ValueError(f"Expected a local path or an HTTP(S) URL, received scheme {parsed.scheme!r}.")
    return bool(parsed.scheme)


def append_suffix(value, suffix):
    if is_remote(value):
        parsed = urlsplit(value)
        return parsed._replace(path=parsed.path + suffix).geturl()
    return value + suffix


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--assembly", required=True, help="Assembly name used by all tracks")
    parser.add_argument("--fasta", required=True, help="Uncompressed reference FASTA path or URL")
    parser.add_argument("--fai", help="FASTA index (default: FASTA with .fai appended)")
    parser.add_argument("--vcf", help="BGZF-compressed VCF path or URL")
    parser.add_argument("--vcf-index", help="VCF .tbi or .csi (local: auto-discover; remote default: .tbi)")
    parser.add_argument("--data-root", type=Path, help="Local directory from which the asset server serves files")
    parser.add_argument("--base-url", help="HTTP(S) URL corresponding to --data-root")
    args = parser.parse_args()
    if args.vcf_index and not args.vcf:
        parser.error("--vcf-index requires --vcf")
    if bool(args.data_root) != bool(args.base_url):
        parser.error("use --data-root and --base-url together")
    root = args.data_root.resolve() if args.data_root else None
    if root is not None:
        if not root.is_dir():
            raise NotADirectoryError(f"Missing data root: {root}")
        base = urlsplit(args.base_url)
        if not is_remote(args.base_url) or base.query or base.fragment:
            raise ValueError("--base-url must be an HTTP(S) directory URL without a query or fragment")

    def location(value):
        if is_remote(value):
            return {"uri": value, "locationType": "UriLocation"}
        if root is None:
            raise ValueError("Local files require --data-root and --base-url for browser-accessible URLs")
        file = (root / value).resolve()
        if not file.is_relative_to(root):
            raise ValueError(f"Local asset is outside --data-root: {file}")
        if not file.is_file():
            raise FileNotFoundError(f"Missing data or index file: {file}")
        url = urljoin(args.base_url.rstrip("/") + "/", quote(file.relative_to(root).as_posix()))
        return {"uri": url, "locationType": "UriLocation"}

    if urlsplit(args.fasta).path.lower().endswith((".gz", ".bgz", ".bgzf")):
        raise ValueError("IndexedFastaAdapter requires an uncompressed FASTA and its .fai")
    reference = {
        "type": "ReferenceSequenceTrack",
        "trackId": f"{args.assembly}-ReferenceSequenceTrack",
        "adapter": {
            "type": "IndexedFastaAdapter",
            "fastaLocation": location(args.fasta),
            "faiLocation": location(args.fai or append_suffix(args.fasta, ".fai")),
        },
    }
    tracks = []
    if args.vcf:
        vcf_location = location(args.vcf)
        index = args.vcf_index
        if not index:
            index = append_suffix(args.vcf, ".tbi")
            if not is_remote(args.vcf) and not (root / index).is_file():
                index = args.vcf + ".csi"
        index_type = Path(urlsplit(index).path).suffix[1:].upper()
        if index_type not in {"TBI", "CSI"}:
            raise ValueError("Use a .tbi or .csi VCF index")
        tracks.append({
            "type": "VariantTrack", "trackId": f"{args.assembly}_SNPs",
            "name": f"{args.assembly} variants", "assemblyNames": [args.assembly],
            "adapter": {
                "type": "VcfTabixAdapter", "vcfGzLocation": vcf_location,
                "index": {"location": location(index), "indexType": index_type},
            },
        })
    return {"assemblies": [{"name": args.assembly, "sequence": reference}], "tracks": tracks}


if __name__ == "__main__":
    run_cli(main)
