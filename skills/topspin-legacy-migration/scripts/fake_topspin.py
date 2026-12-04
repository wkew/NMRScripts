"""Recording fake of TopSpin's Jython (xpy) functions, for replaying scripts under CPython.

Use it to check what a legacy or ported Jython script would select, read, write
and dispatch before it reaches TopSpin. It models only the bookkeeping. It does
not process data or emulate command side effects unless you register a handler.

    fake = FakeTopSpin(
        datasets={("whisky", "10", "1", "C:/data"): {"dim": 1, "params": {"P 1": "9.5"}}},
        current=("whisky", "10", "1", "C:/data"),
    )
    fake.run_script("legacy.py", args=["final"])
    print(fake.commands())

Limits:
- The script runs under CPython 3, so it must use the subset common to Jython 2.7
  and Python 3. Java imports, print statements and Jython-only modules will fail.
- Parameter and selection edge cases follow a TopSpin 5.0.0 Processing probe.
  Missing parameters return None unless strict_parameters is enabled for tests.
  A missing experiment under a known name models cancelling the chooser. A missing
  name updates CURDATA while the previous experiment supplies parameter reads.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

WAIT_TILL_DONE = 1
NO_WAIT_TILL_DONE = 0

# Uppercase helpers in TopCmds.py that run the lowercase command. Extend as needed.
COMMAND_MACROS = ("ABS", "APK", "APK0", "APK1", "APKF", "EF", "EFP", "EM", "FP", "FT",
                  "PK", "XF1", "XF2", "XFB", "ZG")

_PARAMETER = re.compile(r"^(?:(status|\d+s?)\s+)?(.+)$", re.IGNORECASE)


class _TopSpinExit(SystemExit):
    """End a replay through the fake's EXIT() function."""


class CommandResult:
    def __init__(self, result):
        self._result = result

    def getResult(self):  # noqa: N802 - TopSpin's name
        return self._result


