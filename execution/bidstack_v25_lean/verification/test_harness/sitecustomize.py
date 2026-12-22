"""Keep repository test scratch separate from frozen evidence."""
import os
import sys
import tempfile
base = os.path.normcase(os.path.abspath(os.environ["WAVE3_REPO"]))
scratch = os.path.normcase(os.path.abspath(os.environ["WAVE3_TEST_ROOT"]))
allowed = [os.path.normcase(os.path.abspath(p)) for p in os.environ["WAVE3_ALLOWED"].split(os.pathsep)]
original_mkdtemp = tempfile.mkdtemp

def owned_mkdtemp(suffix=None,prefix=None,dir=None):
    if dir and os.path.normcase(os.path.abspath(os.fsdecode(dir))) == base:
        dir = scratch
    return original_mkdtemp(suffix=suffix,prefix=prefix,dir=dir)

def guard(event, args):
    if event == "open":
        if not args[2] & (os.O_WRONLY|os.O_RDWR|os.O_TRUNC|os.O_APPEND|os.O_CREAT):
            return
        files = [args[0]]
    elif event in ("os.remove","os.mkdir","os.rmdir","os.utime","os.chmod","os.rename","os.link","os.symlink"):
        files = args[:2] if event in ("os.rename","os.link","os.symlink") else args[:1]
    else:
        return
    for value in files:
        if isinstance(value,(str,bytes,os.PathLike)):
            name = os.path.normcase(os.path.abspath(os.fsdecode(value)))
            if name == base or name.startswith(base + os.sep):
                if not any(name == root or name.startswith(root + os.sep) for root in allowed):
                    if event == "os.mkdir" and os.path.isdir(name):
                        continue
                    raise PermissionError("Repository write outside isolated test scratch " + name)
tempfile.mkdtemp = owned_mkdtemp
sys.addaudithook(guard)
with open(os.path.join(scratch,"active_"+str(os.getpid())),"wb") as mark:
    mark.write(b"isolated")
