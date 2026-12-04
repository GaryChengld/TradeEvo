"""Run the read-only MR001 timing audit and print its counters."""
import json
from morning.audit import SOURCE, audit, source_manifest

if __name__ == "__main__":
    manifest, days, digest = source_manifest(SOURCE)
    result = audit(SOURCE, manifest, days, digest)
    print(json.dumps({key: value for key, value in result.items() if key != "source_files"}, indent=2))
