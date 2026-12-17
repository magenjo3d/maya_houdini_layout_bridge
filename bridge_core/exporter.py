"""JSON layout export."""

import datetime
import json
import os

from .config import MASTER_FILE_NAME, SCHEMA_VERSION
from .naming import leaf_name
from .scene_queries import tagged_instances
from .transforms import world_trs


class ExportError(Exception):
	"""Raised when a set file could not be written."""

	def __init__(self, set_name, error):
		super().__init__("Could not write JSON for set {0}: {1}".format(set_name, error))


def build_export_data(cmds, instances):
	"""Build the JSON-serializable layout description for (transform, asset_id) pairs.

	Instances are grouped by asset so each asset name is written only once.
	"""
	data = {
		"schema_version": SCHEMA_VERSION,
		"source_scene": cmds.file(query=True, sceneName=True),
		"assets": [],
	}
	assets_by_name = {}
	for transform, asset_id in instances:
		asset = assets_by_name.get(asset_id)
		if asset is None:
			asset = {"name": asset_id, "copies": 0, "instances": []}
			assets_by_name[asset_id] = asset
			data["assets"].append(asset)
		trs = world_trs(cmds, transform)
		asset["instances"].append(
			{
				"asset_id": leaf_name(transform),
				"translate": trs["translate"],
				"rotate": trs["rotate"],
				"scale": trs["scale"],
			}
		)
		asset["copies"] = len(asset["instances"])
	return data


def _write_json_atomic(data, output_path):
	"""Write JSON to a temp file then rename, so a failure never leaves a partial file."""
	temp_path = output_path + ".tmp"
	try:
		with open(temp_path, "w", encoding="utf-8") as output_file:
			json.dump(data, output_file, indent=2, ensure_ascii=False)
		os.replace(temp_path, output_path)
	except BaseException:
		if os.path.exists(temp_path):
			os.remove(temp_path)
		raise


def _scan_set_files(output_folder):
	"""Return master entries for every valid set JSON already in the folder."""
	entries = []
	for file_name in sorted(os.listdir(output_folder), key=str.lower):
		if not file_name.lower().endswith(".json") or file_name == MASTER_FILE_NAME:
			continue
		try:
			with open(os.path.join(output_folder, file_name), "r", encoding="utf-8") as input_file:
				data = json.load(input_file)
		except (OSError, ValueError):
			continue
		if not isinstance(data, dict) or not isinstance(data.get("assets"), list):
			continue
		entries.append(
			{
				"name": os.path.splitext(file_name)[0],
				"relative_path": file_name,
				"full_path": str(f"{output_folder}/{file_name}"),
				"source_scene": data.get("source_scene", ""),
				"asset_count": len(data["assets"]),
				"instance_count": sum(asset.get("copies", 0) for asset in data["assets"]),
			}
		)
	return entries


def export_sets(cmds, target_sets, output_folder):
	"""Write one JSON file per set that has instances, then rebuild the master index.

	The master index lists every valid set file in the folder, including sets
	exported earlier. Returns the written set file paths. The master file is
	written last, so if it exists every set it lists is complete.
	"""
	exported = []
	for instance_set in target_sets:
		instances = tagged_instances(cmds, [instance_set])
		if not instances:
			continue
		data = build_export_data(cmds, instances)
		set_name = leaf_name(instance_set)
		output_path = os.path.join(output_folder, set_name + ".json")
		try:
			_write_json_atomic(data, output_path)
		except (OSError, TypeError, ValueError) as error:
			raise ExportError(set_name, error) from error
		exported.append(os.path.normpath(output_path))

	if exported:
		master_data = {
			"schema_version": SCHEMA_VERSION,
			"exported_at": datetime.datetime.now().isoformat(timespec="seconds"),
			"sets": _scan_set_files(output_folder),
		}
		try:
			_write_json_atomic(master_data, os.path.join(output_folder, MASTER_FILE_NAME))
		except (OSError, TypeError, ValueError) as error:
			raise ExportError("master", error) from error
	return exported
