"""JSON layout export."""

import json
import os

from .config import SCHEMA_VERSION
from .naming import leaf_name
from .scene_queries import tagged_instances
from .transforms import world_trs


class ExportError(Exception):
	"""Raised when a set file could not be written."""

	def __init__(self, set_name, error):
		super().__init__("Could not write JSON for set {0}: {1}".format(set_name, error))


def build_export_data(cmds, instances):
	"""Build the JSON-serializable layout description for (transform, asset_id) pairs."""
	data = {
		"schema_version": SCHEMA_VERSION,
		"source_scene": cmds.file(query=True, sceneName=True),
		"instances": [],
	}
	for transform, asset_id in instances:
		trs = world_trs(cmds, transform)
		data["instances"].append(
			{
				"name": asset_id,
				"asset_id": leaf_name(transform),
				"translate": trs["translate"],
				"rotate": trs["rotate"],
				"scale": trs["scale"],
			}
		)
	return data


def export_sets(cmds, target_sets, output_folder):
	"""Write one JSON file per set that has instances. Returns the written paths."""
	exported = []
	for instance_set in target_sets:
		instances = tagged_instances(cmds, [instance_set])
		if not instances:
			continue
		data = build_export_data(cmds, instances)
		set_name = leaf_name(instance_set)
		output_path = os.path.join(output_folder, set_name + ".json")
		try:
			with open(output_path, "w", encoding="utf-8") as output_file:
				json.dump(data, output_file, indent=2, ensure_ascii=False)
		except (OSError, TypeError, ValueError) as error:
			raise ExportError(set_name, error) from error
		exported.append(os.path.normpath(output_path))
	return exported
