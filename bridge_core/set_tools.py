"""Export set maintenance."""

from .config import ASSET_ID_ATTRIBUTE, EXPORT_SET_SUFFIX
from .naming import leaf_name, make_node_prefix
from .scene_queries import set_member_transforms


def add_missing_tagged_instances(cmds, target_sets):
	"""Add transforms tagged with the asset ID attribute to their export set if missing.

	Returns {set short name: [added transform short names]}.
	"""
	set_by_prefix = {}
	members_by_set = {}
	for instance_set in target_sets:
		set_by_prefix[leaf_name(instance_set)[:-len(EXPORT_SET_SUFFIX)]] = instance_set
		members = set()
		for member in cmds.sets(instance_set, query=True) or []:
			members.update(set_member_transforms(cmds, member))
		members_by_set[instance_set] = members

	to_add = {}
	for transform in cmds.ls(type="transform", long=True) or []:
		if not cmds.attributeQuery(ASSET_ID_ATTRIBUTE, node=transform, exists=True):
			continue
		asset_id = cmds.getAttr(transform + "." + ASSET_ID_ATTRIBUTE) or ""
		try:
			prefix = make_node_prefix(asset_id)
		except ValueError:
			continue
		instance_set = set_by_prefix.get(prefix)
		if instance_set and transform not in members_by_set[instance_set]:
			to_add.setdefault(instance_set, []).append(transform)

	added = {}
	cmds.undoInfo(openChunk=True, chunkName="Check Bridge Sets")
	try:
		for instance_set, transforms in to_add.items():
			cmds.sets(transforms, add=instance_set)
			added[leaf_name(instance_set)] = [leaf_name(t) for t in transforms]
	finally:
		cmds.undoInfo(closeChunk=True)
	return added
