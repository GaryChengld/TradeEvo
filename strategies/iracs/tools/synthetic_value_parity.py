"""Compare independent Java and Python synthetic directional and rank fixtures."""
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from iracs.artifacts import sha
from iracs.calendar import Session
from iracs.data import validate
from iracs.risk_values import SIDES, labels, predict


def bars(anchor, slots, side):
    rows = [] if anchor is None else [{"time":"09:55","o":anchor,"h":anchor+1,"l":anchor-1,"c":anchor}]
    for i, value in enumerate(slots):
        if value is not None:
            rows.append({"time":f"10:{5*i:02}","o":anchor or value,"c":anchor or value,
                         "h":max(value,anchor or value) if side == "CCS" else value+6,
                         "l":min(value,anchor or value) if side == "PCS" else value-6})
    return rows


def fixtures():
    oracle = []
    for side in SIDES:
        for anchor, slots, close in [(100,[104,97,105],960),(100,[104,None,95],960),
                                      (None,[104,95,105],960),(100,[None]*3,960),(100,[104,95,105],610)]:
            day = "2000-01-03"
            prefix = validate(Session(day,close),close,bars(anchor,slots,side))
            cell = next(r for r in labels(prefix,sha(b"synthetic")) if r["side"]==side)["horizons"]["H15"]
            fields = ["L",side,"closed" if close==610 else "-" if anchor is None else str(anchor)]
            fields.extend("-" if v is None else str(max(v,anchor) if side=="CCS" else min(v,anchor)) if anchor
                          else str(v) for v in slots)
            oracle.append(("\t".join(fields),cell["state"]+"\t"+(cell["observedMae"] or "-")))
    for size in (3,9,30,40,73):
        selected = [[f"1999-{1+i//28:02}-{1+i%28:02}",600,sha(str(i).encode())] for i in range(size)]
        for case in ("ties","varied","incomplete"):
            values = [None if case=="incomplete" and i==0 else (i%3 if case=="ties" else i*i%41)
                      for i in range(size)]
            args = ["-" if n is None else f"{n}/{101+i%7}" for i,n in enumerate(values)]
            archive = {(d,m,s):{"joint":digest,"anchor":str(101+i%7),
                                "horizons":{h:{"mae":str(values[i]),"bp":repr((values[i]/(101+i%7))*10000)
                                               if values[i] is not None else None,
                                               "state":"UNKNOWN" if values[i] is None else "COMPLETE"} for h in
                                            ("H15","H30","H60","H120","UNTIL_1545")}}
                       for i,(d,m,digest) in enumerate(selected) for s in SIDES}
            availability = [{"day":"2000-01-03","minute":600,"inputDigest":sha(b"synthetic"),"availability":[
                {"selected":selected,"model":"REF-ALL","state":"SUPPORTED","pool":"SHARED","profile":"B","limit":"1.0",
                 "reason":None,"comparable_dates":size}]}]
            for p in (50,80,90):
                try:
                    cell = next(predict(availability,archive))["quantiles"]["H15"][str(p)]
                except ValueError:
                    assert case=="incomplete"
                    expected = "ERROR\tINCOMPLETE_SELECTED_PATH"
                else:
                    expected = cell["state"]+"\t"+str(cell["rank"])
                    if cell["path"] is not None:
                        bits = int.from_bytes(struct.pack(">d",float(cell["bp"])),"big")
                        expected += f"\t{selected.index(cell['path'])}\t{bits:x}"
                oracle.append(("\t".join(("Q",str(p),*args)),expected))
    return oracle


if __name__ == "__main__":
    java = Path(sys.argv[1])
    source = Path("tradeevo-app/src/test/java/com/tradeevo/strategies/iracs/ValueParity.java")
    windows = sys.platform == "win32"
    suffix = ".exe" if windows else ""
    with TemporaryDirectory(dir=None if windows else "/home/gary/iracs-data/work") as temp:
        subprocess.run([java/("javac"+suffix),"-d",temp,source],check=True)
        tests = fixtures()
        process = subprocess.run([java/("java"+suffix),"-cp",temp,"com.tradeevo.strategies.iracs.ValueParity"],
                                 input="\n".join(x for x,_ in tests)+"\n",capture_output=True,text=True,check=True)
        expected = "\n".join(y for _,y in tests)+"\n"
        if process.stdout != expected:
            lines=process.stdout.splitlines()
            raise AssertionError([(x,a,b) for (x,a),b in zip(tests,lines) if a!=b])
        print(len(tests),sha(expected.encode()))
