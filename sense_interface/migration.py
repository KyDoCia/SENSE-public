"""Conservative migration from declarative Luau Instance.new UI to authored Roblox GUI.

Only a static, top-level initialization subset is supported. Nontrivial
Lua/Luau control flow, dynamic builders, parent changes and ambiguous scopes
are rejected rather than silently changing semantics. Source is never edited.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

GUI_CLASSES = frozenset({
    "ScreenGui", "Frame", "ScrollingFrame", "CanvasGroup", "TextLabel",
    "TextButton", "TextBox", "ImageLabel", "ImageButton", "ViewportFrame",
    "UICorner", "UIStroke", "UIGradient", "UIListLayout", "UIGridLayout",
    "UIPageLayout", "UIPadding", "UIScale", "UIAspectRatioConstraint",
    "UISizeConstraint", "UITextSizeConstraint", "UIFlexItem",
})
CONTAINER_CLASSES = frozenset({
    "ScreenGui", "Frame", "ScrollingFrame", "CanvasGroup", "ViewportFrame",
    "TextLabel", "TextButton", "TextBox", "ImageLabel", "ImageButton",
})
CONSTRUCTOR = re.compile(
    r'^\s*local\s+([A-Za-z_]\w*)\s*=\s*Instance\.new\(\s*(["\'])(\w+)\2\s*\)\s*;?\s*$'
)
PROPERTY = re.compile(r'^\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*(.*?)\s*;?\s*$')
LITERAL_STR = re.compile(r'^("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')$')
NUMBER = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
CALL_NUMBERS = re.compile(r'^(\w+(?:\.\w+)*)\(\s*(' + NUMBER + r'(?:\s*,\s*' + NUMBER + r')*)\s*\)$')
INTS = {"BorderSizePixel", "ZIndex", "LayoutOrder", "DisplayOrder", "MaxVisibleGraphemes"}
FLOATS = {"BackgroundTransparency", "TextTransparency", "ImageTransparency", "TextSize",
          "Rotation", "ScrollBarThickness", "Thickness", "Transparency"}
BOOLS = {"Visible", "Enabled", "ResetOnSpawn", "IgnoreGuiInset", "Active", "Selectable",
         "AutoButtonColor", "ClipsDescendants", "TextScaled", "TextWrapped",
         "RichText", "ClearTextOnFocus", "Modal", "Interactable"}
STRINGS = {"Text", "Image", "PlaceholderText", "ToolTip", "Name", "SoundId"}
UDIM2_PROPS = {"Position", "Size", "CanvasSize", "CellSize", "CellPadding"}
UDIM_PROPS = {"CornerRadius", "PaddingTop", "PaddingBottom", "PaddingLeft", "PaddingRight"}
COLOR_PROPS = {"BackgroundColor3", "TextColor3", "ImageColor3", "BorderColor3", "Color",
               "PlaceholderColor3", "ScrollBarImageColor3"}
VECTOR2_PROPS = {"AnchorPoint", "CanvasPosition"}


class MigrationError(ValueError):
    """Migration is unsafe or unsupported. Original source is unchanged."""


def _masked_comments(source: str) -> tuple[str, str]:
    """Return Lua with comments removed and a same-length literal-masked view.

    Handles single/double quoted strings, --line comments, --[=[block]=]
    comments and [=[long strings]=]. Refuses unterminated lexical constructs.
    """
    clean, mask = list(source), list(source)
    size = len(source)
    i = 0
    while i < size:
        if source.startswith('--', i):
            start = i
            long = re.match(r'--\[(=*)\[', source[i:])
            if long:
                close = ']' + long.group(1) + ']'
                end = source.find(close, i + len(long.group()))
                if end < 0:
                    raise MigrationError('unterminated Lua block comment')
                i = end + len(close)
            else:
                newline = source.find('\n', i)
                i = newline if newline >= 0 else size
            for j in range(start, i):
                if source[j] != '\n':
                    clean[j] = mask[j] = ' '
            continue
        long = re.match(r'\[(=*)\[', source[i:])
        if long:
            close = ']' + long.group(1) + ']'
            end = source.find(close, i + len(long.group()))
            if end < 0:
                raise MigrationError('unterminated Lua long string')
            start = i
            i = end + len(close)
            for j in range(start, i):
                if source[j] != '\n':
                    mask[j] = ' '
            continue
        if source[i] in '"\'':
            start, quote = i, source[i]
            i += 1
            while i < size:
                if source[i] == '\\':
                    i += 2
                    continue
                if source[i] == quote:
                    i += 1
                    break
                if source[i] == '\n':
                    raise MigrationError('unterminated short Lua string')
                i += 1
            else:
                raise MigrationError('unterminated short Lua string')
            for j in range(start, min(i, size)):
                mask[j] = ' '
            continue
        i += 1
    return ''.join(clean), ''.join(mask)


def _literal(expr):
    if not LITERAL_STR.fullmatch(expr):
        return None
    try:
        value = ast.literal_eval(expr)
        if isinstance(value, str) and not any(ord(c) < 32 for c in value):
            return value
    except (SyntaxError, ValueError, UnicodeError):
        pass
    return None


def _numbers(expr, expected: dict[str, int]):
    match = CALL_NUMBERS.fullmatch(expr)
    if not match or match.group(1) not in expected:
        return None
    values = [float(v.strip()) for v in match.group(2).split(',')]
    if len(values) != expected[match.group(1)]:
        return None
    if any(abs(v) > 1_000_000 or v != v for v in values):
        return None
    return match.group(1), values


def _static_property(name, expr):
    """Return Roblox XML type/value or None for runtime fallback."""
    if name == 'Name':
        value = _literal(expr)
        if not value or len(value) > 100 or any(ord(c) < 32 for c in value):
            raise MigrationError('Name must be a nonempty static string <=100 characters')
        return ('string', value)
    if name in STRINGS:
        value = _literal(expr)
        if value is not None:
            return ('string', value)
    if name in BOOLS and expr in ('true', 'false'):
        return ('bool', expr)
    if name in INTS and re.fullmatch(r'[-+]?\d+', expr):
        return ('int', str(int(expr)))
    if name in FLOATS and re.fullmatch(NUMBER, expr):
        return ('float', expr)
    if name in UDIM2_PROPS:
        result = _numbers(expr, {'UDim2.new': 4, 'UDim2.fromScale': 2, 'UDim2.fromOffset': 2})
        if result:
            method, vals = result
            if method == 'UDim2.fromScale': vals = [vals[0], 0, vals[1], 0]
            if method == 'UDim2.fromOffset': vals = [0, vals[0], 0, vals[1]]
            return ('UDim2', vals)
    if name in UDIM_PROPS:
        result = _numbers(expr, {'UDim.new': 2})
        if result:
            return ('UDim', result[1])
    if name in VECTOR2_PROPS:
        result = _numbers(expr, {'Vector2.new': 2})
        if result:
            return ('Vector2', result[1])
    if name in COLOR_PROPS:
        result = _numbers(expr, {'Color3.fromRGB': 3, 'Color3.new': 3})
        if result:
            method, vals = result
            if method == 'Color3.fromRGB':
                if any(v < 0 or v > 255 for v in vals):
                    raise MigrationError('RGB channel outside 0..255')
                vals = [v / 255 for v in vals]
            elif any(v < 0 or v > 1 for v in vals):
                raise MigrationError('Color3.new channel outside 0..1')
            return ('Color3', vals)
    return None


def _write_prop(parent, name, value):
    tag, data = value
    element = ET.SubElement(parent, tag, {'name': name})
    if tag == 'UDim2':
        for key, part in zip(('XS', 'XO', 'YS', 'YO'), data):
            ET.SubElement(element, key).text = str(part)
    elif tag == 'UDim':
        for key, part in zip(('S', 'O'), data):
            ET.SubElement(element, key).text = str(part)
    elif tag == 'Vector2':
        for key, part in zip(('X', 'Y'), data):
            ET.SubElement(element, key).text = str(part)
    elif tag == 'Color3':
        for key, part in zip(('R', 'G', 'B'), data):
            ET.SubElement(element, key).text = str(part)
    else:
        element.text = str(data)


def _is_block_begin(line: str):
    return bool(re.match(r'^\s*(?:local\s+function\b|function\b|if\b|for\b|while\b|repeat\b|do\b)', line))


def plan_migration(source: str) -> dict:
    """Compile a migration plan; no files are modified.

    Raises MigrationError on unsafe patterns rather than producing a partially
    converted interface.
    """
    if not isinstance(source, str) or not source.strip():
        raise MigrationError('source is empty')
    if len(source.encode('utf-8')) > 1_000_000:
        raise MigrationError('source is larger than 1 MB')
    clean, masked = _masked_comments(source)
    # The generated LocalScript lives under the imported ScreenGui. Original
    # script-relative accesses can mean something different after relocation.
    if re.search(r'\bscript\s*(?:\.|:)', masked):
        raise MigrationError('source uses script-relative access; relocation requires manual review')
    lines = source.splitlines(keepends=True)
    clean_lines = clean.splitlines(keepends=True)
    masked_lines = masked.splitlines(keepends=True)
    if len(lines) != len(clean_lines) or len(lines) != len(masked_lines):
        raise MigrationError('unable to preserve source line mapping')
    nodes = {}
    constructors = {}
    reject = []
    block_active = False
    # First pass: register simple declarations. Never rewrite nested builders.
    for line_no, (plain, redacted) in enumerate(zip(clean_lines, masked_lines), 1):
        stripped = plain.strip()
        if _is_block_begin(redacted):
            block_active = True
        match = CONSTRUCTOR.fullmatch(stripped)
        if match:
            variable, _, classname = match.groups()
            if classname in GUI_CLASSES:
                if block_active:
                    reject.append(f'line {line_no}: UI creation in/after control flow requires manual migration')
                if variable in nodes:
                    reject.append(f'line {line_no}: duplicate UI variable {variable}')
                nodes[variable] = {'variable': variable, 'class': classname, 'name': variable,
                                   'parent': None, 'line': line_no, 'props': {}, 'assignments': {}}
                constructors[line_no] = variable
            continue
        if 'Instance.new' in redacted and re.search(r'Instance\.new\s*\(', redacted):
            literal = re.search(r'Instance\.new\s*\(\s*["\'](\w+)["\']', plain)
            if not literal or literal.group(1) in GUI_CLASSES:
                reject.append(f'line {line_no}: unsupported or nested Instance.new expression')
    if not nodes:
        raise MigrationError('no statically declared Instance.new GUI objects found')
    if len(nodes) > 300:
        raise MigrationError('more than 300 static GUI objects; review manually')
    roots = [x for x in nodes.values() if x['class'] == 'ScreenGui']
    if len(roots) != 1:
        reject.append('exactly one ScreenGui constructor is required per migration')
    if reject:
        raise MigrationError('; '.join(reject))
    root = roots[0]
    known_names = {}
    parent_assignments = {}
    after_behavior = False
    first_ctor, last_ctor = min(constructors), max(constructors)
    removals = set(constructors)
    fallback_properties = []
    changed_props = []
    for line_no, (plain, redacted) in enumerate(zip(clean_lines, masked_lines), 1):
        code = plain.strip().removesuffix(';').strip()
        if not code or line_no in constructors:
            continue
        match = PROPERTY.fullmatch(code)
        if match and match.group(1) in nodes:
            variable, name, expression = match.groups()
            expression = expression.strip()
            node = nodes[variable]
            if name == 'Parent':
                if after_behavior:
                    reject.append(f'line {line_no}: Parent assignment after behavior')
                    continue
                if variable in parent_assignments:
                    reject.append(f'line {line_no}: multiple Parent assignments for {variable}')
                    continue
                if variable == root['variable']:
                    if not re.search(r'(?:PlayerGui|StarterGui|playerGui|starterGui)\b', expression):
                        reject.append(f'line {line_no}: unknown ScreenGui parent destination')
                    parent_assignments[variable] = line_no
                    removals.add(line_no)
                    continue
                if expression not in nodes:
                    reject.append(f'line {line_no}: nonstatic parent for {variable}: {expression}')
                    continue
                node['parent'] = expression
                parent_assignments[variable] = line_no
                removals.add(line_no)
                continue
            if name == 'Name':
                if after_behavior:
                    reject.append(f'line {line_no}: Name changed after behavior; cannot bind static WaitForChild')
                    continue
                if variable in known_names:
                    reject.append(f'line {line_no}: multiple static Name assignments for {variable}')
                    continue
                try:
                    static = _static_property('Name', expression)
                except MigrationError as exc:
                    reject.append(f'line {line_no}: {exc}')
                    continue
                node['name'] = static[1]
                known_names[variable] = line_no
                removals.add(line_no)
                continue
            if after_behavior:
                continue  # Live updates keep their relative order.
            try:
                static = _static_property(name, expression)
            except MigrationError as exc:
                reject.append(f'line {line_no}: {exc}')
                continue
            if static is not None:
                if name in node['assignments']:
                    fallback_properties.append({'variable': variable, 'property': name,
                                                'line': line_no, 'reason': 'repeated initial assignment'})
                    continue
                node['props'][name] = static
                node['assignments'][name] = line_no
                removals.add(line_no)
                changed_props.append(f'{variable}.{name}')
            else:
                fallback_properties.append({'variable': variable, 'property': name,
                                            'line': line_no, 'reason': 'dynamic or unsupported serialization'})
            continue
        if line_no >= first_ctor:
            # Hoisting the children past arbitrary executable code could change
            # observations and event-order semantics. Stop rather than guess.
            after_behavior = True
            if line_no < last_ctor:
                reject.append(f'line {line_no}: executable logic before last UI constructor')
    for node in nodes.values():
        if node is root:
            continue
        if not node['parent']:
            reject.append(f"line {node['line']}: {node['variable']} has no static Parent assignment")
        elif node['parent'] == node['variable']:
            reject.append(f"line {node['line']}: {node['variable']} cannot parent itself")
    if reject:
        raise MigrationError('; '.join(reject))
    children = {variable: [] for variable in nodes}
    for node in nodes.values():
        if node is root:
            continue
        parent = nodes[node['parent']]
        if parent['class'] not in CONTAINER_CLASSES:
            raise MigrationError(f"{node['variable']} parent class {parent['class']} is not a supported container")
        children[node['parent']].append(node['variable'])
    for parent, child_ids in children.items():
        names = [nodes[item]['name'] for item in child_ids]
        if len(names) != len(set(names)):
            raise MigrationError(f'duplicate child Names under {parent}; WaitForChild would be ambiguous')
    visited, active, order = set(), set(), []
    def visit(variable):
        if variable in active:
            raise MigrationError('UI parenting cycle detected')
        if variable in visited:
            return
        active.add(variable)
        visited.add(variable)
        order.append(variable)
        for child in children[variable]:
            visit(child)
        active.remove(variable)
    visit(root['variable'])
    if len(visited) != len(nodes):
        raise MigrationError('some UI objects are not descendants of the ScreenGui root')
    # Refuse rebinding of migrated variables, including late redeclaration.
    for line_no, redacted in enumerate(masked_lines, 1):
        if line_no in constructors or line_no in removals:
            continue
        for variable in nodes:
            if re.match(r'^\s*local\s+' + re.escape(variable) + r'\s*=', redacted):
                raise MigrationError(f'line {line_no}: UI variable {variable} redeclared')
            if re.match(r'^\s*' + re.escape(variable) + r'\s*=', redacted):
                raise MigrationError(f'line {line_no}: UI variable {variable} rebound')
    tree = ET.Element('roblox', {'version': '4'})
    ET.SubElement(tree, 'External').text = 'null'
    ET.SubElement(tree, 'External').text = 'nil'
    next_ref = [0]
    def item(parent, classname, name):
        next_ref[0] += 1
        instance = ET.SubElement(parent, 'Item', {'class': classname, 'referent': f'SENSE{next_ref[0]}'})
        props = ET.SubElement(instance, 'Properties')
        _write_prop(props, 'Name', ('string', name))
        return instance, props
    def render(parent, variable):
        node = nodes[variable]
        instance, props = item(parent, node['class'], node['name'])
        for key, value in node['props'].items():
            if key != 'Name':
                _write_prop(props, key, value)
        for child in children[variable]:
            render(instance, child)
        return instance
    gui = render(tree, root['variable'])
    bindings = [
        '-- Generated by SENSE UI Migration. Review and test in Roblox Studio.',
        '-- Original program logic below is preserved where migration can verify safety.',
        f"local {root['variable']} = script.Parent",
    ]
    for variable in order[1:]:
        node = nodes[variable]
        bindings.append(
            f"local {variable} = {node['parent']}:WaitForChild({json.dumps(node['name'], ensure_ascii=False)})"
        )
    controller = ''.join(line + '\n' for line in bindings) + '\n'
    for line_no, line in enumerate(lines, 1):
        if line_no in removals:
            controller += '-- SENSE migrated static UI setup (line ' + str(line_no) + ')\n'
        else:
            controller += line
    if not controller.endswith('\n'):
        controller += '\n'
    script, script_props = item(gui, 'LocalScript', 'MigratedUIController')
    _write_prop(script_props, 'Source', ('ProtectedString', controller))
    warnings = []
    if fallback_properties:
        warnings.append('Some properties remain runtime assignments in the controller; review values and ordering')
    if root['variable'] not in parent_assignments:
        warnings.append('Root parent assignment absent; imported ScreenGui must be placed in StarterGui manually')
    if re.search(r'\bInstance\.new\s*\(', _masked_comments(controller)[1]):
        warnings.append('Other Instance.new expressions remain; inspect dynamic non-UI objects')
    report = {
        'status': 'planned', 'source_is_modified': False,
        'root': {'variable': root['variable'], 'name': root['name']},
        'converted_nodes': len(nodes),
        'converted_static_properties': len(changed_props),
        'runtime_property_fallbacks': fallback_properties,
        'removed_lines': sorted(removals),
        'warnings': warnings,
        'tests_required': ['Roblox Studio import and Play', 'check responsive layout',
                           'verify event handlers, replication and server authority'],
        'limitations': ('Restricted static top-level constructor subset; no dynamic constructors, '
                        'advanced Luau parsing, Studio runtime validation or automatic correctness guarantee.'),
    }
    xml = '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(tree, encoding='unicode')
    return {'xml': xml, 'controller': controller, 'report': report}


def migrate_file(source_path: str, out_dir: str, *, dry_run=False) -> dict:
    """Create candidate GUI, rewritten controller and report without editing source."""
    source = Path(source_path)
    if source.suffix.lower() not in ('.lua', '.luau'):
        raise MigrationError('migration input must be .lua or .luau')
    plan = plan_migration(source.read_text(encoding='utf-8'))
    report = dict(plan['report'])
    report['source'] = str(source)
    report['destination'] = str(out_dir)
    report['dry_run'] = dry_run
    if dry_run:
        return report
    output = Path(out_dir)
    # Never overwrite or replace preexisting artifacts.
    for name in ('MigratedGui.rbxmx', 'MigratedUIController.client.luau', 'migration-report.json'):
        if (output / name).exists():
            raise MigrationError('refusing to overwrite existing migration artifacts')
    output.mkdir(parents=True, exist_ok=True)
    (output / 'MigratedGui.rbxmx').write_text(plan['xml'], encoding='utf-8')
    (output / 'MigratedUIController.client.luau').write_text(plan['controller'], encoding='utf-8')
    (output / 'migration-report.json').write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8'
    )
    return report