@dataclass
class FakeTopSpin:
    """``datasets`` maps (name, expno, procno, data directory) to
    ``{"dim": n, "params": {...}, "status": {...}}`` using TopSpin parameter
    syntax for keys, such as "SI", "1 SI", "P 1" or "PLdB 22". Values are strings.
    """

    datasets: dict = field(default_factory=dict)
    current: tuple | None = None
    handlers: dict[str, Callable] = field(default_factory=dict)
    failing_commands: set[str] = field(default_factory=set)
    answers: list = field(default_factory=list)
    strict_parameters: bool = False
    events: list[dict] = field(default_factory=list)
    _parameter_source: tuple | None = field(default=None, init=False, repr=False)

    def __post_init__(self):
        self.datasets = {tuple(map(str, key)): value for key, value in self.datasets.items()}
        for value in self.datasets.values():
            value.setdefault("dim", 1)
            value.setdefault("params", {})
            value.setdefault("status", {})
            value["params"] = {self._key(value, k, False): str(v) for k, v in value["params"].items()}
            value["status"] = {self._key(value, k, True): str(v) for k, v in value["status"].items()}
        if self.current is not None:
            self.current = tuple(map(str, self.current))
            if self.current in self.datasets:
                self._parameter_source = self.current
        self.failing_commands = {c.lower() for c in self.failing_commands}
        self.handlers = {k.lower(): v for k, v in self.handlers.items()}

    # ----- bookkeeping -------------------------------------------------
    def _log(self, op, **details):
        event = {"op": op, "dataset": self.current, **details}
        self.events.append(event)
        return event

    @staticmethod
    def _key(dataset: dict, name: str, status: bool, axis: int = 0):
        match = _PARAMETER.match(name.strip())
        prefix, base = match.group(1), " ".join(match.group(2).upper().split())
        if prefix:
            prefix = prefix.lower()
            if prefix == "status":
                status = True
            else:
                status = status or prefix.endswith("s")
                axis = int(prefix.rstrip("s"))
        if axis == 0:
            axis = dataset["dim"]  # axis 0 means the acquisition axis, Fn
        return status, axis, base

    def _dataset(self):
        if self.current is None:
            raise RuntimeError("No current dataset: CURDATA() would return None")
        source = self.current if self.current in self.datasets else self._parameter_source
        return self.datasets[source]

    def commands(self) -> list[str]:
        return [e["command"] for e in self.events if e["op"] == "XCMD"]

    def writes(self) -> list[tuple]:
        return [(e["dataset"], e["name"], e["value"]) for e in self.events if e["op"] == "PUTPAR"]

    def parameter(self, dataset, name, status=False):
        data = self.datasets[tuple(map(str, dataset))]
        key = self._key(data, name, status)
        return data["status" if key[0] else "params"].get(key)

    # ----- TopSpin Jython API ------------------------------------------
    def CURDATA(self, cmdthread=None):  # noqa: N802
        self._log("CURDATA")
        return None if self.current is None else list(self.current)

    def RE(self, dataset=None, show="y"):  # noqa: N802
        target = tuple(map(str, dataset)) if dataset is not None else self.current
        found = target in self.datasets
        self._log("RE", target=target, found=found)
        if found:
            self.current = self._parameter_source = target
        elif target is not None and not any(
            (key[0], key[3]) == (target[0], target[3]) for key in self.datasets
        ):
            # An unresolved name changes the descriptor, but keeps the loaded parameters.
            self.current = target

    def GETPAR(self, name, axis=0):  # noqa: N802
        return self._get(name, axis, status=False)

    def GETPARSTAT(self, name, axis=0):  # noqa: N802
        return self._get(name, axis, status=True)

    def _get(self, name, axis, status):
        data = self._dataset()
        key = self._key(data, name, status, axis)
        table = data["status" if key[0] else "params"]
        value = table.get(key)
        self._log("GETPAR", name=name, key=key, value=value)
        if value is None and self.strict_parameters:
            raise KeyError(f"Parameter {name!r} (status={key[0]}, F{key[1]}) is not defined in the fake "
                           f"for {self.current}")
        return value

    def PUTPAR(self, name, value):  # noqa: N802
        if not isinstance(value, str):
            self._log("PUTPAR_REJECTED", name=name, value=value)
            raise TypeError("putPar(): 2nd arg can't be coerced to String")
        data = self.datasets[self.current]
        key = self._key(data, name, False)
        data["status" if key[0] else "params"][key] = value
        self._log("PUTPAR", name=name, key=key, value=value)

    def XCMD(self, cmd, wait=WAIT_TILL_DONE, arg=None):  # noqa: N802
        word = cmd.split()[0].lower() if cmd.split() else ""
        if word in self.failing_commands:
            result = -1
        elif word in self.handlers:
            result = self.handlers[word](self, cmd)
        else:
            result = 0
        self._log("XCMD", command=cmd, wait=wait, result=result)
        return CommandResult(None if wait == NO_WAIT_TILL_DONE else result)

    def MSG(self, message="", title=None):  # noqa: N802
        self._log("MSG", message=str(message), title=title)

    def ERRMSG(self, message="", title=None, details=None, modal=0):  # noqa: N802
        self._log("ERRMSG", message=str(message), title=title)

    def _answer(self, op, **details):
        if not self.answers:
            raise RuntimeError(f"{op} needs a scripted answer: pass answers=[...]")
        answer = self.answers.pop(0)
        self._log(op, answer=answer, **details)
        return answer

    def CONFIRM(self, title=None, message=""):  # noqa: N802
        return self._answer("CONFIRM", title=title, message=message)

    def SELECT(self, title=None, message="", buttons=None, mnemonics=None):  # noqa: N802
        return self._answer("SELECT", title=title, message=message)

    def INPUT_DIALOG(self, title=None, header=None, items=None, values=None, comments=None,  # noqa: N802
                     types=None, buttons=None, mnemonics=None, columns=30):
        return self._answer("INPUT_DIALOG", title=title, items=items)

    def SLEEP(self, seconds):  # noqa: N802
        self._log("SLEEP", seconds=seconds)

    def EXIT(self):  # noqa: N802
        self._log("EXIT")
        raise _TopSpinExit(0)

    # ----- running scripts ---------------------------------------------
    def namespace(self, extra: dict | None = None) -> dict:
        api = {name: getattr(self, name) for name in (
            "CURDATA", "RE", "GETPAR", "GETPARSTAT", "PUTPAR", "XCMD", "MSG", "ERRMSG",
            "CONFIRM", "SELECT", "INPUT_DIALOG", "SLEEP", "EXIT")}
        for macro in COMMAND_MACROS:
            api[macro] = (lambda command: lambda *args: self.XCMD(" ".join([command, *map(str, args)])))(
                macro.lower())
        api.update(WAIT_TILL_DONE=WAIT_TILL_DONE, NO_WAIT_TILL_DONE=NO_WAIT_TILL_DONE)
        api.update(extra or {})
        return api

    def run_script(self, path, args=(), extra_globals: dict | None = None) -> dict:
        """Execute a Jython-style script with the fake API injected.

        Returns the script's globals. A call to EXIT() ends the script normally.
        """
        path = Path(path)
        namespace = {"__name__": "__main__", "__file__": str(path), **self.namespace(extra_globals)}
        saved = sys.argv
        sys.argv = [str(path), *map(str, args)]
        try:
            exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), namespace)
        except _TopSpinExit:
            pass
        finally:
            sys.argv = saved
        return namespace
