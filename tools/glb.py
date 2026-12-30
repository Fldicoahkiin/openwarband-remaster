"""Reads the meshes of a GLB that a stranger made. Counts and sizes are checked before anything is unpacked."""

import json
import struct

import numpy as np

MOST_BYTES = 8 * 1024 * 1024
MOST_JSON = 2 * 1024 * 1024
MOST_CORNERS = 3_000_000
# For the whole file, however many pieces it is divided into.
MOST_UNPACKED = 128 * 1024 * 1024
MOST_NUMBERS = 32_000_000
MOST = {"nodes": 64, "meshes": 16, "materials": 64, "accessors": 512, "bufferViews": 512, "buffers": 2, "images": 64, "animations": 64, "skins": 64, "cameras": 64}
KINDS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
MESHOPT = "EXT_meshopt_compression"
UNDERSTOOD = {"KHR_mesh_quantization", MESHOPT}


class Bad(Exception):
    """Something the file must not have, in English and in Chinese."""


def need(true, english, chinese):
    if not true: raise Bad(english, chinese)


def broken(what): return Bad(f"the file is damaged: {what}", f"文件坏了：{what}")


def number(value, most, least=0):
    if type(value) is not int or not least <= value <= most: raise broken(f"{str(value)[:40]} is not a number from {least} to {most}")
    return value


