"""Transform math and cleanup."""

import math

from .config import PIVOT_ATTRIBUTES
from .naming import leaf_name


def world_trs(cmds, transform):
	"""Return world translate/rotate/scale decomposed from the world matrix.

	xform -q -ws -translation returns the rotate-pivot position, which differs from the
	node origin once pivots are non-zero (e.g. after transforming with a shared selection pivot).
	"""
	import maya.api.OpenMaya as om

	matrix = om.MMatrix(cmds.xform(transform, query=True, worldSpace=True, matrix=True))
	transformation = om.MTransformationMatrix(matrix)
	rotate_order = cmds.getAttr(transform + ".rotateOrder")
	transformation.reorderRotation(rotate_order + 1)
	translation = transformation.translation(om.MSpace.kWorld)
	rotation = transformation.rotation(asQuaternion=False)
	scale = transformation.scale(om.MSpace.kWorld)
	return {
		"translate": [translation.x, translation.y, translation.z],
		"rotate": [math.degrees(rotation.x), math.degrees(rotation.y), math.degrees(rotation.z)],
		"scale": [scale[0], scale[1], scale[2]],
	}


def fix_transform(cmds, transform):
	"""Reset pivots and shear while keeping the world-space placement unchanged."""
	world_matrix = cmds.xform(transform, query=True, worldSpace=True, matrix=True)
	for attribute in PIVOT_ATTRIBUTES:
		cmds.setAttr("{0}.{1}".format(transform, attribute), 0.0, 0.0, 0.0, type="double3")
	cmds.setAttr(transform + ".shear", 0.0, 0.0, 0.0, type="double3")
	cmds.xform(transform, worldSpace=True, matrix=world_matrix)


def fix_transforms(cmds, transforms):
	"""Fix several transforms in one undo chunk. Returns (fixed count, failure messages)."""
	fixed = 0
	failed = []
	cmds.undoInfo(openChunk=True, chunkName="Fix Bridge Transforms")
	try:
		for transform in transforms:
			try:
				fix_transform(cmds, transform)
				fixed += 1
			except RuntimeError as error:
				failed.append("{0}: {1}".format(leaf_name(transform), error))
	finally:
		cmds.undoInfo(closeChunk=True)
	return fixed, failed
