"""Access to Maya and Qt modules."""


def maya_cmds():
	"""Load Maya commands or report that the script is outside Maya."""
	try:
		import maya.cmds as cmds
	except ImportError as error:
		raise RuntimeError("This tool must be run from inside Maya.") from error
	return cmds


def qt_modules():
	"""Return Qt modules available in Maya."""
	try:
		from PySide6 import QtCore, QtWidgets
		from shiboken6 import wrapInstance
	except ImportError:
		from PySide2 import QtCore, QtWidgets
		from shiboken2 import wrapInstance
	return QtCore, QtWidgets, wrapInstance


def main_maya_window():
	"""Return Maya main window wrapped as QWidget."""
	import maya.OpenMayaUI as omui

	_QtCore, QtWidgets, wrapInstance = qt_modules()
	main_window_ptr = omui.MQtUtil.mainWindow()
	if main_window_ptr is None:
		return None
	return wrapInstance(int(main_window_ptr), QtWidgets.QWidget)
