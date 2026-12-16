"""Naming conventions for assets, nodes and sets."""

import re

from .config import EXPORT_SET_SUFFIX


def short_name(node_path):
	"""Return a node name without DAG path or namespace."""
	return node_path.rsplit("|", 1)[-1].rsplit(":", 1)[-1]


def leaf_name(node_path):
	"""Return the last DAG path element (namespace kept)."""
	return node_path.rsplit("|", 1)[-1]


def make_node_prefix(asset_id):
	"""Convert an asset ID into a valid Maya node-name prefix."""
	prefix = re.sub(r"[^A-Za-z0-9_]", "_", asset_id.strip())
	if not prefix:
		raise ValueError("Enter an asset ID before creating instances.")
	if not re.match(r"[A-Za-z_]", prefix):
		prefix = "asset_" + prefix
	return prefix


def instance_set_name(prefix):
	"""Return the set name used to track exported instances per asset."""
	return prefix + EXPORT_SET_SUFFIX


def is_valid_export_set_name(set_path):
	"""Return whether a set path matches the export-set naming convention."""
	return leaf_name(set_path).endswith(EXPORT_SET_SUFFIX)
