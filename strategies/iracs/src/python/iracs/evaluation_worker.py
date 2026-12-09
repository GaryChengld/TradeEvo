"""Confined evaluation of staged, sealed forecast/label inputs."""
import json
from pathlib import Path
import sys

from .artifacts import canonical, sha, strict_json
from .evaluation import evaluate
from .sandbox import restrict
from .worker import denial_probes


def serialize(value):
    if isinstance(value,float):
        return repr(value)
    if isinstance(value,dict):
        return {str(k):serialize(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):
        return [serialize(v) for v in value]
    return value


def run(source, output, expected, probes=()):
    source,output = Path(source),Path(output)
    restrict([source],output)
    raw = source.read_bytes()
    if sha(raw) != expected:
        raise ValueError("evaluation envelope digest mismatch")
    payload = strict_json(raw)
    if set(payload) != {"schema","tip","comparison","forecasts","labels","opening"} or payload["schema"] != "IRACS-EVAL-INPUT-0.1":
        raise ValueError("unexpected evaluator schema")
    result = evaluate(payload["forecasts"],payload["labels"],payload["comparison"],opening=payload["opening"])
    with (output/"evaluation.jsonl").open("xb") as stream:
        stream.write(canonical(serialize({"tip":payload["tip"],"comparison":payload["comparison"],"result":result})))
    print(json.dumps(denial_probes(probes),separators=(",",":")))


if __name__ == "__main__":
    run(sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4:])
