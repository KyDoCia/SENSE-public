"""Cross-domain delivery gates: static websites, glTF/GLB and opt-in Blender."""
from __future__ import annotations

from collections import deque
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
from urllib.parse import unquote, urlsplit
import base64
import binascii

MAX_JSON = 4 * 1024 * 1024
MAX_RESOURCE = 256 * 1024 * 1024
MAX_REFS = 500
MAX_KEYS = 200_000
MAX_CHECKS = 32
CSS_URL = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*?))\s*\)|@import\s+["']([^"']+)["']""", re.I)
CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)


class CheckError(ValueError):
    pass


def local_path(root, anchor, uri, *, allow_root=False):
    """Resolve project-local URI, without requesting network or opening symlinks."""
    try:
        info = urlsplit(uri)
    except ValueError as exc:
        raise CheckError("invalid URI") from exc
    if info.scheme or info.netloc:
        return None
    raw = unquote(info.path)
    if not raw:
        return None
    if "\x00" in raw or "\\" in raw or ":" in raw:
        raise CheckError("unsafe local URI")
    if raw.startswith("/") and not allow_root:
        raise CheckError("absolute asset paths are not supported")
    base = root if raw.startswith("/") else anchor
    # Resolve each existing path component without following symlinks.
    target = base
    for segment in Path(raw.lstrip("/")).parts:
        if segment == "..":
            if target == root:
                raise CheckError("reference escapes project root")
            target = target.parent
        elif segment != ".":
            target = target / segment
            if target.is_symlink():
                raise CheckError("symlinked asset path")
    if not target.resolve().is_relative_to(root):
        raise CheckError("reference escapes project root")
    return target


def entry_path(root, value):
    if not isinstance(value, str) or not value or len(value) > 1024:
        raise CheckError("invalid entry path")
    if any(c in value for c in ("?", "#", "\x00", "\n", "\r")):
        raise CheckError("entry paths must be plain relative paths")
    p = local_path(root, root, value)
    if p is None or not p.is_file():
        raise CheckError("entry is not a local regular file")
    return p


def read_bounded(path, max_bytes=MAX_JSON):
    if not path.is_file() or path.stat().st_size > max_bytes:
        raise CheckError("missing file or input exceeds size limit")
    with path.open("rb") as f:
        data = f.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise CheckError("input exceeds size limit")
    return data


def positive_int(value, name, *, minimum=0, maximum=MAX_RESOURCE):
    if type(value) is not int or not minimum <= value <= maximum:
        raise CheckError(f"invalid {name}")
    return value


def issue(report, code, detail, *, severity="error"):
    if len(report["issues"]) < 100:
        report["issues"].append({"severity": severity, "code": code, "detail": detail})
    else:
        report["issues_truncated"] = True
    if severity == "error":
        report["error_count"] += 1
    else:
        report["warning_count"] += 1


def safe_file_label(root, path):
    return path.relative_to(root).as_posix()


class WebHTML(HTMLParser):
    """Collect explicit local dependencies; not a browser or HTML conformance validator."""

    def __init__(self, report, require_alt):
        super().__init__(convert_charrefs=True)
        self.report = report
        self.require_alt = require_alt
        self.references = []
        self.base = False
        self.inline_css = []
        self.inline_size = 0
        self.in_style = False

    def _add(self, value, line, stylesheet=False):
        if value:
            if len(self.references) >= MAX_REFS:
                raise CheckError("HTML dependency limit exceeded")
            self.references.append((value, line, stylesheet))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        line = self.getpos()[0]
        if tag == "base" and attrs.get("href"):
            self.base = True
        if tag == "img" and self.require_alt and "alt" not in attrs:
            issue(self.report, "WEB_IMAGE_ALT", f"line {line}: image has no alt attribute")
        if tag in {"script", "img", "source", "video", "audio", "track", "iframe", "embed", "input"}:
            self._add(attrs.get("src"), line)
        if tag == "video":
            self._add(attrs.get("poster"), line)
        if tag == "object":
            self._add(attrs.get("data"), line)
        if tag == "link" and set((attrs.get("rel") or "").lower().split()) & {
            "stylesheet", "icon", "apple-touch-icon", "preload", "modulepreload", "manifest"}:
            self._add(attrs.get("href"), line, "stylesheet" in (attrs.get("rel") or "").lower().split())
        if tag == "a":
            # Single-page routes are not necessarily files; only explicit static files.
            href = attrs.get("href") or ""
            if re.search(r"\.(?:html?|pdf|zip|png|jpe?g|webp|svg|gl[bt]f?)(?:[?#].*)?$", href, re.I):
                self._add(href, line)
        if tag in {"img", "source"} and attrs.get("srcset"):
            if "data:" in attrs["srcset"].lower():
                issue(self.report, "WEB_SRCSET_UNCHECKED", f"line {line}: embedded srcset not parsed", severity="warning")
            else:
                for candidate in attrs["srcset"].split(","):
                    parts = candidate.strip().split()
                    if parts:
                        self._add(parts[0], line)
        if attrs.get("style"):
            self.inline_css.append((attrs["style"], line))
        if tag == "style":
            self.in_style = True

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False

    def handle_data(self, data):
        if self.in_style:
            self.inline_size += len(data)
            if self.inline_size > MAX_JSON:
                raise CheckError("inline CSS exceeds size limit")
            self.inline_css.append((data, self.getpos()[0]))


def css_refs(text):
    text = CSS_COMMENT.sub(lambda m: "\n" * m.group().count("\n") + " ", text)
    line = 1
    previous = 0
    for match in CSS_URL.finditer(text):
        value = next((v for v in match.groups() if v is not None), "").strip()
        line += text.count("\n", previous, match.start())
        previous = match.start()
        yield value, line, bool(match.group(4)) or value.lower().split("?", 1)[0].endswith(".css")


def web_check(root, p, config, report):
    if p.suffix.lower() not in {".html", ".htm"}:
        raise CheckError("expected an HTML entry")
    webroot = root
    if "web_root" in config:
        webroot = local_path(root, root, config["web_root"])
        if webroot is None or not webroot.is_dir() or not p.is_relative_to(webroot):
            raise CheckError("invalid web_root or entry outside it")
    parser = WebHTML(report, config.get("require_alt", False))
    parser.feed(read_bounded(p).decode("utf-8"))
    parser.close()
    if parser.base:
        raise CheckError("HTML base href changes URL resolution; this check does not support it")
    pending = deque((p, *ref) for ref in parser.references)
    for inline, line in parser.inline_css:
        for value, offset, style in css_refs(inline):
            pending.append((p, value, line + offset - 1, style))
            if len(pending) > MAX_REFS:
                raise CheckError("web dependency limit exceeded")
    visited = {p}
    parsed_styles = set()
    dependency_bytes = p.stat().st_size
    external = examined = 0
    max_single = config.get("max_asset_bytes", MAX_RESOURCE)
    if dependency_bytes > max_single:
        issue(report, "WEB_ASSET_BUDGET", f"entry exceeds {max_single} bytes")
    while pending:
        source, ref, line, style = pending.popleft()
        examined += 1
        if examined > MAX_REFS:
            raise CheckError("web dependency limit exceeded")
        try:
            asset = local_path(webroot, source.parent, ref, allow_root=True)
            if asset is None:
                if urlsplit(ref).scheme or urlsplit(ref).netloc:
                    external += 1
                continue
            if asset.is_dir():
                asset = local_path(webroot, asset, "index.html")
            if asset is None or not asset.is_file():
                issue(report, "WEB_MISSING_ASSET", f"{safe_file_label(root, source)}:{line}: local reference not found: {safe_file_label(root, asset) if asset else 'unresolved'}")
                continue
        except (ValueError, OSError):
            issue(report, "WEB_UNSAFE_REFERENCE", f"{safe_file_label(root, source)}:{line}: unsafe or malformed reference")
            continue
        if asset not in visited:
            visited.add(asset)
            size = asset.stat().st_size
            dependency_bytes += size
            if size > max_single:
                issue(report, "WEB_ASSET_BUDGET", f"{safe_file_label(root, asset)} exceeds {max_single} bytes")
        if (style or asset.suffix.lower() == ".css") and asset not in parsed_styles:
            parsed_styles.add(asset)
            for child in css_refs(read_bounded(asset).decode("utf-8")):
                pending.append((asset, *child))
                if len(pending) + examined > MAX_REFS:
                    raise CheckError("web dependency limit exceeded")
    if dependency_bytes > config.get("max_total_bytes", MAX_RESOURCE):
        issue(report, "WEB_TOTAL_BUDGET", f"local entry and dependencies total {dependency_bytes} bytes")
    report["metrics"] = {"unique_local_files": len(visited), "local_dependency_bytes": dependency_bytes,
                         "references_checked": examined, "external_references_not_fetched": external,
                         "css_files_parsed": len(parsed_styles)}
    report["limitations"] = ["Static HTML and simple CSS URLs only; no JavaScript, routing, runtime, or visual validation."]


def gltf_document(p):
    """Read JSON, locate optional GLB binary chunk, without loading whole model."""
    if p.suffix.lower() == ".gltf":
        return json.loads(read_bounded(p).decode("utf-8")), None
    if p.suffix.lower() != ".glb":
        raise CheckError("expected .gltf or .glb")
    size = p.stat().st_size
    with p.open("rb") as f:
        header = f.read(12)
        if len(header) != 12:
            raise CheckError("truncated GLB header")
        magic, version, total = struct.unpack("<4sII", header)
        if magic != b"glTF" or version != 2 or total != size:
            raise CheckError("invalid GLB 2 header or file length")
        doc = None
        binary = None
        chunks = 0
        while f.tell() < size:
            chunk_header = f.read(8)
            if len(chunk_header) != 8:
                raise CheckError("truncated GLB chunk")
            length, kind = struct.unpack("<I4s", chunk_header)
            start = f.tell()
            chunks += 1
            if chunks > 64 or length % 4 or start + length > size:
                raise CheckError("invalid GLB chunk bounds")
            if chunks == 1:
                if kind != b"JSON" or length > MAX_JSON:
                    raise CheckError("missing or oversized GLB JSON chunk")
                doc = json.loads(f.read(length).decode("utf-8"))
            elif kind == b"BIN\x00":
                if binary is not None or chunks != 2:
                    raise CheckError("invalid GLB BIN placement")
                binary = (p, start, length)
            elif kind == b"JSON":
                raise CheckError("duplicate GLB JSON chunk")
            f.seek(start + length)
    if doc is None:
        raise CheckError("missing GLB JSON")
    return doc, binary


def array(doc, name):
    value = doc.get(name, [])
    if not isinstance(value, list) or len(value) > 20_000 or any(not isinstance(x, dict) for x in value):
        raise CheckError(f"invalid or oversized {name}")
    return value


def idx(value, seq, label):
    if type(value) is not int or not 0 <= value < len(seq):
        raise CheckError(f"invalid {label} index")
    return seq[value]


def external_payload(root, anchor, uri, max_bytes):
    if not isinstance(uri, str):
        raise CheckError("invalid buffer URI")
    if uri.startswith("data:"):
        label, sep, data = uri.partition(",")
        if not sep or not label.lower().endswith(";base64"):
            raise CheckError("only base64 data URIs are supported")
        try:
            raw = base64.b64decode(data, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise CheckError("invalid base64 data URI") from exc
        if len(raw) > max_bytes:
            raise CheckError("embedded asset exceeds byte budget")
        return (raw, 0, len(raw))
    path = local_path(root, anchor, uri)
    if path is None or not path.is_file():
        raise CheckError("missing or external glTF dependency")
    length = path.stat().st_size
    if length > max_bytes:
        raise CheckError("external asset exceeds byte budget")
    return (path, 0, length)


def payload_read(payload, offset, size):
    content, base, length = payload
    if offset < 0 or size < 0 or offset + size > length:
        raise CheckError("binary read outside buffer")
    if isinstance(content, bytes):
        return content[base + offset:base + offset + size]
    with content.open("rb") as f:
        f.seek(base + offset)
        data = f.read(size)
    if len(data) != size:
        raise CheckError("binary data truncated during read")
    return data


def gltf_check(root, p, config, report):
    max_bytes = config.get("max_asset_bytes", MAX_RESOURCE)
    size = p.stat().st_size
    if size > max_bytes:
        raise CheckError("glTF entry exceeds asset byte budget")
    doc, binary = gltf_document(p)
    if not isinstance(doc, dict) or not isinstance(doc.get("asset"), dict) or doc["asset"].get("version") != "2.0":
        raise CheckError("expected glTF 2.0 document")
    buffers, views, accessors, meshes, animations, nodes, images = [
        array(doc, name) for name in ("buffers", "bufferViews", "accessors", "meshes", "animations", "nodes", "images")]
    payloads = []
    declared = []
    dependencies = {p: size}
    embedded_bytes = 0
    for i, buffer in enumerate(buffers):
        length = positive_int(buffer.get("byteLength"), "buffer byteLength", minimum=1)
        if "uri" in buffer:
            payload = external_payload(root, p.parent, buffer["uri"], max_bytes)
        elif i == 0 and binary is not None:
            payload = binary
            if payload[2] - length not in range(4):
                raise CheckError("GLB binary length does not match declared buffer")
        else:
            raise CheckError("missing glTF buffer data")
        if length > payload[2]:
            raise CheckError("buffer byteLength exceeds actual data")
        if isinstance(payload[0], Path):
            dependencies[payload[0]] = payload[0].stat().st_size
        elif isinstance(payload[0], bytes):
            embedded_bytes += payload[2]
        payloads.append(payload)
        declared.append(length)
    view_info = []
    for view in views:
        buffer = idx(view.get("buffer"), declared, "buffer")
        start = positive_int(view.get("byteOffset", 0), "bufferView offset")
        length = positive_int(view.get("byteLength"), "bufferView length", minimum=1)
        if start + length > buffer:
            raise CheckError("bufferView exceeds declared buffer")
        stride = view.get("byteStride")
        if stride is not None:
            positive_int(stride, "bufferView stride", minimum=4, maximum=252)
            if stride % 4:
                raise CheckError("bufferView stride must be multiple of four")
        view_info.append((view["buffer"], start, length, stride))
    for image in images:
        if "uri" in image:
            payload = external_payload(root, p.parent, image["uri"], max_bytes)
            if isinstance(payload[0], Path):
                dependencies[payload[0]] = payload[0].stat().st_size
            else:
                embedded_bytes += payload[2]
        elif "bufferView" in image:
            idx(image["bufferView"], view_info, "image bufferView")
        else:
            raise CheckError("image has no local data")
    component_size = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
    components = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
    acc_info = []
    for a in accessors:
        count = positive_int(a.get("count"), "accessor count", minimum=1)
        kind, comp = a.get("type"), a.get("componentType")
        if not isinstance(kind, str) or type(comp) is not int or kind not in components or comp not in component_size:
            raise CheckError("unsupported accessor type")
        # Small matrix components are padded to 4-byte column alignment.
        n = int(kind[-1]) if kind.startswith("MAT") else 0
        width = ((n * component_size[comp] + 3) // 4 * 4 * n) if n else components[kind] * component_size[comp]
        off = positive_int(a.get("byteOffset", 0), "accessor offset")
        info = None
        if "bufferView" in a:
            buffer_id, start, length, stride = idx(a["bufferView"], view_info, "accessor bufferView")
            stride = stride or width
            if stride < width or off + (count - 1) * stride + width > length:
                raise CheckError("accessor data exceeds bufferView")
            if (start + off) % component_size[comp]:
                raise CheckError("accessor is not component-aligned")
            info = (buffer_id, start + off, stride)
        elif off:
            raise CheckError("accessor offset without bufferView")
        if "sparse" in a:
            issue(report, "GLTF_SPARSE_UNCHECKED", "sparse accessor contents not inspected", severity="warning")
        acc_info.append((count, kind, comp, info))
    triangles = 0
    primitives = 0
    for mesh in meshes:
        for primitive in array(mesh, "primitives"):
            primitives += 1
            attributes = primitive.get("attributes")
            if not isinstance(attributes, dict) or "POSITION" not in attributes:
                raise CheckError("primitive lacks POSITION")
            pos = idx(attributes["POSITION"], acc_info, "POSITION")
            if pos[1] != "VEC3":
                raise CheckError("POSITION must be VEC3")
            for value in attributes.values():
                if idx(value, acc_info, "attribute")[0] != pos[0]:
                    raise CheckError("primitive attribute counts disagree")
            count = pos[0]
            if "indices" in primitive:
                index = idx(primitive["indices"], acc_info, "indices")
                if index[1] != "SCALAR" or index[2] not in {5121, 5123, 5125}:
                    raise CheckError("invalid triangle indices accessor")
                count = index[0]
            mode = positive_int(primitive.get("mode", 4), "primitive mode", maximum=6)
            if mode == 4:
                if count % 3:
                    raise CheckError("triangle-list count is not divisible by three")
                triangles += count // 3
            elif mode in {5, 6}:
                triangles += max(0, count - 2)
    spans = []
    keys_checked = 0
    times = {}
    channels = 0
    for animation in animations:
        samplers = array(animation, "samplers")
        for channel in array(animation, "channels"):
            channels += 1
            sampler = idx(channel.get("sampler"), samplers, "animation sampler")
            input_index = sampler.get("input")
            count, kind, comp, info = idx(input_index, acc_info, "animation input")
            output = idx(sampler.get("output"), acc_info, "animation output")
            target = channel.get("target")
            if not isinstance(target, dict):
                raise CheckError("animation target is missing")
            idx(target.get("node"), nodes, "animation target node")
            path = target.get("path")
            if path not in ("translation", "rotation", "scale", "weights"):
                raise CheckError("unsupported animation target path")
            interp = sampler.get("interpolation", "LINEAR")
            if interp not in ("LINEAR", "STEP", "CUBICSPLINE"):
                raise CheckError("invalid animation interpolation")
            factor = 3 if interp == "CUBICSPLINE" else 1
            if path != "weights" and (output[0] != count * factor or output[1] != ("VEC4" if path == "rotation" else "VEC3")):
                raise CheckError("animation output shape does not match input keys")
            if kind != "SCALAR" or comp != 5126:
                raise CheckError("animation input must be FLOAT SCALAR")
            if "sparse" in accessors[input_index] or info is None:
                issue(report, "GLTF_ANIMATION_UNCHECKED", "animation input has unsupported sparse or absent buffer data", severity="warning")
                continue
            if input_index not in times:
                if keys_checked + count > MAX_KEYS:
                    raise CheckError("animation keyframe verification limit exceeded")
                buffer_id, offset, stride = info
                raw = payload_read(payloads[buffer_id], offset, (count - 1) * stride + 4)
                previous = None
                first = None
                for j in range(count):
                    value = struct.unpack_from("<f", raw, j * stride)[0]
                    if not math.isfinite(value) or value < 0 or (previous is not None and value <= previous):
                        raise CheckError("animation timestamps must be finite, nonnegative and strictly increasing")
                    if first is None:
                        first = value
                    previous = value
                keys_checked += count
                times[input_index] = (first, previous)
            first, last = times[input_index]
            spans.append(last - first)
    if config.get("require_animation") and not any(span > 0 for span in spans):
        issue(report, "GLTF_ANIMATION_REQUIRED", "no validated nonzero animation duration")
    if triangles > config.get("max_triangles", 100_000_000):
        issue(report, "GLTF_TRIANGLE_BUDGET", f"declared triangles {triangles} exceed budget")
    total_bytes = sum(dependencies.values())
    if total_bytes > config.get("max_total_bytes", MAX_RESOURCE):
        issue(report, "GLTF_TOTAL_BUDGET", f"local entry and dependencies total {total_bytes} bytes")
    report["metrics"] = {"meshes": len(meshes), "primitives": primitives, "declared_triangles": triangles,
                         "local_dependency_bytes": total_bytes, "embedded_decoded_bytes": embedded_bytes,
                         "animations": len(animations), "animation_channels": channels,
                         "keyframe_times_checked": keys_checked, "max_verified_channel_duration_seconds": round(max(spans, default=0), 6)}
    report["limitations"] = ["Partial glTF structural validation; no rendering, index-value verification, full spec validation, sparse decoding or animation output values. Triangles count mesh primitives, not scene instances."]


def blender_check(root, p, config, report, allow_blender=False, timeout=120):
    if p.suffix.lower() != ".blend":
        raise CheckError("expected .blend")
    if p.stat().st_size > config.get("max_asset_bytes", MAX_RESOURCE):
        raise CheckError("Blender file exceeds asset byte budget")
    if not allow_blender:
        report["status"] = "skipped"
        issue(report, "BLENDER_OPT_IN_REQUIRED", "trusted Blender load requires --allow-blender", severity="warning")
        return
    blender = shutil.which("blender")
    if not blender:
        report["status"] = "skipped"
        issue(report, "BLENDER_UNAVAILABLE", "Blender executable not found", severity="warning")
        return
    with tempfile.TemporaryDirectory(prefix="sense-blender-") as tmp:
        output = Path(tmp) / "inspection.json"
        script = Path(__file__).with_name("blender_probe.py")
        args = [blender, "--background", "--factory-startup", "--disable-autoexec", str(p),
                "--python-exit-code", "3", "--python", str(script), "--", str(root), str(output)]
        try:
            result = subprocess.run(args, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=timeout, check=False, shell=False)
        except subprocess.TimeoutExpired as exc:
            raise CheckError("Blender inspection timed out") from exc
        if result.returncode or not output.is_file():
            raise CheckError("Blender inspection failed")
        data = json.loads(read_bounded(output).decode("utf-8"))
    report["metrics"] = data
    if data["missing_images"]:
        issue(report, "BLENDER_MISSING_IMAGES", f"{data['missing_images']} unpacked in-project image dependencies missing")
    if data["unverified_images"]:
        issue(report, "BLENDER_UNVERIFIED_IMAGES", f"{data['unverified_images']} external or unsupported image dependencies not verified", severity="warning")
    if data["raw_scene_triangles"] > config.get("max_triangles", 100_000_000):
        issue(report, "BLENDER_TRIANGLE_BUDGET", f"raw scene triangles {data['raw_scene_triangles']} exceed budget")
    if config.get("require_animation") and not data["actions_with_frame_span"]:
        issue(report, "BLENDER_ANIMATION_REQUIRED", "no stored action with a nonzero keyframe span")
    report["limitations"] = ["Trusted .blend loaded in real Blender with autoexec disabled; not a sandbox. Raw active-scene mesh topology (not evaluated modifiers), stored action ranges (not playback), image dependencies only; no render."]


def preflight(root, manifest, *, allow_blender=False, timeout=120):
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or not 1 <= timeout <= 300:
        raise CheckError("invalid root or timeout")
    with entry_path(root, manifest).open("rb") as handle:
        raw = handle.read(MAX_JSON + 1)
    if len(raw) > MAX_JSON:
        raise CheckError("manifest too large")
    try:
        doc = json.loads(raw.decode("utf-8"))
    except RecursionError as exc:
        raise CheckError("manifest nesting too deep") from exc
    if not isinstance(doc, dict) or set(doc) != {"version", "checks"} or type(doc.get("version")) is not int or doc["version"] != 1:
        raise CheckError("invalid preflight manifest")
    checks = doc["checks"]
    if not isinstance(checks, list) or not 1 <= len(checks) <= MAX_CHECKS:
        raise CheckError("manifest must contain 1–32 checks")
    reports = []
    common = {"type", "path", "max_asset_bytes"}
    allowed = {"web": common | {"web_root", "max_total_bytes", "require_alt"},
               "gltf": common | {"max_total_bytes", "max_triangles", "require_animation"},
               "blend": common | {"max_triangles", "require_animation"}}
    for check in checks:
        if not isinstance(check, dict) or not isinstance(check.get("type"), str) or check["type"] not in allowed:
            raise CheckError("unknown check type")
        kind = check["type"]
        if set(check) - allowed[kind] or not isinstance(check.get("path"), str):
            raise CheckError("unknown or invalid check fields")
        for key in {"max_asset_bytes", "max_total_bytes", "max_triangles"} & check.keys():
            positive_int(check[key], key, minimum=1)
        for key in {"require_alt", "require_animation"} & check.keys():
            if type(check[key]) is not bool:
                raise CheckError(f"{key} must be boolean")
        if "web_root" in check and not isinstance(check["web_root"], str):
            raise CheckError("invalid web_root")
        path = check["path"]
        if len(path) > 1024 or not path or any(c in path for c in ("?", "#", "\n", "\r", "\x00", ":", "\\")) or path.startswith("/"):
            raise CheckError("check path must be a plain relative file path")
        report = {"type": kind, "path": path, "status": "passed", "metrics": {}, "issues": [],
                  "error_count": 0, "warning_count": 0, "issues_truncated": False}
        try:
            p = entry_path(root, check["path"])
            if kind == "web":
                web_check(root, p, check, report)
            elif kind == "gltf":
                gltf_check(root, p, check, report)
            else:
                blender_check(root, p, check, report, allow_blender, timeout)
        except (CheckError, OSError, UnicodeError, json.JSONDecodeError, OverflowError, RecursionError, TypeError) as exc:
            # Don't include arbitrary untrusted file bytes, URLs or absolute paths in reports.
            issue(report, "CHECK_INCOMPLETE", str(exc) if isinstance(exc, CheckError) else type(exc).__name__)
        if report["error_count"]:
            report["status"] = "failed"
        reports.append(report)
    counts = {status: sum(c["status"] == status for c in reports) for status in ("passed", "failed", "skipped")}
    return {"schema_version": 1, "checks": reports, "summary": counts,
            "total_warnings": sum(c["warning_count"] for c in reports),
            "passed": counts["failed"] == counts["skipped"] == 0,
            "source_modified_by_tool": False, "network_used_by_native_checks": False}
