"""Read-only queries on the Maya scene."""

from .config import ASSET_ID_ATTRIBUTE, EXPORT_SET_SUFFIX
from .naming import short_name


def selected_source_transform(cmds):
	"""Return a selected transform that can be used as an instance source."""
	selection = cmds.ls(selection=True, long=True) or []
	if not selection:
		raise ValueError("Select a transform in the scene first.")

	selected_node = selection[0]
	if cmds.nodeType(selected_node) != "transform":
		parents = cmds.listRelatives(selected_node, parent=True, fullPath=True) or []
		if not parents or cmds.nodeType(parents[0]) != "transform":
			raise ValueError("The selected object is not under a transform.")
		selected_node = parents[0]
	return selected_node


def selected_source_transforms(cmds):
	"""Return unique transforms for every selected object (shapes resolve to their parent)."""
	selection = cmds.ls(selection=True, long=True) or []
	if not selection:
		raise ValueError("Select at least one transform in the scene first.")

	transforms = []
	for node in selection:
		if cmds.nodeType(node) != "transform":
			parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
			if not parents or cmds.nodeType(parents[0]) != "transform":
				continue
			node = parents[0]
		if node not in transforms:
			transforms.append(node)
	if not transforms:
		raise ValueError("None of the selected objects are under a transform.")
	return transforms


def validate_instance_source(cmds, transform):
	"""Validate that a transform can be used as an instance source."""
	if not transform or not cmds.objExists(transform):
		raise ValueError("The source transform does not exist.")
	if cmds.nodeType(transform) != "transform":
		raise ValueError("The source must be a transform.")

	has_shapes = bool(
		cmds.listRelatives(transform, shapes=True, noIntermediate=True, fullPath=True) or []
	)
	has_transform_children = bool(
		cmds.listRelatives(transform, children=True, type="transform", fullPath=True) or []
	)
	if not has_shapes and not has_transform_children:
		raise ValueError(
			"The source transform is empty. Select a transform with geometry or child transforms."
		)


def existing_instance_serials(cmds, group_path, prefix):
	"""Return all numeric suffixes already used by instances in the group."""
	serials = set()
	children = cmds.listRelatives(group_path, children=True, type="transform", fullPath=False) or []
	prefix_token = prefix + "_"
	for child in children:
		if child.startswith(prefix_token):
			suffix = child[len(prefix_token):]
			if suffix.isdigit():
				serials.add(int(suffix))
	return serials


def instance_sets(cmds):
	"""Return all bridge export sets in the scene."""
	set_paths = cmds.ls("*" + EXPORT_SET_SUFFIX, type="objectSet", long=True) or []
	return sorted(set(set_paths))


def set_member_transforms(cmds, member):
	"""Return direct transform members for a set entry."""
	transforms = set(cmds.ls(member, long=True, type="transform") or [])
	if transforms:
		return list(transforms)

	for shape in cmds.ls(member, long=True, shapes=True) or []:
		parents = cmds.listRelatives(shape, parent=True, type="transform", fullPath=True) or []
		transforms.update(parents)
	return list(transforms)


def asset_id_of(cmds, transform):
	"""Return the asset ID tag of a transform, falling back to its name."""
	asset_id = ""
	if cmds.attributeQuery(ASSET_ID_ATTRIBUTE, node=transform, exists=True):
		asset_id = cmds.getAttr(transform + "." + ASSET_ID_ATTRIBUTE) or ""
	return asset_id or short_name(transform)


def tagged_instances(cmds, sets):
	"""Collect (transform, asset_id) pairs from the provided sets."""
	tagged = []
	seen = set()
	for instance_set in sets:
		for member in cmds.sets(instance_set, query=True) or []:
			for transform in set_member_transforms(cmds, member):
				if transform in seen:
					continue
				seen.add(transform)
				tagged.append((transform, asset_id_of(cmds, transform)))
	return tagged
