"""Automated AST fitness functions enforcing Clean Architecture dependency boundaries."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from src.composition.container import ApplicationContainer, build_container
from src.infrastructure.cache.redis_adapters import InMemoryLockManager, RedisLockManager

BACKEND_DIR: Path = Path(__file__).resolve().parents[2]
DOMAIN_DIR: Path = BACKEND_DIR / "src" / "domain"
APPLICATION_DIR: Path = BACKEND_DIR / "src" / "application"

FORBIDDEN_FRAMEWORK_ROOTS: frozenset[str] = frozenset(
    {
        "django",
        "rest_framework",
        "rest_framework_simplejwt",
        "celery",
        "redis",
        "psycopg",
        "psycopg2",
        "drf_spectacular",
        "prometheus_client",
        "structlog",
    }
)

FORBIDDEN_OUTER_LAYERS_IN_DOMAIN: frozenset[str] = frozenset(
    {
        "application",
        "infrastructure",
        "presentation",
        "composition",
        "config",
    }
)

FORBIDDEN_OUTER_LAYERS_IN_APPLICATION: frozenset[str] = frozenset(
    {
        "infrastructure",
        "presentation",
        "composition",
        "config",
    }
)


def find_forbidden_imports_in_source(
    source: str,
    *,
    file_label: str,
    forbidden_roots: frozenset[str],
    forbidden_src_subpackages: frozenset[str],
) -> list[str]:
    """Parse Python source into an AST and report any prohibited import statements."""
    tree = ast.parse(source, filename=file_label)
    violations: list[str] = []

    for node in ast.walk(tree):
        imported_modules: list[tuple[int, str]] = []
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_modules.append((node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported_modules.append((node.lineno, node.module))

        for lineno, module_path in imported_modules:
            parts = module_path.split(".")
            top_level = parts[0]
            if top_level in forbidden_roots:
                violations.append(
                    f"{file_label}:{lineno} imports forbidden package '{module_path}'"
                )
            elif (
                top_level == "src" and len(parts) > 1 and parts[1] in forbidden_src_subpackages
            ) or top_level in forbidden_src_subpackages:
                violations.append(
                    f"{file_label}:{lineno} violates inward dependency rule via '{module_path}'"
                )

    return violations


def _scan_directory(
    target_dir: Path,
    *,
    forbidden_roots: frozenset[str],
    forbidden_src_subpackages: frozenset[str],
) -> list[str]:
    py_files = sorted(target_dir.rglob("*.py"))
    assert py_files, f"Expected Python modules under {target_dir}, found none."

    all_violations: list[str] = []
    for py_file in py_files:
        rel_label = py_file.relative_to(BACKEND_DIR).as_posix()
        source = py_file.read_text(encoding="utf-8")
        all_violations.extend(
            find_forbidden_imports_in_source(
                source,
                file_label=rel_label,
                forbidden_roots=forbidden_roots,
                forbidden_src_subpackages=forbidden_src_subpackages,
            )
        )
    return all_violations


def test_domain_layer_has_zero_framework_or_outer_layer_imports() -> None:
    """Enforce that `src/domain/` is 100% pure Python with zero framework dependencies."""
    violations = _scan_directory(
        DOMAIN_DIR,
        forbidden_roots=FORBIDDEN_FRAMEWORK_ROOTS,
        forbidden_src_subpackages=FORBIDDEN_OUTER_LAYERS_IN_DOMAIN,
    )
    assert not violations, "Clean Architecture violation(s) in domain layer:\n" + "\n".join(
        violations
    )


def test_application_layer_depends_only_on_domain_and_stdlib() -> None:
    """Enforce that `src/application/` never imports frameworks or infrastructure adapters."""
    violations = _scan_directory(
        APPLICATION_DIR,
        forbidden_roots=FORBIDDEN_FRAMEWORK_ROOTS,
        forbidden_src_subpackages=FORBIDDEN_OUTER_LAYERS_IN_APPLICATION,
    )
    assert not violations, "Clean Architecture violation(s) in application layer:\n" + "\n".join(
        violations
    )


@pytest.mark.parametrize(
    ("snippet", "expected_fragment"),
    [
        ("import django\n", "django"),
        ("from django.db import models\n", "django.db"),
        ("from rest_framework.views import APIView\n", "rest_framework.views"),
        ("from rest_framework_simplejwt.tokens import RefreshToken\n", "rest_framework_simplejwt"),
        ("import celery\n", "celery"),
        ("from redis.asyncio import Redis\n", "redis.asyncio"),
        ("import psycopg.rows\n", "psycopg.rows"),
        ("from prometheus_client import Counter\n", "prometheus_client"),
        (
            "from src.infrastructure.persistence.models import TimeStampedModel\n",
            "src.infrastructure",
        ),
    ],
)
def test_ast_scanner_detects_prohibited_imports(snippet: str, expected_fragment: str) -> None:
    """Verify the AST boundary detector catches direct, submodule, and outer-ring imports."""
    violations = find_forbidden_imports_in_source(
        snippet,
        file_label="synthetic_domain_file.py",
        forbidden_roots=FORBIDDEN_FRAMEWORK_ROOTS,
        forbidden_src_subpackages=FORBIDDEN_OUTER_LAYERS_IN_DOMAIN,
    )
    assert len(violations) == 1
    assert expected_fragment in violations[0]


def test_composition_root_wires_concrete_adapters_cleanly() -> None:
    """Verify explicit Composition Root constructs immutable container for both lock backends."""
    in_mem_container = build_container(use_in_memory_locks=True)
    assert isinstance(in_mem_container, ApplicationContainer)
    assert isinstance(in_mem_container.lock_manager, InMemoryLockManager)

    redis_container = build_container(
        use_in_memory_locks=False,
        redis_url="redis://localhost:6379/0",
    )
    assert isinstance(redis_container, ApplicationContainer)
    assert isinstance(redis_container.lock_manager, RedisLockManager)
