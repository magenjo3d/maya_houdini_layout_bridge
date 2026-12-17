"""Creation of tagged instances."""

from .config import ASSET_ID_ATTRIBUTE, GROUP_SUFFIX, PUBLISHED_ASSET_PATH
from .naming import instance_set_name, make_node_prefix
from .scene_queries import existing_instance_serials


def _create_for_source(cmds, source, asset_id, count):
	"""Create, group, color and tag instances of one source (no undo chunk handling)."""
	published_path = None
	if cmds.referenceQuery(source, isNodeReferenced=True):
		published_path = cmds.referenceQuery(source, filename=True, withoutCopyNumber=True)
		if not published_path:
			raise ValueError("Could not find the reference file for source {0}.".format(source))
	else:
		cmds.warning(
			"Source {0} is not referenced; its instances will not have a {1} tag.".format(
				source, PUBLISHED_ASSET_PATH
			)
		)

	prefix = make_node_prefix(asset_id)
	group_name = prefix + GROUP_SUFFIX
	set_name = instance_set_name(prefix)
	created_new_set = False

	if cmds.objExists(group_name):
		groups = cmds.ls(group_name, type="transform", long=True) or []
		if not groups:
			raise ValueError("An object named {0} exists but is not a transform group.".format(group_name))
		instance_group = groups[0]
	else:
		instance_group = cmds.group(empty=True, name=group_name)
	cmds.setAttr(instance_group + ".useOutlinerColor", 1)
	cmds.setAttr(instance_group + ".outlinerColor", 0.0, 0.5, 0.0, type="double3")

	existing_serials = existing_instance_serials(cmds, instance_group, prefix)
	serial = max(existing_serials) + 1 if existing_serials else 1

	if cmds.objExists(set_name):
		if cmds.nodeType(set_name) != "objectSet":
			raise ValueError("An object named {0} exists but is not a set.".format(set_name))
		instance_set = set_name
	else:
		instance_set = cmds.sets(name=set_name, empty=True)
		created_new_set = True

	created = []
	for _index in range(count):
		while serial in existing_serials:
			serial += 1
		instance_name = "{0}_{1}".format(prefix, serial)
		existing_serials.add(serial)
		serial += 1
		instance_nodes = cmds.instance(source, name=instance_name)
		instance_transform = cmds.parent(instance_nodes[0], instance_group)[0]
		cmds.setAttr(instance_transform + ".useOutlinerColor", 1)
		cmds.setAttr(instance_transform + ".outlinerColor", 0.0, 1.0, 0.0, type="double3")
		if not cmds.attributeQuery(ASSET_ID_ATTRIBUTE, node=instance_transform, exists=True):
			cmds.addAttr(instance_transform, longName=ASSET_ID_ATTRIBUTE, dataType="string")
		cmds.setAttr(instance_transform + "." + ASSET_ID_ATTRIBUTE, asset_id, type="string")
		has_published_path = cmds.attributeQuery(PUBLISHED_ASSET_PATH, node=instance_transform, exists=True)
		if published_path is not None:
			if not has_published_path:
				cmds.addAttr(instance_transform, longName=PUBLISHED_ASSET_PATH, dataType="string")
			cmds.setAttr(instance_transform + "." + PUBLISHED_ASSET_PATH, published_path, type="string")
		elif has_published_path:
			cmds.deleteAttr(instance_transform + "." + PUBLISHED_ASSET_PATH)
		created.append(instance_transform)

	if created:
		cmds.sets(created, add=instance_set)
	return created, set_name, created_new_set


def create_instances_batch(cmds, items):
	"""Create instances for several sources in a single undo chunk.

	items is a list of (source, asset_id, count) tuples.
	Returns (created transforms, newly created set names, [(asset_id, created count)]).
	"""
	created = []
	new_sets = []
	results = []
	refresh_suspended = False
	undo_chunk_open = False
	try:
		cmds.undoInfo(openChunk=True, chunkName="Create Maya Bridge Instances")
		undo_chunk_open = True
		cmds.refresh(suspend=True)
		refresh_suspended = True
		for source, asset_id, count in items:
			item_created, set_name, created_new_set = _create_for_source(cmds, source, asset_id, count)
			created.extend(item_created)
			if created_new_set:
				new_sets.append(set_name)
			results.append((asset_id, len(item_created)))
	finally:
		if refresh_suspended:
			cmds.refresh(suspend=False)
			cmds.refresh(force=True)
		if undo_chunk_open:
			cmds.undoInfo(closeChunk=True)

	return created, new_sets, results


def create_instances(cmds, source, asset_id, count):
	"""Create instances for a single source. Returns (created, set name, newly created set)."""
	created, new_sets, _results = create_instances_batch(cmds, [(source, asset_id, count)])
	return created, instance_set_name(make_node_prefix(asset_id)), bool(new_sets)
