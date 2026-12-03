"""Portable migration-team utilities. Python standard library; no model calls."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

SYSTEM_DIR = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {".git", ".vs", ".venv", "venv", "bin", "obj", "node_modules", "__pycache__", "evidence"}
EXCLUDED_NAMES = {".dev.vars", ".env", ".env.demo", ".env.issuer"}
REF_GROUPS = ("legacy", "target", "specs", "tests")
ROLE_IDS = {"orchestrator", "cobol-developer", "cobol-analyst", "spec-engineer", "dotnet-developer", "test-engineer", "equivalence-reviewer", "librarian"}


class ContractError(ValueError):
    pass


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inside(root, relative):
    """Resolve a portable relative path without escaping root, including symlinks."""
    if not isinstance(relative, str) or not relative or "\\" in relative or ":" in relative:
        raise ContractError(f"Ruta relativa no portable: {relative!r}")
    portable = PurePosixPath(relative)
    if portable.is_absolute() or ".." in portable.parts or not portable.parts:
        raise ContractError(f"Ruta fuera del alcance: {relative!r}")
    base = Path(root).resolve()
    target = (base / relative).resolve()
    if not target.is_relative_to(base):
        raise ContractError(f"Ruta fuera del alcance: {relative!r}")
    return target


def emit(value, output=None):
    content = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if output:
        write_new(output, content)
    else:
        print(content, end="")


def write_new(output, content):
    destination = Path(output)
    if destination.exists():
        raise ContractError(f"El archivo de salida ya existe: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)


def manifest(system_dir=SYSTEM_DIR):
    data = read_json(Path(system_dir) / "system.json")
    if not isinstance(data, dict) or data.get("schema_version") != "1.0":
        raise ContractError("Manifest de sistema inválido")
    return data


def application(data, app_id, root):
    found = next((app for app in data["applications"] if app["id"] == app_id), None)
    if found is None:
        raise ContractError(f"Aplicación desconocida: {app_id}")
    folder = inside(root, found["path"])
    if not folder.is_dir():
        raise ContractError(f"No existe la carpeta de aplicación: {folder}")
    return found, folder


def catalog_report(root, data, catalog):
    errors = []
    if not isinstance(catalog, dict) or catalog.get("schema_version") != "1.0" or not isinstance(catalog.get("features"), list):
        return {"status": "FAIL", "scope": "catalog_integrity", "errors": ["Catálogo inválido"], "feature_count": 0}
    features = catalog["features"]
    ids = [feature.get("id") for feature in features if isinstance(feature, dict)]
    if len(ids) != len(features) or any(not isinstance(item, str) or not re.fullmatch(r"FUN-\d+", item) for item in ids):
        errors.append("Identificadores de funcionalidad inválidos")
    if len(set(item for item in ids if isinstance(item, str))) != len(ids):
        errors.append("Identificadores de funcionalidad duplicados")
    known = {item for item in ids if isinstance(item, str)}
    for feature in features:
        if not isinstance(feature, dict):
            errors.append("Ficha no es objeto")
            continue
        label = str(feature.get("id", "sin-id"))
        try:
            _, app_path = application(data, feature.get("application_id"), root)
            for key in ("name", "description"):
                if not isinstance(feature.get(key), str) or not feature[key].strip():
                    raise ContractError(f"{key} debe ser texto no vacío")
            for key in ("aliases", "depends_on", "gaps"):
                if not isinstance(feature.get(key), list) or any(not isinstance(value, str) for value in feature[key]):
                    raise ContractError(f"{key} debe ser lista de textos")
            if any(dep not in known or dep == label for dep in feature["depends_on"]):
                raise ContractError("Dependencias desconocidas o autorreferencia")
            verification = feature.get("verification")
            if not isinstance(verification, dict) or verification.get("status") not in {"NOT_RUN", "PASS", "FAIL"}:
                raise ContractError("Estado de verificación inválido")
            groups = [(key, feature.get(key)) for key in REF_GROUPS]
            groups.append(("verification.evidence", verification.get("evidence")))
            for group, refs in groups:
                if not isinstance(refs, list):
                    raise ContractError(f"{group} debe ser lista")
                for ref in refs:
                    if not isinstance(ref, dict):
                        raise ContractError(f"{group}: referencia inválida")
                    path = inside(root, ref.get("path"))
                    if not path.is_relative_to(app_path):
                        raise ContractError(f"Referencia fuera de la aplicación: {ref.get('path')}")
                    if not path.is_file():
                        raise ContractError(f"Referencia ausente: {ref.get('path')}")
                    expected = ref.get("sha256")
                    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
                        raise ContractError(f"SHA-256 inválido: {ref.get('path')}")
                    if sha256(path) != expected:
                        raise ContractError(f"Referencia desactualizada (hash): {ref.get('path')}")
                    locator = ref.get("locator")
                    if not isinstance(locator, str):
                        raise ContractError("locator debe ser texto, vacío para referencia al archivo")
                    if locator and locator not in path.read_text(encoding="utf-8-sig"):
                        raise ContractError(f"Localizador ausente: {ref.get('path')} / {locator}")
            if verification["status"] == "PASS" and any(not feature[key] for key in ("legacy", "target", "tests")):
                raise ContractError("PASS requiere referencias legacy, target y tests")
            if verification["status"] == "PASS" and not verification["evidence"]:
                raise ContractError("PASS requiere evidencia de QA")
        except (ContractError, OSError, UnicodeError) as exc:
            errors.append(f"{label}: {exc}")
    return {"status": "FAIL" if errors else "PASS", "scope": "catalog_integrity", "feature_count": len(features), "errors": errors}


def folded(text):
    return "".join(char for char in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(char))


def query_catalog(catalog, text="", app_id=None):
    features = catalog["features"]
    term = folded(text)
    matches = [feature for feature in features if (not app_id or feature["application_id"] == app_id) and term in folded(json.dumps(feature, ensure_ascii=False))]
    affected = {feature["id"] for feature in matches}
    while True:
        expanded = affected | {feature["id"] for feature in features if set(feature.get("depends_on", [])) & affected}
        if expanded == affected:
            break
        affected = expanded
    return {"matches": matches, "affected_feature_ids": sorted(affected), "note": "Incluye consumidores transitivos registrados; ejecutar catalog check para comprobar vigencia."}


def validate_handoff(task, result, data):
    errors = []
    if not isinstance(task, dict) or not isinstance(result, dict):
        return ["Tarea y resultado deben ser objetos JSON"]
    roles = {role["id"] for role in data["roles"]}
    apps = {app["id"] for app in data["applications"]}
    for key in ("schema_version", "task_id", "application_id", "feature_ids", "role", "objective", "inputs", "outputs", "depends_on", "done_when"):
        if key not in task:
            errors.append(f"task: falta {key}")
    for key in ("feature_ids", "inputs", "outputs", "depends_on", "done_when"):
        if not isinstance(task.get(key), list):
            errors.append(f"task: {key} no es lista")
    if task.get("schema_version") != "1.0" or task.get("role") not in roles or task.get("application_id") not in apps:
        errors.append("task: versión, rol o aplicación inválidos")
    if task.get("task_id") in task.get("depends_on", []):
        errors.append("task: dependencia de sí misma")
    for key in ("schema_version", "task_id", "role", "status", "artifacts", "evidence", "findings", "not_run", "next_action"):
        if key not in result:
            errors.append(f"result: falta {key}")
    if result.get("schema_version") != "1.0" or result.get("role") not in roles or result.get("status") not in {"DONE", "BLOCKED", "NEEDS_DECISION"}:
        errors.append("result: versión, rol o estado inválidos")
    if result.get("task_id") != task.get("task_id"):
        errors.append("result: task_id no corresponde a la tarea asignada")
    if result.get("role") != task.get("role"):
        errors.append("result: role no corresponde al responsable asignado")
    if result.get("status") == "DONE" and not result.get("evidence"):
        errors.append("result: DONE requiere evidencia de cierre")
    for key in ("artifacts", "evidence", "findings", "not_run"):
        if not isinstance(result.get(key), list):
            errors.append(f"result: {key} no es lista")
    return errors


def validate_system(root, system_dir=SYSTEM_DIR):
    data = manifest(system_dir)
    errors = []
    for relative in data.get("required_files", []):
        if not inside(system_dir, relative).is_file():
            errors.append(f"Archivo de sistema ausente: {relative}")
    roles = data.get("roles", [])
    role_ids = [role["id"] for role in roles]
    if len(role_ids) != len(set(role_ids)) or set(role_ids) != ROLE_IDS:
        errors.append("Deben existir exactamente los ocho roles canónicos con identificadores únicos")
    tools_data = read_json(Path(system_dir) / "tools.json")
    tool_ids = [tool["id"] for tool in tools_data["tools"]]
    if len(tool_ids) != len(set(tool_ids)):
        errors.append("Herramientas duplicadas")
    for role in roles:
        if not inside(system_dir, role["definition"]).is_file():
            errors.append(f"Definición de rol ausente: {role['id']}")
        if not set(role["allowed_tools"]).issubset(set(tool_ids)):
            errors.append(f"Capacidad desconocida: {role['id']}")
    app_ids = [app["id"] for app in data.get("applications", [])]
    if len(app_ids) != len(set(app_ids)):
        errors.append("Aplicaciones duplicadas")
    for app in data.get("applications", []):
        if not inside(root, app["path"]).is_dir():
            errors.append(f"Aplicación ausente: {app['id']}")
    if all((Path(system_dir) / path).is_file() for path in ("templates/task.json", "templates/result.json")):
        errors.extend(validate_handoff(read_json(Path(system_dir) / "templates/task.json"), read_json(Path(system_dir) / "templates/result.json"), data))
    if (Path(system_dir) / "catalog/features.json").is_file():
        errors.extend(catalog_report(root, data, read_json(Path(system_dir) / "catalog/features.json"))["errors"])
    return {"status": "FAIL" if errors else "PASS", "scope": "system_integrity", "role_count": len(roles), "application_count": len(app_ids), "errors": errors}


def make_brief(root, role_id, app_id, objective, system_dir=SYSTEM_DIR, analysis_pass="initial"):
    data = manifest(system_dir)
    role = next((value for value in data["roles"] if value["id"] == role_id), None)
    if role is None:
        raise ContractError(f"Rol desconocido: {role_id}")
    app, folder = application(data, app_id, root)
    initial_extraction = role_id == "cobol-analyst" and analysis_pass == "initial"
    selected = []
    if not initial_extraction:
        catalog = read_json(Path(system_dir) / "catalog/features.json")
        selected = [feature for feature in catalog["features"] if feature["application_id"] == app_id]
    tools_data = read_json(Path(system_dir) / "tools.json")
    allowed = [tool for tool in tools_data["tools"] if tool["id"] in role["allowed_tools"] and not (initial_extraction and tool["id"] in {"catalog.query", "catalog.check"})]
    sections = [f"# Encargo portable: {role_id}", f"Aplicación: {app_id} — {app['name']}\nRaíz: {Path(root).resolve()}\nAlcance de aplicación: {folder}", f"## Objetivo\n{objective}"]
    for relative in ("contracts/operating-contract.md", "contracts/handoffs.md", "workflow.md", role["definition"]):
        sections.append(f"## Fuente canónica: {relative}\n" + inside(system_dir, relative).read_text(encoding="utf-8-sig"))
    sections.append("## Capacidades asignadas (el anfitrión aplica permisos)\n```json\n" + json.dumps(allowed, ensure_ascii=False, indent=2) + "\n```")
    if not initial_extraction:
        sections.append("## Catálogo de aplicación (datos de consulta; validar vigencia)\n```json\n" + json.dumps(selected, ensure_ascii=False, indent=2) + "\n```")
    else:
        sections.append("## Primera extracción: restricción de contexto\nNo consultar el catálogo, la consigna original, las especificaciones derivadas ni las explicaciones del autor. Leer únicamente el paquete de fuentes COBOL, copybooks, configuración y ejecuciones de referencia asignado. catalog.query y catalog.check se excluyen de este encargo. El anfitrión debe aislar el historial previo. El contraste con catálogo y consigna solo procede después de congelar esta extracción, mediante otro encargo --analysis-pass refinement.")
    sections.append("## Ejecución\nConfirmá herramientas disponibles y entradas antes de actuar. El encargo no inicia agentes ni concede permisos externos. Entregá el resultado según el contrato común.")
    return "\n\n".join(sections) + "\n"


def snapshot(root, app_id, output, system_dir=SYSTEM_DIR):
    data = manifest(system_dir)
    _, app_path = application(data, app_id, root)
    output_path = Path(output).resolve()
    if output_path.exists():
        raise ContractError(f"El archivo de salida ya existe: {output_path}")
    records = []
    excluded = []
    for item in sorted(app_path.rglob("*")):
        relative_app = item.relative_to(app_path)
        if any(part in EXCLUDED_DIRS for part in relative_app.parts):
            continue
        if item.is_symlink():
            raise ContractError(f"Snapshot no sigue enlaces simbólicos: {item}")
        if not item.is_file():
            continue
        if item.name in EXCLUDED_NAMES or item.name.startswith(".env") or item.suffix.lower() in {".key", ".pfx", ".p12"} or item.resolve() == output_path:
            excluded.append(item.relative_to(root).as_posix())
            continue
        if not item.resolve().is_relative_to(app_path):
            raise ContractError(f"Archivo fuera de la aplicación: {item}")
        records.append({"path": item.relative_to(root).as_posix(), "sha256": sha256(item)})
    report = {"schema_version": "1.0", "application_id": app_id, "generated_at": datetime.now(timezone.utc).isoformat(), "files": records, "excluded_directories": sorted(EXCLUDED_DIRS), "excluded_files": excluded, "secret_patterns": [".env*", "*.key", "*.pfx", "*.p12"]}
    emit(report, output)
    return report


def compare_files(expected, actual):
    first, second = Path(expected), Path(actual)
    if not first.is_file() or not second.is_file():
        raise ContractError("compare requiere dos archivos existentes")
    offset = 0
    first_difference = None
    with first.open("rb") as left, second.open("rb") as right:
        while True:
            a, b = left.read(65536), right.read(65536)
            if not a and not b:
                break
            if a != b and first_difference is None:
                common = min(len(a), len(b))
                index = next((index for index in range(common) if a[index] != b[index]), common)
                first_difference = offset + index
            offset += max(len(a), len(b))
    return {"status": "PASS" if first_difference is None else "FAIL", "scope": "exact_file_bytes", "expected": {"path": str(first), "sha256": sha256(first), "bytes": first.stat().st_size}, "actual": {"path": str(second), "sha256": sha256(second), "bytes": second.stat().st_size}, "first_difference_offset": first_difference}


def doctor():
    dotnet = shutil.which("dotnet")
    cobol = [{"name": name, "path": shutil.which(name)} for name in ("cob", "cobol", "cobc") if shutil.which(name)]
    return {"python": {"status": "AVAILABLE", "version": sys.version.split()[0]}, "dotnet": {"status": "AVAILABLE" if dotnet else "NOT_FOUND", "path": dotnet}, "cobol": {"status": "DETECTED" if cobol else "NOT_FOUND", "candidates": cobol}, "note": "Solo detección de PATH. No verifica versión, licencia ni compatibilidad. No sustituir Visual COBOL por otro compilador sin decisión explícita."}


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=SYSTEM_DIR.parent, help="Raíz de COBOL-Migrations")
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("validate")
    commands.add_parser("doctor")
    brief = commands.add_parser("brief")
    brief.add_argument("--role", required=True)
    brief.add_argument("--application", required=True)
    brief.add_argument("--objective", required=True)
    brief.add_argument("--analysis-pass", choices=("initial", "refinement"), default="initial", help="Para cobol-analyst: extracción inicial aislada o contraste posterior")
    brief.add_argument("--output", type=Path)
    catalog = commands.add_parser("catalog").add_subparsers(dest="catalog_command", required=True)
    query = catalog.add_parser("query")
    query.add_argument("--text", default="")
    query.add_argument("--application")
    catalog.add_parser("check")
    snap = commands.add_parser("snapshot")
    snap.add_argument("--application", required=True)
    snap.add_argument("--output", type=Path, required=True)
    compare = commands.add_parser("compare")
    compare.add_argument("--expected", type=Path, required=True)
    compare.add_argument("--actual", type=Path, required=True)
    compare.add_argument("--output", type=Path)
    return cli


def main(argv=None):
    args = parser().parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == "validate":
            report = validate_system(root)
            emit(report)
            return int(report["status"] == "FAIL")
        if args.command == "doctor":
            emit(doctor())
        elif args.command == "brief":
            content = make_brief(root, args.role, args.application, args.objective, analysis_pass=args.analysis_pass)
            if args.output:
                write_new(args.output, content)
            else:
                print(content, end="")
        elif args.command == "catalog":
            data = manifest()
            catalog = read_json(SYSTEM_DIR / "catalog/features.json")
            if args.catalog_command == "check":
                report = catalog_report(root, data, catalog)
                emit(report)
                return int(report["status"] == "FAIL")
            if args.application:
                application(data, args.application, root)
            emit(query_catalog(catalog, args.text, args.application))
        elif args.command == "snapshot":
            report = snapshot(root, args.application, args.output)
            emit({"status": "CREATED", "path": str(args.output), "file_count": len(report["files"])})
        elif args.command == "compare":
            report = compare_files(args.expected, args.actual)
            emit(report, args.output)
            return int(report["status"] == "FAIL")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
