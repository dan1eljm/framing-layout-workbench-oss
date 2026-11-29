"""Bounded local PDF operations in a child process. Source bytes stay immutable."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

MAX_BYTES = 80 * 1024 * 1024


class PdfError(ValueError):
    pass


def perform(path, action, page=1, **options):
    try:
        result = subprocess.run(
            [sys.executable, '-m', 'workbench.pdf_worker', str(path), action, str(page), json.dumps(options)],
            capture_output=True, timeout=25,
            env={key: os.environ[key] for key in ('PATH', 'SYSTEMROOT', 'LANG') if key in os.environ},
        )
    except subprocess.TimeoutExpired as exc:
        raise PdfError('PDF operation exceeded the time limit') from exc
    if result.returncode:
        raise PdfError('PDF is invalid, encrypted, unsupported, or exceeded processing limits')
    return result.stdout if action == 'render' else json.loads(result.stdout)


def store(folder, data):
    if len(data) > MAX_BYTES or not data.startswith(b'%PDF-'):
        raise PdfError('Upload a PDF under 80 MiB')
    digest = hashlib.sha256(data).hexdigest()
    target = folder / f'{digest}.pdf'
    with tempfile.NamedTemporaryFile(dir=folder, suffix='.pdf') as temp:
        temp.write(data)
        temp.flush()
        info = perform(Path(temp.name), 'inventory')
        if not target.exists():
            os.link(temp.name, target)
    return digest, info
