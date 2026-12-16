"""Record repr() of FMA-sensitive CPython math ops for one Python build.

Usage: python fma_probe.py OUT.json PROVIDER PLATFORM REQUESTED_VERSION
Inputs come from the Dec 15-16, 2026 FMA audit (/workspace/fma-src-audit, /workspace/fma-audit).
"""
import cmath
import json
import math
import platform
import sys
import sysconfig

h = float.fromhex
x = 1 + 2.0 ** -30  # #11055

CASES = [
    ("complex div", "(1+3j)/(1+3j)", lambda: (1 + 3j) / (1 + 3j)),
    ("complex div", "(3+1j)/(3+1j)", lambda: (3 + 1j) / (3 + 1j)),
    ("complex div (near DBL_MAX)", "1.0/complex(0x1.0008p+1023, 0x1.ffffffbffffffp+1022)",
     lambda: 1.0 / complex(h("0x1.0008p+1023"), h("0x1.ffffffbffffffp+1022"))),
    ("complex mul", "(0.1+0.3j)*(0.1-0.3j)", lambda: (0.1 + 0.3j) * (0.1 - 0.3j)),
    ("complex mul (#11055)", "complex(x, x)*complex(-x, x), x=1+2**-30",
     lambda: complex(x, x) * complex(-x, x)),
    ("complex square", "complex(1.378e154, 4.47e153)**2", lambda: complex(1.378e154, 4.47e153) ** 2),
    ("float / complex", "1.0/(0.2+0.5j)", lambda: 1.0 / (0.2 + 0.5j)),
    ("complex pow", "(1+2j)**(3+400j)", lambda: (1 + 2j) ** (3 + 400j)),
    ("complex pow", "(2j)**complex(-log2, pi/2)", lambda: (2j) ** complex(-math.log(2.0), math.pi / 2)),
    ("cmath.log", "cmath.log(0.6+0.8j).real", lambda: cmath.log(0.6 + 0.8j).real),
    ("cmath.log", "cmath.log(0.8+0.6j).real", lambda: cmath.log(0.8 + 0.6j).real),
    ("cmath.tanh", "cmath.tanh(0.1+0.8j).real", lambda: cmath.tanh(0.1 + 0.8j).real),
    ("cmath.acos", "cmath.acos(0.1+0.1j).imag", lambda: cmath.acos(0.1 + 0.1j).imag),
    ("cmath.atanh", "cmath.atanh(0.1+1.1j).real", lambda: cmath.atanh(0.1 + 1.1j).real),
    ("math.lgamma", "math.lgamma(1.0000001)", lambda: math.lgamma(1.0000001)),
    ("math.lgamma", "math.lgamma(1+2**-52)", lambda: math.lgamma(1 + 2.0 ** -52)),
    ("math.gamma", "math.gamma(3.3)", lambda: math.gamma(3.3)),
    ("math.log", "math.log(10**403)", lambda: math.log(10 ** 403)),
    ("complex add (control)", "(1+3j)+(2-1j)", lambda: (1 + 3j) + (2 - 1j)),
    ("math.hypot (control)", "math.hypot(3.0, 4.0)", lambda: math.hypot(3.0, 4.0)),
    ("math.fsum (control)", "math.fsum([0.1] * 10)", lambda: math.fsum([0.1] * 10)),
]


def run(f):
    try:
        return repr(f())
    except Exception as e:
        return type(e).__name__


def main():
    out_path, provider, plat, requested = sys.argv[1:5]
    meta = {
        "provider": provider,
        "platform": plat,
        "requested_python": requested,
        "status": "ok",
        "python_version": platform.python_version(),
        "sys_version": sys.version.replace("\n", " "),
        "sys_platform": sys.platform,
        "machine": platform.machine(),
        "compiler": platform.python_compiler(),
        "CC": sysconfig.get_config_var("CC"),
    }
    results = [{"op": op, "input": inp, "result": run(f)} for op, inp, f in CASES]
    with open(out_path, "w") as fh:
        json.dump({"meta": meta, "results": results}, fh, indent=1)
    print(provider, plat, meta["sys_version"], meta["machine"])
    for r in results:
        print(f"{r['op']:28} {r['input']:52} => {r['result']}")


if __name__ == "__main__":
    main()
