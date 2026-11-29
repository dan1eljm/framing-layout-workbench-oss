"""Raw extraction. Structural meaning is deliberately left to the provider."""
import itertools
import json
import sys
import os
import subprocess

import pymupdf as fitz


def metadata(page):
    rotation = page.rotation
    width, height = page.rect.width, page.rect.height
    rotation_matrix = list(page.rotation_matrix)
    # PyMuPDF exposes a different transformation on rotated, cropped pages.
    # Read the unrotated transform on this temporary in-memory document.
    if rotation:
        page.set_rotation(0)
    return {'page': page.number+1, 'printed_label': page.get_label(), 'width': width,
            'height': height, 'rotation': rotation, 'media_box': list(page.mediabox),
            'crop_box': list(page.cropbox), 'rotation_matrix': rotation_matrix,
            'pdf_to_page': list(page.transformation_matrix)}


def main(path, operation, number, options):
    if sys.platform.startswith('linux'):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (900 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (20, 22))
    with fitz.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or not 1 <= len(doc) <= 1500:
            raise ValueError('Unsupported document')
        if operation == 'inventory':
            return [metadata(page) for page in doc]
        if not 1 <= number <= len(doc):
            raise ValueError('Invalid page')
        page = doc[number-1]
        if operation in ('render','ocr'):
            region = options.get('region', [0, 0, 1, 1])
            x0, y0, x1, y1 = region
            if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
                raise ValueError('Invalid crop')
            w, h = page.rect.width, page.rect.height
            clip = fitz.Rect(w*x0, h*y0, w*x1, h*y1)
            scale = min(8, options.get('size', 1400) / max(clip.width, clip.height))
            pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip,
                                     alpha=False, annots=True)
            image = pixmap.tobytes('png')
            if operation == 'render':
                sys.stdout.buffer.write(image)
                return
            native = page.get_text('words', clip=clip * page.derotation_matrix)
            if native:
                return {'status':'native-text-available', 'crop':region}
            result = subprocess.run(['tesseract','stdin','stdout','-l','eng','tsv'],
                                    input=image,capture_output=True,check=True,timeout=12,
                                    env={**os.environ,'OMP_THREAD_LIMIT':'1'})
            return {'status':'unverified', 'crop':region,'space':'pixels in rotated crop',
                    'width':pixmap.width,'height':pixmap.height,'scale':scale,
                    'pixel_origin':[pixmap.x,pixmap.y],
                    'tsv':result.stdout.decode('utf-8','replace')[:120000]}
        if operation == 'search':
            query = options['query'].casefold()
            return [{'page': p.number+1, 'snippet': p.get_text()[:240]}
                    for p in itertools.islice(doc, 0, min(len(doc), 50)) if query in p.get_text().casefold()]
        offset = options.get('offset', 0)
        if operation == 'text':
            entries = page.get_text('words', sort=False)
        elif operation == 'vectors':
            entries = page.get_drawings()
        elif operation == 'annotations':
            entries = [{'rect': list(a.rect), 'type': a.type, 'info': a.info} for a in page.annots()]
        else:
            raise ValueError('Invalid operation')
        return {'space': 'unrotated page points, top-left, apply page rotation_matrix for rendering',
                'offset': offset, 'total': len(entries), 'items': entries[offset:offset+200]}


if __name__ == '__main__':
    try:
        output = main(sys.argv[1], sys.argv[2], int(sys.argv[3]), json.loads(sys.argv[4]))
        if output is not None:
            print(json.dumps(output, default=lambda value: list(value)))
    except Exception:
        sys.exit(1)