# The compression is described in the extension EXT_meshopt_compression of glTF.
def unpack_attributes(data, count, stride):
    if stride % 4 or not 4 <= stride <= 256: raise broken("vertex size")
    if len(data) < 1 + stride or data[0] != 0xA0: raise broken("vertex data")
    out = np.empty((count, stride), np.uint8)
    last = np.frombuffer(data, np.uint8, stride, len(data) - stride)
    at, end = 1, len(data) - max(stride, 32)
    block = min(8192 // stride & ~15, 256)
    raw = np.frombuffer(data, np.uint8)
    for start in range(0, count, block):
        size = min(block, count - start)
        groups = (size + 15) // 16
        deltas = np.zeros((stride, groups * 16), np.uint8)
        for k in range(stride):
            head, row = at, deltas[k]
            at += (groups + 3) // 4
            if at > end: raise broken("vertex data is cut off")
            for g in range(groups):
                mode = data[head + g // 4] >> g % 4 * 2 & 3
                if mode == 0: continue
                if mode == 3:
                    if at + 16 > end: raise broken("vertex data is cut off")
                    row[g * 16:g * 16 + 16] = raw[at:at + 16]
                    at += 16
                    continue
                bits, packed = (2, 4) if mode == 1 else (4, 8)
                if at + packed > end: raise broken("vertex data is cut off")
                values = int.from_bytes(data[at:at + packed], "big")
                at += packed
                top = (1 << bits) - 1
                for i in range(16):
                    value = values >> (15 - i) * bits & top
                    if value == top:
                        if at >= end: raise broken("vertex data is cut off")
                        value = data[at]
                        at += 1
                    row[g * 16 + i] = value
        deltas = (deltas >> 1) ^ -(deltas & 1).astype(np.uint8)
        rows = np.cumsum(deltas[:, :size], axis=1, dtype=np.uint8).T + last
        out[start:start + size] = rows
        last = rows[-1]
    if at != end: raise broken("vertex data has the wrong length")
    return out


def unpack_triangles(data, count):
    if count % 3 or len(data) < 17 + count // 3 or data[0] not in (0xE0, 0xE1): raise broken("triangle data")
    near = 13 if data[0] == 0xE1 else 15
    edges, corners, edge, corner = [(0, 0)] * 16, [0] * 16, 0, 0
    at, end = 1 + count // 3, len(data) - 16
    after = last = 0
    out = []

    def far():
        nonlocal at, last
        value = 0
        for shift in range(0, 35, 7):
            byte = data[at]
            at += 1
            value |= (byte & 127) << shift
            if byte < 128: break
        last = last + (value >> 1 ^ -(value & 1)) & 0xFFFFFFFF
        return last

    for code in data[1:1 + count // 3]:
        if at > end: raise broken("triangle data is cut off")
        if code < 0xF0:
            a, b = edges[edge - 1 - (code >> 4) & 15]
            low = code & 15
            if 0 < low < near: c = corners[corner - 1 - low & 15]
            else:
                if low == 0:
                    c = after
                    after += 1
                elif low == 15: c = far()
                else: c = last = last + (low - (low ^ 3)) & 0xFFFFFFFF
                corners[corner] = c
                corner = corner + 1 & 15
            fresh = ((c, b), (a, c))
        else:
            if code < 0xFE: picks = (0, data[end + (code & 15)] >> 4, data[end + (code & 15)] & 15)
            else:
                picks = (0 if code == 0xFE else 15, data[at] >> 4, data[at] & 15)
                if data[at] == 0: after = 0
                at += 1
            # A corner is the next new one, one of the last fifteen, or written out in full.
            ahead, values = corner, []
            for place, pick in enumerate(picks):
                if pick == 0:
                    values.append(after)
                    after += 1
                elif pick < 15 or code < 0xFE: values.append(corners[ahead - pick & 15])
                else: values.append(None)
            values = [far() if value is None else value for value in values]
            for pick, value in zip(picks, values):
                if pick == 0 or pick == 15 and code >= 0xFE:
                    corners[corner] = value
                    corner = corner + 1 & 15
            a, b, c = values
            fresh = ((b, a), (c, b), (a, c))
        for pair in fresh:
            edges[edge] = pair
            edge = edge + 1 & 15
        out += (a, b, c)
    if at != end: raise broken("triangle data has the wrong length")
    return np.array(out, np.uint32)


class File:
    def __init__(self, path):
        size = path.stat().st_size
        need(size <= MOST_BYTES, f"{path.name} has {size / 1e6:.1f} MB, and 8 is the most. Use fewer triangles, or compress it with kit.save.",
             f"{path.name} 有 {size / 1e6:.1f} MB，最多 8 MB。减少面数，或者用 kit.save 压缩。")
        data = path.read_bytes()
        if len(data) < 20 or data[:4] != b"glTF": raise broken("this is not a GLB")
        version, _, length, kind = struct.unpack("<4I", data[4:20])
        if version != 2 or kind != 0x4E4F534A or length > MOST_JSON or 20 + length > len(data): raise broken("header")
        try: self.tree = json.loads(data[20:20 + length])
        except (ValueError, RecursionError): raise broken("the description is not JSON") from None
        if type(self.tree) is not dict: raise broken("the description is not an object")
        rest = data[20 + length:]
        self.data = b""
        if len(rest) >= 8:
            size, kind = struct.unpack("<2I", rest[:8])
            if kind != 0x004E4942 or size > len(rest) - 8: raise broken("binary part")
            self.data = rest[8:8 + size]
        self.views = {}
        self.corners = self.unpacked = self.numbers = 0
        for name, most in MOST.items():
            things = self.tree.setdefault(name, [])
            if type(things) is not list or any(type(thing) is not dict for thing in things): raise broken(name)
            need(len(things) <= most, f"The file has {len(things)} {name}, and {most} is the most.", f"文件里有 {len(things)} 个 {name}，最多 {most} 个。")
        used = self.tree.get("extensionsRequired", [])
        if type(used) is not list: raise broken("extensionsRequired")
        for name in used:
            need(name in UNDERSTOOD, f"{str(name)[:60]} is not accepted here. Export with kit.save from tools/kit.py, or as a plain GLB without Draco.",
                 f"这里不收 {str(name)[:60]}。用 tools/kit.py 的 kit.save 导出，或者导出不带 Draco 的普通 GLB。")

    def pick(self, name, index):
        things = self.tree[name]
        return things[number(index, len(things) - 1)]

    def room(self, size, numbers=0):
        """Counts what is about to be unpacked, and stops before the sum for the whole file gets too large."""
        self.unpacked += size
        self.numbers += numbers
        need(self.unpacked <= MOST_UNPACKED and self.numbers <= MOST_NUMBERS, "The file becomes too large when it is unpacked. Use fewer triangles.", "文件解开以后太大。减少面数。")

    def view(self, index):
        if index in self.views: return self.views[index]
        view = self.pick("bufferViews", index)
        packed = view.get("extensions", {}).get(MESHOPT) if type(view.get("extensions", {})) is dict else None
        if packed is not None and type(packed) is not dict: raise broken("compressed data")
        source = packed or view
        number(source.get("buffer", 0), 0)
        start, length = number(source.get("byteOffset", 0), len(self.data)), number(source.get("byteLength"), len(self.data))
        self.room(length)
        data = self.data[start:start + length]
        if len(data) != length: raise broken("data is cut off")
        stride = number(source.get("byteStride", 0), 256)
        if packed:
            count = number(packed.get("count"), MOST_CORNERS * 3, 1)
            self.room(count * stride)
            if packed.get("mode") == "TRIANGLES":
                if stride not in (2, 4): raise broken("triangle size")
                data = unpack_triangles(data, count).astype(f"<u{stride}").tobytes()
            elif packed.get("mode") == "ATTRIBUTES":
                raw = unpack_attributes(data, count, stride)
                how = packed.get("filter", "NONE")
                if how == "EXPONENTIAL":
                    words = np.ascontiguousarray(raw).view("<i4")
                    raw = np.ldexp((words << 8 >> 8).astype(np.float32), words >> 24).astype("<f4")
                elif how != "NONE": raise Bad(f"The compression filter {str(how)[:20]} is not accepted here. Export with kit.save.", f"这里不收压缩方式 {str(how)[:20]}。用 kit.save 导出。")
                data = raw.tobytes()
            else: raise broken("compression mode")
        self.views[index] = data, stride
        return self.views[index]

    def values(self, index, kinds, width):
        """The numbers of an accessor, one row for each entry."""
        accessor = self.pick("accessors", index)
        if "sparse" in accessor: raise broken("sparse data is not accepted")
        kind = accessor.get("componentType")
        if kind not in kinds or WIDTHS.get(accessor.get("type")) != width: raise broken("type of data")
        count, dtype = number(accessor.get("count"), MOST_CORNERS * 3, 1), np.dtype(KINDS[kind])
        self.room(0, count * width)
        data, stride = self.view(accessor.get("bufferView"))
        stride = stride or dtype.itemsize * width
        if stride < dtype.itemsize * width: raise broken("distance between entries")
        start = number(accessor.get("byteOffset", 0), len(data))
        if start + stride * (count - 1) + dtype.itemsize * width > len(data): raise broken("data is cut off")
        out = np.ndarray((count, width), dtype, data, start, (stride, dtype.itemsize))
        if kind == 5126:
            if not np.isfinite(out).all(): raise broken("some coordinates are not numbers")
            return out.astype(np.float64)
        if accessor.get("normalized"): return np.maximum(out / np.iinfo(dtype).max, -1)
        return out.astype(np.float64) if width > 1 else out[:, 0].astype(np.int64)

    def placing(self, node):
        """Scale, turn and move of a node as one matrix."""
        def numbers(name, default):
            value = node.get(name, default)
            if type(value) is not list or len(value) != len(default) or any(type(v) not in (int, float) or abs(v) > 1e6 for v in value): raise broken(name)
            return np.array(value, float)
        if "matrix" in node: return numbers("matrix", [0] * 16).reshape(4, 4).T
        x, y, z, w = numbers("rotation", [0, 0, 0, 1])
        turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        out = np.eye(4)
        out[:3, :3] = turn * numbers("scale", [1, 1, 1])
        out[:3, 3] = numbers("translation", [0, 0, 0])
        return out

    def meshes(self):
        """Every node that draws something: name, points, normals, uvs, triangles and the material of each triangle.
        Points are turned to the axes of Blender: front is -Y, Z is up."""
        nodes = self.tree["nodes"]
        for node in nodes:
            if "mesh" not in node: continue
            need(not node.get("children") and not any(nodes.index(node) in other.get("children", []) for other in nodes),
                 "Meshes must not be inside of one another or of an empty. Clear the parents (Alt+P) and export again.",
                 "网格不能放在别的物体或空物体下面。清除父级（Alt+P）再导出。")
            pieces = self.pick("meshes", node["mesh"]).get("primitives")
            if type(pieces) is not list or not 1 <= len(pieces) <= 64: raise broken("primitives")
            parts, base = [], 0
            for piece in pieces:
                if type(piece) is not dict or type(piece.get("attributes")) is not dict: raise broken("primitives")
                need(piece.get("mode", 4) == 4 and "indices" in piece, "Only triangles are accepted. Delete loose edges and points.", "只收三角形。删掉散落的边和点。")
                has = piece["attributes"]
                for name, english, chinese in (("NORMAL", "normals", "法线"), ("TEXCOORD_0", "UVs", "UV")):
                    need(name in has, f"The mesh has no {english}. Turn them on in the export settings, or use kit.save.", f"网格没有{chinese}。在导出设置里打开，或者用 kit.save。")
                points = self.values(has.get("POSITION"), (5126, 5122, 5123, 5120, 5121), 3)
                normals = self.values(has["NORMAL"], (5126, 5122, 5120), 3)
                uvs = self.values(has["TEXCOORD_0"], (5126, 5123, 5121, 5122, 5120), 2)
                triangles = self.values(piece["indices"], (5121, 5123, 5125), 1)
                self.corners += len(points)
                need(self.corners <= MOST_CORNERS, "The file has too many corners.", "文件里的顶点太多。")
                if len(normals) != len(points) or len(uvs) != len(points) or len(triangles) % 3 or triangles.max() >= len(points): raise broken("a triangle uses a corner that does not exist")
                parts.append((points, normals, uvs, triangles.reshape(-1, 3) + base, np.full(len(triangles) // 3, piece.get("material", -1) if type(piece.get("material", -1)) is int else -1)))
                base += len(points)
            points, normals, uvs, triangles, materials = (np.concatenate(part) for part in zip(*parts))
            place = self.placing(node)
            points = points @ place[:3, :3].T + place[:3, 3]
            normals = normals @ np.linalg.pinv(place[:3, :3])
            axes = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
            yield str(node.get("name", ""))[:80], points @ axes.T, normals @ axes.T, uvs, triangles, materials
