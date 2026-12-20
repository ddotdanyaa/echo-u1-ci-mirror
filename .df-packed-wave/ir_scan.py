"""Reproducible, source-only Tree-sitter evidence. No evaluation or import resolution."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PurePosixPath

PINS = {
    "tree-sitter": "0.25.2",
    "tree-sitter-language-pack": "0.13.0",
    "tree-sitter-c-sharp": "0.25.0",
    "tree-sitter-embedded-template": "0.25.0",
    "tree-sitter-yaml": "0.7.2",
}
EXTENSIONS = {
    ".py": "python", ".pyi": "python", ".ts": "typescript", ".tsx": "tsx",
    ".mts": "typescript", ".cts": "typescript", ".js": "javascript",
    ".mjs": "javascript", ".cjs": "javascript", ".jsx": "javascript", ".go": "go",
    ".rs": "rust", ".rb": "ruby", ".rake": "ruby", ".java": "java", ".c": "c",
    ".h": "c", ".hpp": "cpp", ".hxx": "cpp", ".hh": "cpp", ".cpp": "cpp",
    ".cxx": "cpp", ".cc": "cpp", ".cs": "csharp", ".php": "php", ".sh": "bash",
    ".bash": "bash", ".ex": "elixir", ".exs": "elixir", ".yaml": "yaml",
    ".yml": "yaml", ".json": "json", ".toml": "toml", ".dockerfile": "dockerfile",
    ".md": "markdown", ".markdown": "markdown", ".mk": "make", ".mak": "make", ".ini": "ini",
}
NAMES = {
    "Gemfile": "ruby", "Rakefile": "ruby", "Capfile": "ruby",
    "Vagrantfile": "ruby", "Brewfile": "ruby", ".bashrc": "bash",
    "Makefile": "make", "makefile": "make", "GNUmakefile": "make",
    "setup.cfg": "ini", ".editorconfig": "ini", ".gitignore": "gitignore",
}
TYPE_NODES = {
    "class_definition", "class_declaration", "interface_declaration", "struct_item",
    "enum_item", "struct_declaration", "enum_declaration", "class", "impl_item",
    "trait_item", "struct_specifier", "class_specifier", "record_declaration",
    "interface_specifier", "module", "namespace_declaration",
}
METHOD_NODES = {"method", "singleton_method", "method_declaration", "method_definition",
                "constructor_declaration", "local_function_statement", "destructor_declaration"}
FUNCTION_NODES = {
    "function_definition", "function_declaration", "function_item", "lambda",
    "lambda_expression", "arrow_function", "function_expression", "closure_expression",
    "anonymous_function", "func_literal", "generator_function_declaration",
}
CALL_NODES = {
    "call", "call_expression", "method_invocation", "invocation_expression", "command",
    "macro_invocation", "function_call_expression", "member_call_expression",
    "scoped_call_expression", "object_creation_expression", "new_expression",
    "nullsafe_member_call_expression", "run_instruction", "jsx_element", "jsx_self_closing_element",
}
ASSIGN_NODES = {
    "assignment", "augmented_assignment", "assignment_expression", "short_var_declaration",
    "assignment_statement", "operator_assignment", "variable_assignment", "variable_declarator",
    "var_spec", "const_spec", "let_declaration",
}
IMPORT_NODES = {
    "import_statement", "import_from_statement", "import_declaration", "import_spec",
    "use_declaration", "using_directive", "preproc_include", "require_expression",
    "include_expression", "from_instruction", "extern_crate_declaration",
}
KEY_NODES = {
    "pair", "block_mapping_pair", "flow_pair", "field_definition", "attribute_item",
    "attribute", "keyword_argument", "property_assignment", "subscript", "index_expression",
    "element_access_expression", "member_access_expression", "array_element_initializer",
}
CONFIG_KEYS = {"if", "env", "args", "enabled", "disabled", "feature", "features", "flags",
               "inputs", "when", "condition", "default", "required"}
BRANCH_NODES = {"if_statement", "if_expression", "match_expression", "switch_statement",
                "conditional_expression", "ternary_expression", "unless", "else_clause",
                "catch_clause", "except_clause"}
# Node names are grammar-local. In particular Python 'attribute' is a member access.
ANNOTATION_NODES = {
    "python": {"decorator"},
    "typescript": {"decorator"},
    "tsx": {"decorator"},
    "java": {"annotation", "marker_annotation"},
    "rust": {"attribute_item", "inner_attribute_item"},
    "csharp": {"attribute"},
    "php": {"attribute"},
}
ANNOTATION_PARENTS = {
    ("python", "decorator"): {"decorated_definition"},
    ("csharp", "attribute"): {"attribute_list", "global_attribute_list"},
    ("php", "attribute"): {"attribute_group"},
}
TEST_NAME = re.compile(r"(?:^|/)(?:test|tests|spec|specs|__tests__)(?:/|$)|(?:^|/)(?:test_[^/]+|[^/]+(?:_test|_spec|\.test|\.spec))\.[^/]+$")
ENV_FLAG = re.compile(r"(?:^|[^\w])(?:[A-Z_]*(?:FLAG|FEATURE|ENABLE|DISABLE|CONFIG)[A-Z_]*|--[a-z][a-z0-9-]*)(?:$|[^\w])")
DISPATCH = re.compile(r"(?:^|[.::])(?:dispatch|register|route|emit|send|invoke|include|require|load|source|apply|getattr|setattr|addEventListener|use|task|namespace|before|after)(?:[!?])?$")
SHA = re.compile(r"^[0-9a-f]{64}$")
SCHEMA = "df.canonical_ir/1"


def canonical_id(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _span(node):
    return {"start_byte": node.start_byte, "end_byte": node.end_byte,
            "start_line": node.start_point.row, "end_line": node.end_point.row,
            "start_column": node.start_point.column, "end_column": node.end_point.column}


def _grammar(path):
    name = PurePosixPath(path).name
    if name.lower() == "dockerfile" or name.lower().startswith("dockerfile."):
        return "dockerfile"
    return NAMES.get(name, EXTENSIONS.get(PurePosixPath(name).suffix.lower()))


def _context(path, language):
    if path.startswith((".github/workflows/", ".gitea/workflows/", ".forgejo/workflows/")) or path in {
        ".gitlab-ci.yml", ".gitlab-ci.yaml", ".circleci/config.yml", "azure-pipelines.yml",
    }:
        return "ci"
    return "container" if language == "dockerfile" else "source"


def _parts(path):
    parts = path.split("/")
    if ("\\" in path or "\x00" in path or re.match(r"^[A-Za-z]:", path)
            or any(p in {"", ".", ".."} for p in parts)):
        raise ValueError("unsafe_path")
    return parts


def _read(root, name):
    """Use directory-relative descriptor traversal and never open donor symlinks."""
    parts = _parts(name)
    if os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("safe_read_not_supported")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for index, part in enumerate(parts):
            mode = os.stat(part, dir_fd=fd, follow_symlinks=False).st_mode
            if stat.S_ISLNK(mode):
                raise ValueError("unsafe_path")
            last = index == len(parts) - 1
            if not (stat.S_ISREG(mode) if last else stat.S_ISDIR(mode)):
                raise ValueError("nonregular_path")
            flags = os.O_RDONLY | os.O_NOFOLLOW
            child = os.open(part, flags | (os.O_NONBLOCK if last else os.O_DIRECTORY), dir_fd=fd)
            os.close(fd)
            fd = child
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("nonregular_path")
        with os.fdopen(os.dup(fd), "rb") as stream:
            return stream.read()
    finally:
        os.close(fd)


def _walk(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.children))


def _field(node, *names):
    for name in names:
        child = node.child_by_field_name(name)
        if child is not None:
            return child
    return None


def _name_node(node):
    name = _field(node, "name", "declarator")
    while name is not None and name.type in {"function_declarator", "pointer_declarator",
                                             "reference_declarator", "parenthesized_declarator"}:
        name = _field(name, "declarator") or next(iter(name.named_children), None)
    return name


def _literal(s):
    if len(s) >= 2 and s[0] == s[-1] and s[0] in {"'", '"', "`"}:
        return s[1:-1]
    return s


def _extract(file, source, root):
    path, sha, language = (file[k] for k in ("path", "sha256", "language"))
    findings, deps = [], []
    scopes = {}
    write_nodes, nonreads = set(), set()
    test = file["scope"] in {"test", "tests", "spec"} or bool(TEST_NAME.search(path))

    def snippet(node):
        return source[node.start_byte:node.end_byte].decode("utf-8")

    def evidence(kind, node, owner, **extra):
        item = {"kind": kind, "node_type": node.type, "span": _span(node),
                "owner": owner, **extra}
        item["id"] = canonical_id([path, sha, item])
        item["text"] = snippet(node) if node.id != root.id and kind not in {
            "function", "method", "type", "module"
        } else item.get("name", path)
        findings.append(item)
        return item

    module = evidence("module", root, None, name=path)
    module["owner"] = module["id"]

    def candidate(item, kind, target, reason):
        if not target:
            return
        dep = {"path": path, "evidence_id": item["id"], "kind": kind, "target": target,
               "status": "unresolved_candidate", "reason": reason}
        deps.append(dict(dep, id=canonical_id(dep)))

    for node in _walk(root):
        if node.id == root.id or not node.is_named:
            continue
        typ = node.type
        parent = node.parent
        owner = module["id"]
        owner_kind = "module"
        prior = parent
        while prior is not None:
            if prior.id in scopes:
                owner, owner_kind = scopes[prior.id]
                break
            prior = prior.parent
        head = _field(node, "function", "target", "method", "name", "macro", "constructor", "type")
        if typ == "run_instruction" and node.named_children:
            head = node.named_children[0]
        if typ == "jsx_element":
            head = (node.named_children[0].child_by_field_name("name") if node.named_children else None)
        target = snippet(head) if head is not None else ""
        if typ in {"method_invocation", "call", "member_call_expression",
                   "nullsafe_member_call_expression"} and target:
            receiver = _field(node, "object", "receiver")
            if receiver is not None:
                target = snippet(receiver) + "." + target
        name = _name_node(node)
        elixir_binding = None
        if language == "elixir" and typ == "call" and target in {
            "def", "defp", "defmacro", "defmacrop", "defmodule", "defprotocol", "defimpl",
        }:
            args = next((c for c in node.named_children if c.type == "arguments"), None)
            elixir_binding = args.named_children[0] if args is not None and args.named_children else None
            if elixir_binding is not None:
                nonreads.add(elixir_binding.id)
                name = _field(elixir_binding, "target") or elixir_binding
        declaration = None
        if typ in TYPE_NODES or target in {"defmodule", "defprotocol", "defimpl"} and elixir_binding is not None:
            declaration = "module" if typ in {"module", "namespace_declaration"} or elixir_binding is not None else "type"
        elif typ in METHOD_NODES or typ in FUNCTION_NODES and owner_kind == "type":
            declaration = "method"
        elif typ in FUNCTION_NODES or elixir_binding is not None:
            declaration = "function"
        if declaration:
            label = snippet(name) if name is not None else "<anonymous>"
            if name is not None:
                nonreads.add(name.id)
            item = evidence(declaration, node, owner, name=label)
            scopes[node.id] = (item["id"], declaration)
        elif typ in CALL_NODES and node.id not in nonreads:
            item = evidence("call", node, owner, target=target or None)
            candidate(item, "call", target, "syntactic_callee_not_resolved")
            if DISPATCH.search(target):
                d = evidence("dispatch", node, owner, target=target)
                candidate(d, "dispatch", target, "callee_shape_only")
                args = _field(node, "arguments")
                if args is None and language == "elixir":
                    args = next((child for child in node.named_children if child.type == "arguments"), None)
                if args is not None:
                    for idx, arg in enumerate(args.named_children):
                        if arg.type not in {"string", "string_literal", "raw_string_literal",
                                            "simple_symbol", "atom"}:
                            continue
                        if any(child.type in {"interpolation", "string_interpolation",
                                              "template_substitution", "escape_sequence"}
                               for child in _walk(arg)):
                            continue
                        literal = _literal(snippet(arg)).removeprefix(":")
                        marker = evidence("dispatch_literal", arg, owner, target=literal,
                                          callee=target, argument_index=idx)
                        candidate(marker, "dispatch_literal", literal, "static_argument_not_resolved")
            if test and target:
                ref = evidence("test_reference", node, owner, target=target, basis="test_file_call")
                candidate(ref, "test_reference", target, "test_file_call_not_a_coverage_claim")
        if typ in IMPORT_NODES:
            imported = _field(node, "module_name", "path", "argument", "source")
            if imported is None and typ == "from_instruction" and node.named_children:
                imported = node.named_children[0]
            key = _literal(snippet(imported or node))
            item = evidence("import", node, owner, target=key)
            candidate(item, "import", key, "import_or_image_reference_not_resolved")
        annotation_parents = ANNOTATION_PARENTS.get((language, typ))
        if (typ in ANNOTATION_NODES.get(language, ())
                and (annotation_parents is None or parent is not None and parent.type in annotation_parents)):
            item = evidence("decorator", node, owner)
            candidate(item, "decorator", snippet(node), "annotation_or_attribute_not_evaluated")
        if typ in ASSIGN_NODES:
            left = _field(node, "left", "name", "pattern")
            if left is not None:
                write_nodes.add(left.id)
                evidence("write", left, owner, basis="syntactic_assignment_target")
                if typ in {"augmented_assignment", "operator_assignment"}:
                    evidence("read", left, owner, basis="syntactic_augmented_assignment")
        if typ == "identifier" and node.id not in nonreads and node.id not in write_nodes:
            evidence("read", node, owner, basis="identifier_reference_candidate")
        if language == "markdown" and typ in {"atx_heading", "setext_heading"}:
            evidence("heading", node, owner)
        if language == "ini" and typ == "setting_name":
            key = snippet(node)
            evidence("string_key", node, owner, key=key)
            if key.lower() in CONFIG_KEYS:
                evidence("flag", node, owner, basis="config_key_candidate")
        if language == "gitignore" and typ == "pattern":
            evidence("ignore_pattern", node, owner,
                     negated=any(child.type == "negation" for child in node.named_children))
        if language == "make":
            if typ == "targets":
                for child in node.named_children:
                    evidence("dispatch", child, owner, basis="make_rule_target")
            elif typ == "prerequisites":
                for child in node.named_children:
                    target = snippet(child)
                    item = evidence("dispatch", child, owner, basis="make_prerequisite", target=target)
                    candidate(item, "make_prerequisite", target, "make_target_or_file_not_resolved")
            elif typ == "recipe_line":
                item = evidence("dispatch", node, owner, basis="make_recipe_line")
                candidate(item, "make_recipe", snippet(node), "shell_text_not_evaluated")
        if typ in KEY_NODES:
            key_node = _field(node, "key", "index", "subscript")
            if key_node is None and language == "toml" and node.named_children:
                key_node = node.named_children[0]
            if key_node is not None and (typ not in {"subscript", "index_expression",
                                                     "element_access_expression"}
                                        or key_node.type in {"string", "string_literal", "raw_string_literal"}):
                key = _literal(snippet(key_node))
                evidence("string_key", key_node, owner, key=key)
                if key.lower() in CONFIG_KEYS:
                    evidence("flag", key_node, owner, basis="config_key_candidate")
                if file["context"] == "ci" and key in {"uses", "run"}:
                    val = _field(node, "value")
                    if val is not None:
                        target = _literal(snippet(val))
                        d = evidence("dispatch", val, owner, target=target, basis=f"ci_{key}")
                        candidate(d, "ci_step", target, "ci_action_or_shell_not_executed")
        if typ in BRANCH_NODES:
            condition = _field(node, "condition", "value")
            if condition is not None:
                evidence("flag", condition, owner, basis="syntactic_branch_condition")
        if typ in {"string", "string_literal", "raw_string_literal", "word"} and ENV_FLAG.search(snippet(node)):
            evidence("flag", node, owner, basis="textual_flag_candidate")
    # Duplicate syntax classifications can point at exactly the same range.
    return list({x["id"]: x for x in findings}.values()), list({x["id"]: x for x in deps}.values())


def scan_tree(root: Path, manifest: list[dict]) -> dict:
    """Scan only listed bytes. Syntax evidence is never a completeness or runtime claim."""
    root = Path(root)
    bundle = {}
    for package in PINS:
        try:
            bundle[package] = version(package)
        except PackageNotFoundError:
            bundle[package] = None
    outcome = {"schema": SCHEMA, "parser_bundle": bundle, "files": [], "unsupported": [],
               "dependencies": [], "semantic_completeness": "not_claimed"}
    by_name = {}
    for row in manifest:
        if not isinstance(row, dict):
            raise ValueError("each manifest row must be an object")
        path, digest, scope = (row.get(k) for k in ("path", "sha256", "scope"))
        if not isinstance(path, str) or not isinstance(digest, str) or SHA.fullmatch(digest) is None or not isinstance(scope, str) or not scope:
            raise ValueError("invalid path, sha256 or scope in manifest")
        if path in by_name:
            raise ValueError("duplicate manifest path: " + path)
        by_name[path] = (digest, scope)
    parsers = {}
    for path, (digest, scope) in sorted(by_name.items()):
        lang = _grammar(path)
        file = {"path": path, "sha256": digest, "scope": scope, "language": lang,
                "context": _context(path, lang), "status": "unsupported",
                "root": None, "findings": []}
        outcome["files"].append(file)
        problem = {"path": path, "language": lang}

        def unsupported(reason, **details):
            outcome["unsupported"].append(dict(problem, reason=reason, **details))

        try:
            _parts(path)
        except ValueError as exc:
            unsupported(str(exc))
            continue
        if scope.upper() == "SYMLINK_NOT_FOLLOWED":
            unsupported("symlink_not_followed")
            continue
        if scope.upper() == "NON_CODE":
            unsupported("out_of_source_scope")
            continue
        try:
            raw = _read(root, path)
        except ValueError as exc:
            unsupported(str(exc))
            continue
        except OSError:
            unsupported("unreadable_regular_file")
            continue
        observed = hashlib.sha256(raw).hexdigest()
        if observed != digest:
            unsupported("sha256_mismatch", observed_sha256=observed)
            continue
        if lang is None:
            unsupported("no_adapter")
            continue
        try:
            raw.decode("utf-8")
            if b"\x00" in raw:
                raise ValueError("NUL")
        except (UnicodeError, ValueError):
            unsupported("non_utf8_or_binary")
            continue
        if bundle != PINS:
            unsupported("parser_plugin_unavailable_or_unpinned")
            continue
        try:
            from tree_sitter_language_pack import get_parser
            if lang not in parsers:
                parsers[lang] = get_parser(lang)
            parsed = parsers[lang].parse(raw)
        except Exception as exc:
            unsupported("parser_plugin_failed", exception=type(exc).__name__)
            continue
        if parsed is None:
            unsupported("parser_returned_no_tree")
            continue
        runtime_root = parsed.root_node
        file["root"] = {"node_type": runtime_root.type, "span": _span(runtime_root)}
        if runtime_root.has_error:
            errors = [{"node_type": n.type, "span": _span(n), "missing": n.is_missing}
                      for n in _walk(runtime_root) if n.is_error or n.is_missing]
            unsupported("parse_error", parse_diagnostics=errors)
            continue
        try:
            file["findings"], deps = _extract(file, raw, runtime_root)
        except (ValueError, AttributeError, IndexError, TypeError) as exc:
            unsupported("extractor_failed", exception=type(exc).__name__)
            continue
        file["status"] = "parsed"
        outcome["dependencies"].extend(deps)
    outcome["ir_id"] = canonical_id(outcome)
    return outcome
