"""Load the pinned serializer suite inside the annotated cocotb simulation."""

import hashlib
import os
from pathlib import Path


def checked_source(path, digest_variable):
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != os.environ.get(digest_variable):
        raise RuntimeError(f"{path.name} does not match the request's {digest_variable}")
    return source


loader = Path(__file__)
checked_source(loader, "SERIALIZER_LOADER_SHA256")
suite = loader.with_name("test_serializer.py")
# Execute the bytes we hashed, without a second read or a cached .pyc.
exec(compile(checked_source(suite, "SERIALIZER_SUITE_SHA256"), str(suite), "exec"))
