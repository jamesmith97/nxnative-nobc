#!/usr/bin/env python3
# Pack an extracted RomFS folder into one image file the host reads in place of the folder (hle_fs.c, "RomFS image"): DM_ROMFS may name the image instead of a folder.
# One file instead of hundreds of thousands copies to an iPhone at full speed (Tears of the Kingdom's 304,000 files ran the phone's file service out of open files), and the host
# keeps one descriptor open for the whole RomFS.
# Layout (little-endian):
#   header  32 bytes: magic "DMROMFS1", u64 index offset, u64 index size, u64 entry count
#   data    each file's bytes, one after another
#   index   entry count entries of 24 bytes: u64 a, u64 b, u32 name offset, u16 name length, u8 type (0 directory, 1 file), u8 flags
#           a directory: a = its first child's entry, b = its number of children; a file: a = data offset in the image, b = size
#           flags: 0, or 1 on a file that failed the NCA's hash check and was written as read (nx_extract --allow-damaged; the host names it in its log)
#           then the names, one pool. Entry 0 is the root (empty name). Each directory's children are consecutive entries sorted by name (bytes), so a lookup is a
#           binary search per path component; directories are numbered breadth-first.
# The index comes last, so a copy cut off partway has no valid index (the header points past the end of the file) and the host refuses it.
# Names are the guest names: a host name chosen on a case collision (.dm-case-N) is replaced by the one in its xattr, as hle_fs.c's guest_name does.
# Usage: romfs_image.py [--reuse] <RomFS folder> <out image>   (written to <out>.part, renamed at the end)
# --reuse checks the source tree's names and file metadata, the packer's version and the image's identity before keeping a previous image.
import argparse, hashlib, json, os, stat, struct, subprocess
from pathlib import Path

MAGIC = b'DMROMFS1'
HEAD = struct.Struct('<8sQQQ')
ENT = struct.Struct('<QQIHBB')
GUEST_NAME = 'org.d2rmobile.guest-name'
ARTIFACTS = {b'.listing'}


def guest(parent, name):
    if not name.startswith('.dm-case-'): return name
    r = subprocess.run(['xattr', '-p', GUEST_NAME, os.path.join(parent, name)], capture_output=True, text=True)
    return r.stdout.rstrip('\n') if r.returncode == 0 else name


def _checked_kind(path):
    """Return a source entry's kind without following symlinks."""
    mode = os.lstat(path).st_mode
    if stat.S_ISLNK(mode):
        raise ValueError(f'RomFS source contains a symlink: {path}')
    if stat.S_ISDIR(mode): return True
    if stat.S_ISREG(mode): return False
    raise ValueError(f'RomFS source contains a non-regular file: {path}')


def children(path):
    if not stat.S_ISDIR(os.lstat(path).st_mode):
        raise ValueError(f'RomFS source directory changed or is not a directory: {path}')
    out = []
    with os.scandir(path) as it:
        for e in it:
            if e.is_symlink():
                raise ValueError(f'RomFS source contains a symlink: {e.path}')
            isdir = _checked_kind(e.path)
            name = guest(path, e.name).encode()
            if isdir or name not in ARTIFACTS: out.append((name, e.path, isdir))
    out.sort()
    return out


def entries(src):
    if not _checked_kind(src):
        raise ValueError(f'RomFS source is not a directory: {src}')
    ents = [[b'', src, True, 0, 0]]
    i = 0
    while i < len(ents):
        name, path, isdir, _, _ = ents[i]
        if isdir:
            kids = children(path)
            ents[i][3], ents[i][4] = len(ents), len(kids)
            ents.extend([n, p, d, 0, 0] for n, p, d in kids)
        i += 1
    return ents


