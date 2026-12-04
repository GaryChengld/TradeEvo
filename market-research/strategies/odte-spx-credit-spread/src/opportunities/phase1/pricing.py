"""Compile and call the unmodified production pricing classes in batches."""

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess

PRICING = Path("tradeevo-app/src/main/java/com/tradeevo/pricing")
CONFIG = Path("config/pricing-models.json")
CLASSES = (
    "BlackScholes", "BlackScholesParams", "Inputs", "NormalDistribution",
    "OptionType", "ParamKind", "SpreadDirection", "TimeParams",
    "ZeroDteOptionPricer", "ZeroDteTime",
)
PARAMS = (
    "ivMultiplier", "vixRef", "multiplierMin", "multiplierMax", "timeSlope",
    "putSkew", "callSkew", "skew", "rate", "dividend",
)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def jackson_classpath():
    override = os.environ.get("TRADEEVO_JACKSON_CLASSPATH")
    if override:
        jars = [Path(item).resolve(strict=True) for item in override.split(os.pathsep)]
    else:
        cache = Path.home() / ".m2/repository/com/fasterxml/jackson/core"
        jars = [cache / artifact / version / f"{artifact}-{version}.jar" for artifact, version in (
            ("jackson-annotations", "2.21"), ("jackson-core", "2.21.4"), ("jackson-databind", "2.21.4"),
        )]
    if not all(jar.is_file() and jar.suffix == ".jar" for jar in jars):
        raise ValueError("existing Jackson jars are required; use the Maven cache or TRADEEVO_JACKSON_CLASSPATH")
    return jars


class Calculator:
    def __init__(self, repository, build):
        self.build = build
        java_home = os.environ.get("JAVA_HOME")
        self.java = str(Path(java_home) / "bin/java") if java_home else "java"
        javac = str(Path(java_home) / "bin/javac") if java_home else "javac"
        jars = jackson_classpath()
        self.dependency_fingerprints = {jar.name: sha256(jar.read_bytes()).hexdigest() for jar in jars}
        self.classpath = os.pathsep.join(map(str, [build, *jars]))
        files = [PRICING / f"{name}.java" for name in CLASSES] + [CONFIG]
        self.revision = git(repository, "log", "-1", "--format=%H", "HEAD", "--",
                            *(path.as_posix() for path in files))
        self.fingerprints = {}
        for path in files:
            committed = subprocess.check_output(
                ["git", "-C", str(repository), "show", f"HEAD:{path.as_posix()}"])
            checkout = (repository / path).read_bytes().replace(b"\r\n", b"\n")
            if checkout != committed:
                raise ValueError(f"calculator source differs from committed file: {path}")
            self.fingerprints[path.as_posix()] = sha256(committed).hexdigest()
        settings = json.loads((repository / CONFIG).read_bytes())
        self.parameters = settings["models"]["black-scholes"]
        self.time = settings["time"]
        build.mkdir()
        compiler = subprocess.run(
            [javac, "-encoding", "UTF-8", "-cp", self.classpath, "-d", str(build),
             str(Path(__file__).with_name("PricingBridge.java")),
             *(str(repository / path) for path in files if path.suffix == ".java")],
            capture_output=True, text=True,
        )
        if compiler.returncode:
            raise ValueError(f"existing calculator compilation failed: {compiler.stderr.strip()}")
        self.java_version = subprocess.run([self.java, "-version"], capture_output=True, check=True, text=True).stderr

    def price(self, requests, opened, close):
        if not requests:
            return {}
        header = [opened, close, self.time["tradingDaysPerYear"], self.time["sessionMinutes"],
                  *(self.parameters[name] for name in PARAMS)]
        lines = [",".join(map(str, header))]
        lines.extend(",".join(map(str, request)) for request in requests)
        result = subprocess.run(
            [self.java, "-cp", self.classpath, "PricingBridge"], input="\n".join(lines) + "\n",
            check=True, text=True, capture_output=True,
        )
        prices = list(map(float, result.stdout.splitlines()))
        if len(prices) != len(requests) or any(not math.isfinite(price) or price < 0 for price in prices):
            raise ValueError("calculator returned an invalid price batch")
        return dict(zip(requests, prices, strict=True))


def strikes(spot, direction, distance, width, step):
    if direction == "PUT":
        short = math.floor((spot - distance) / step) * step
        return short, short - width
    short = math.ceil((spot + distance) / step) * step
    return short, short + width


def bounded(value, width):
    return min(width, max(0, value))
