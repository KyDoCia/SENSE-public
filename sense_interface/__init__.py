"""SENSE Interface Engineering: portable UI review, layout, generation, and comparison."""
from .layout import validate_spec, plan_layout
from .visual import analyze_image, compare_images, contrast_ratio
from .render import build_interface
from .migration import MigrationError, migrate_file, plan_migration

__all__ = ["validate_spec", "plan_layout", "analyze_image", "compare_images",
           "contrast_ratio", "build_interface", "MigrationError", "migrate_file", "plan_migration"]