def file_identity(path):
    # lstat is intentional: following a symlink would let cache identity escape the source tree.
    s = os.lstat(path)
    if stat.S_ISLNK(s.st_mode):
        raise ValueError(f'RomFS source contains a symlink: {path}')
    if not (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)):
        raise ValueError(f'RomFS source contains a non-regular file: {path}')
    return [s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def source_digest(src, ents):
    h = hashlib.sha256(Path(__file__).read_bytes())
    h.update(os.fsencode(os.path.realpath(src)) + b'\0')
    for name, path, isdir, _, _ in ents:
        h.update(struct.pack('<I?', len(name), isdir)); h.update(name)
        h.update(json.dumps(file_identity(path)).encode() + b'\0')
    return h.hexdigest()


def reusable(dst, digest):
    try: return json.loads(Path(dst + '.inputs.json').read_text()) == {'source': digest, 'image': file_identity(dst)}
    except (OSError, ValueError): return False


def layout(ents, end):
    """The header and the index (entries, then the name pool) of an image of ents whose files' a and b are filled in."""
    pool, idx = bytearray(), bytearray()
    for name, _, isdir, a, b in ents:
        idx += ENT.pack(a, b, len(pool), len(name), 0 if isdir else 1, 0); pool += name
    idx += pool
    return HEAD.pack(MAGIC, end, len(idx), len(ents)), bytes(idx)


def write(ents, dst, copy):
    part = dst + '.part'
    with open(part, 'wb') as out:
        out.write(b'\0' * HEAD.size)
        off = HEAD.size
        for e in ents:
            if e[2]: continue
            e[3], e[4] = off, copy(e[1], out); off += e[4]
        head, idx = layout(ents, off)
        out.write(idx)
        out.seek(0); out.write(head)
    return part


def stamp(dst, digest, image):
    Path(dst + '.inputs.json.part').write_text(json.dumps({'source': digest, 'image': image}))
    os.replace(dst + '.inputs.json.part', dst + '.inputs.json')


def publish(part, dst, digest):
    os.replace(part, dst)
    stamp(dst, digest, file_identity(dst))


def copy_file(path, out):
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError(f'RomFS source is not a regular file: {path}')
        n = 0
        while b := f.read(8 << 20):
            out.write(b); n += len(b)
    return n


def replace_file(image, key, data):
    """Replace a file in a private copy of a RomFS image. Keep every other file at its original offset."""
    _, _, name, length, kind, flags = image.entry(key)
    if not kind or flags:
        raise ValueError('RomFS replacement needs an intact file')
    index = bytearray(image.index)
    end = image.stat.st_size - len(index)
    ENT.pack_into(index, key * ENT.size, end, len(data), name, length, kind, flags)
    with open(image.path, 'r+b') as out:
        out.seek(end); out.write(data); out.write(index)
        out.seek(0); out.write(HEAD.pack(MAGIC, end + len(data), len(index), image.count))


def pack(src, dst, reuse=False):
    src, dst = os.fspath(src), os.fspath(dst)
    ents = entries(src)
    digest = source_digest(src, ents)
    if reuse and reusable(dst, digest): return len(ents)
    part = dst + '.part'
    try:
        write(ents, dst, copy_file)
        if source_digest(src, entries(src)) != digest:
            raise RuntimeError('RomFS changed while packing; run the packer again when its files are stable')
        publish(part, dst, digest)
    except BaseException:
        for stale in (part, dst + '.inputs.json.part'):
            try: Path(stale).unlink(missing_ok=True)
            except OSError: pass
        raise
    return len(ents)


def read_index(img):
    with open(img, 'rb') as f:
        magic, ioff, isz, n = HEAD.unpack(f.read(HEAD.size))
        assert magic == MAGIC
        f.seek(ioff); raw = f.read(isz)
    pool = raw[n * ENT.size:]
    e = [ENT.unpack_from(raw, k * ENT.size) for k in range(n)]
    out, todo = {}, [(0, '')]
    while todo:
        k, path = todo.pop()
        a, b, no, nl, t, _ = e[k]
        if t == 0:
            if path: out[path] = (True, 0, 0)
            todo.extend((c, (path + '/' if path else '') + pool[e[c][2]:e[c][2] + e[c][3]].decode()) for c in range(a, a + b))
        else: out[path] = (False, a, b)
    return out


FORMAT_HEADS = {'.zs': ((b'\x28\xb5\x2f\xfd', b'\xff\xff\xff\xff'), (b'\x50\x2a\x4d\x18', b'\xf0\xff\xff\xff'))}


def format_mismatches(img, progress=None):
    files = sorted((off, size, p) for p, (d, off, size) in read_index(img).items() if not d and size and os.path.splitext(p)[1].lower() in FORMAT_HEADS)
    bad = []
    with open(img, 'rb') as f:
        for k, (off, size, p) in enumerate(files):
            if progress and not k % 4096: progress(k, len(files))
            f.seek(off); head = f.read(min(size, 4))
            if not any(len(head) == 4 and all(h & m == w & m for h, w, m in zip(head, want, mask)) for want, mask in FORMAT_HEADS[os.path.splitext(p)[1].lower()]):
                bad.append((p, size, head))
    return bad


ID_MAGIC = 'DMROMFSID1'
_FNV_OFFSET, _FNV_PRIME, _MASK = 0xcbf29ce484222325, 0x100000001b3, (1 << 64) - 1


def _clean(text):
    return ''.join(c if c.isalnum() or c in '._-+' else '_' for c in str(text)) or '-'


def identity(img, title='', version='', build=''):
    size = os.path.getsize(img)
    with open(img, 'rb') as f:
        head = f.read(HEAD.size)
        if len(head) != HEAD.size: raise ValueError(f'not a RomFS image: {img}')
        magic, ioff, isz, _ = HEAD.unpack(head)
        if magic != MAGIC or ioff < HEAD.size or ioff > size or isz != size - ioff: raise ValueError(f'incomplete or invalid RomFS image: {img}')
        # Match romfs_id_of_image() in dm/host/romfs_identity.h:
        # hash the 32-byte header first, then the index in little-endian 64-bit words.
        h, rest = _FNV_OFFSET, b''
        for word in struct.unpack('<4Q', head):
            h = ((h ^ word) * _FNV_PRIME) & _MASK
        f.seek(ioff)
        left = isz
        while left:
            chunk = f.read(min(left, 8 << 20))
            if not chunk: raise ValueError(f'incomplete RomFS image: {img}')
            left -= len(chunk)
            chunk = rest + chunk
            keep = len(chunk) % 8 if left else 0
            rest = chunk[len(chunk) - keep:]; chunk = chunk[:len(chunk) - keep]
            if not left and len(chunk) % 8: chunk += b'\0' * (8 - len(chunk) % 8)
            words = struct.unpack(f'<{len(chunk) // 8}Q', chunk) if chunk else ()
            for word in words: h = ((h ^ word) * _FNV_PRIME) & _MASK
    return f'{ID_MAGIC} title={_clean(title)} version={_clean(version)} build={_clean(build)} size={size} index={h:016x}'


def parse_identity(text):
    if not isinstance(text, str) or not text or '\r' in text or '\0' in text:
        raise ValueError('invalid identity line')
    line = text[:-1] if text.endswith('\n') else text
    if not line or '\n' in line or line != line.strip() or '\t' in line:
        raise ValueError('invalid identity line')
    parts = line.split(' ')
    if len(parts) != 6 or parts[0] != ID_MAGIC or any(not p for p in parts):
        raise ValueError('invalid identity fields')
    d = {}
    for part in parts[1:]:
        if part.count('=') != 1:
            raise ValueError('invalid identity field')
        key, value = part.split('=', 1)
        if key not in {'title', 'version', 'build', 'size', 'index'} or key in d or not value:
            raise ValueError('unknown, duplicate or empty identity field')
        d[key] = value
    if set(d) != {'title', 'version', 'build', 'size', 'index'}:
        raise ValueError('identity line is missing required fields')
    if not d['size'].isascii() or not d['size'].isdecimal() or int(d['size']) <= 0:
        raise ValueError('invalid identity size')
    if len(d['index']) != 16 or any(c not in '0123456789abcdef' for c in d['index']):
        raise ValueError('invalid identity index')
    d['size'] = int(d['size'])
    return d


def same_identity(a, b):
    x, y = parse_identity(a), parse_identity(b)
    return (x['size'], x['index']) == (y['size'], y['index'])


if __name__ == '__main__':
    import sys
    if sys.argv[1:2] == ['--identity']:
        try: print(identity(*sys.argv[2:6]))
        except (OSError, ValueError, TypeError) as e: sys.exit(f'[RED] {e}')
        sys.exit(0)
    ap = argparse.ArgumentParser(description='Pack an indexed RomFS image')
    ap.add_argument('--reuse', action='store_true', help='reuse only while source, packer and image are unchanged')
    ap.add_argument('source'); ap.add_argument('image')
    args = ap.parse_args()
    n = pack(args.source, args.image, reuse=args.reuse)
    print(f'{args.image}: {n} entries, {os.path.getsize(args.image)} bytes')
