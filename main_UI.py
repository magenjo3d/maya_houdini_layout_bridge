"""Maya to Houdini Bridge window. Run this file from Maya to open the UI."""

import os
import sys
from functools import partial

# Hardcoded parent folder that contains the bridge_core package.
MODULES_PARENT_PATH = r"C:\Users\Mike\Desktop\Projects\rnd\maya-houdini-bridge\maya_houdini_layout_bridge"

if MODULES_PARENT_PATH not in sys.path:
	sys.path.insert(0, MODULES_PARENT_PATH)

import importlib

# Drop cached bridge_core modules so edits are picked up without restarting Maya.
for _module_name in [name for name in sys.modules if name == "bridge_core" or name.startswith("bridge_core.")]:
	del sys.modules[_module_name]

from bridge_core import exporter, instancing, scene_queries, set_tools, transforms
from bridge_core.config import ASSET_ID_ATTRIBUTE, MASTER_FILE_NAME, WINDOW_NAME, WINDOW_TITLE
from bridge_core.maya_env import main_maya_window, maya_cmds, qt_modules
from bridge_core.naming import is_valid_export_set_name, leaf_name, short_name


_QT_DIALOG = None
_QT_QUEUE_TABLE = None
_QT_COUNT_FIELD = None
_SOURCE_ROLE = 32  # Qt.UserRole
_QT_SETS_LAYOUT = None
_QT_SET_CHECKBOXES = {}


def _show_error(message):
	maya_cmds().confirmDialog(
		title=WINDOW_TITLE,
		message=message,
		button=["OK"],
		defaultButton="OK",
		icon="critical",
	)


def _show_info(message, icon="information"):
	maya_cmds().confirmDialog(
		title=WINDOW_TITLE,
		message=message,
		button=["OK"],
		defaultButton="OK",
		icon=icon,
	)


def _refresh_set_checkboxes(cmds, force_checked_sets=None):
	"""Rebuild the export set checkboxes from current scene sets."""
	global _QT_SET_CHECKBOXES
	if _QT_SETS_LAYOUT is None:
		return

	_QtCore, QtWidgets, _wrap = qt_modules()
	force_checked_sets = set(force_checked_sets or [])
	previous_values = {
		set_path: checkbox.isChecked() for set_path, checkbox in _QT_SET_CHECKBOXES.items()
	}
	while _QT_SETS_LAYOUT.count():
		widget = _QT_SETS_LAYOUT.takeAt(0).widget()
		if widget is not None:
			widget.deleteLater()

	_QT_SET_CHECKBOXES = {}
	for set_path in scene_queries.instance_sets(cmds):
		checked = previous_values.get(set_path, True) or set_path in force_checked_sets
		checkbox = QtWidgets.QCheckBox(leaf_name(set_path))
		checkbox.setChecked(checked)
		_QT_SETS_LAYOUT.addWidget(checkbox)
		_QT_SET_CHECKBOXES[set_path] = checkbox

	if not _QT_SET_CHECKBOXES:
		_QT_SETS_LAYOUT.addWidget(QtWidgets.QLabel("No instance sets found."))


def _checked_export_sets(cmds):
	"""Return currently checked export sets from the UI list."""
	target_sets = [
		set_path for set_path, checkbox in _QT_SET_CHECKBOXES.items()
		if checkbox.isChecked() and cmds.objExists(set_path) and is_valid_export_set_name(set_path)
	]
	if not target_sets:
		raise ValueError("Check at least one set in Export Sets before exporting.")
	return target_sets


def _queued_sources():
	return [
		_QT_QUEUE_TABLE.item(row, 0).data(_SOURCE_ROLE) for row in range(_QT_QUEUE_TABLE.rowCount())
	]


def _add_queue_row(source):
	_QtCore, QtWidgets, _wrap = qt_modules()
	row = _QT_QUEUE_TABLE.rowCount()
	_QT_QUEUE_TABLE.insertRow(row)

	source_item = QtWidgets.QTableWidgetItem(leaf_name(source))
	source_item.setData(_SOURCE_ROLE, source)
	source_item.setToolTip(source)
	source_item.setFlags(source_item.flags() & ~_item_editable_flag())
	_QT_QUEUE_TABLE.setItem(row, 0, source_item)
	_QT_QUEUE_TABLE.setItem(row, 1, QtWidgets.QTableWidgetItem(short_name(source)))

	count_spin = QtWidgets.QSpinBox()
	count_spin.setRange(1, 999)
	count_spin.setValue(int(_QT_COUNT_FIELD.value()))
	_QT_QUEUE_TABLE.setCellWidget(row, 2, count_spin)


def _item_editable_flag():
	QtCore, _QtWidgets, _wrap = qt_modules()
	return QtCore.Qt.ItemIsEditable


def _add_selection(*_):
	cmds = maya_cmds()
	try:
		sources = scene_queries.selected_source_transforms(cmds)
	except ValueError as error:
		_show_error(str(error))
		return

	queued = set(_queued_sources())
	skipped = []
	for source in sources:
		if source in queued:
			continue
		try:
			scene_queries.validate_instance_source(cmds, source)
		except ValueError:
			skipped.append(leaf_name(source))
			continue
		_add_queue_row(source)
		queued.add(source)
	if skipped:
		_show_info("Skipped empty transform(s): {0}".format(", ".join(skipped)), "warning")


def _remove_selected(*_):
	rows = sorted({index.row() for index in _QT_QUEUE_TABLE.selectedIndexes()}, reverse=True)
	for row in rows:
		_QT_QUEUE_TABLE.removeRow(row)


def _clear_queue(*_):
	_QT_QUEUE_TABLE.setRowCount(0)


def _create_instances(*_):
	cmds = maya_cmds()
	if _QT_QUEUE_TABLE.rowCount() == 0:
		_show_error("Add at least one object to the instance list first.")
		return

	items = []
	try:
		for row in range(_QT_QUEUE_TABLE.rowCount()):
			source = _QT_QUEUE_TABLE.item(row, 0).data(_SOURCE_ROLE)
			scene_queries.validate_instance_source(cmds, source)
			asset_id = _QT_QUEUE_TABLE.item(row, 1).text().strip() or short_name(source)
			items.append((source, asset_id, int(_QT_QUEUE_TABLE.cellWidget(row, 2).value())))
		created, new_sets, results = instancing.create_instances_batch(cmds, items)
	except ValueError as error:
		_show_error(str(error))
		return
	except Exception as error:
		_show_error("Could not create instances: {0}".format(error))
		return

	if created:
		_refresh_set_checkboxes(cmds, force_checked_sets=new_sets)
		cmds.inViewMessage(
			message="Created {0} instance(s) for {1} object(s).".format(len(created), len(results)),
			position="midCenter",
			fade=True,
		)


def _target_sets_or_none(cmds):
	_refresh_set_checkboxes(cmds)
	try:
		return _checked_export_sets(cmds)
	except ValueError as error:
		_show_error(str(error))
		return None


def _check_sets(*_):
	cmds = maya_cmds()
	target_sets = _target_sets_or_none(cmds)
	if target_sets is None:
		return
	added = set_tools.add_missing_tagged_instances(cmds, target_sets)
	if not added:
		message = "All tagged instances are already in their export sets."
	else:
		message = "\n".join(
			"Added {0} missing instance(s) to {1}: {2}".format(len(names), set_name, ", ".join(names[:10]))
			for set_name, names in added.items()
		)
	_show_info(message)


def _fix_transformations(*_):
	cmds = maya_cmds()
	target_sets = _target_sets_or_none(cmds)
	if target_sets is None:
		return
	instances = scene_queries.tagged_instances(cmds, target_sets)
	fixed, failed = transforms.fix_transforms(cmds, [transform for transform, _id in instances])

	if not fixed and not failed:
		_show_error("No bridge instances found in the checked set(s).")
		return
	message = "Fixed {0} instance(s).".format(fixed)
	if failed:
		message += "\nFailed ({0}):\n{1}".format(len(failed), "\n".join(failed[:10]))
	_show_info(message, "warning" if failed else "information")


def _export_json(*_):
	cmds = maya_cmds()
	target_sets = _target_sets_or_none(cmds)
	if target_sets is None:
		return

	selected_folders = cmds.fileDialog2(fileMode=3, caption="Choose export folder", dialogStyle=2) or []
	if not selected_folders:
		return
	output_folder = selected_folders[0]

	try:
		exported_files = exporter.export_sets(cmds, target_sets, output_folder)
	except exporter.ExportError as error:
		_show_error(str(error))
		return

	if not exported_files:
		_show_error("No bridge instances found in the checked set(s).")
		return
	_show_info(
		"Exported {0} set file(s) plus master index ({1}) to:\n{2}".format(
			len(exported_files), MASTER_FILE_NAME, os.path.normpath(output_folder)
		)
	)


def show_ui():
	"""Build and display the Maya bridge window."""
	global _QT_DIALOG, _QT_QUEUE_TABLE, _QT_COUNT_FIELD, _QT_SETS_LAYOUT, _QT_SET_CHECKBOXES
	cmds = maya_cmds()
	QtCore, QtWidgets, _wrap = qt_modules()
	if _QT_DIALOG is not None:
		_QT_DIALOG.close()
		_QT_DIALOG.deleteLater()
		_QT_DIALOG = None
	_QT_SET_CHECKBOXES = {}

	dialog = QtWidgets.QDialog(main_maya_window())
	dialog.setObjectName(WINDOW_NAME)
	dialog.setWindowTitle(WINDOW_TITLE)
	dialog.setWindowFlags(dialog.windowFlags() & ~QtCore.Qt.WindowContextHelpButtonHint)
	dialog.setMinimumSize(500, 640)
	dialog.setMaximumSize(500, 640)

	grid = QtWidgets.QGridLayout(dialog)
	grid.setContentsMargins(10, 10, 10, 10)
	grid.setHorizontalSpacing(8)
	grid.setVerticalSpacing(8)

	grid.addWidget(QtWidgets.QLabel("Objects to Instance"), 0, 0, 1, 3)

	_QT_QUEUE_TABLE = QtWidgets.QTableWidget(0, 3)
	_QT_QUEUE_TABLE.setHorizontalHeaderLabels(["Source", "Asset ID", "Count"])
	_QT_QUEUE_TABLE.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
	_QT_QUEUE_TABLE.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
	_QT_QUEUE_TABLE.verticalHeader().setVisible(False)
	_QT_QUEUE_TABLE.horizontalHeader().setStretchLastSection(False)
	_QT_QUEUE_TABLE.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
	_QT_QUEUE_TABLE.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
	_QT_QUEUE_TABLE.setColumnWidth(2, 70)
	_QT_QUEUE_TABLE.setMinimumHeight(170)
	grid.addWidget(_QT_QUEUE_TABLE, 1, 0, 1, 3)

	add_button = QtWidgets.QPushButton("Add Selection")
	add_button.setToolTip("Add all selected objects to the list.")
	add_button.clicked.connect(partial(_add_selection))
	grid.addWidget(add_button, 2, 0)

	remove_button = QtWidgets.QPushButton("Remove Selected")
	remove_button.clicked.connect(partial(_remove_selected))
	grid.addWidget(remove_button, 2, 1)

	clear_button = QtWidgets.QPushButton("Clear")
	clear_button.clicked.connect(partial(_clear_queue))
	grid.addWidget(clear_button, 2, 2)

	grid.addWidget(QtWidgets.QLabel("Default count for newly added objects"), 3, 0, 1, 2)
	_QT_COUNT_FIELD = QtWidgets.QSpinBox()
	_QT_COUNT_FIELD.setRange(1, 999)
	_QT_COUNT_FIELD.setValue(1)
	grid.addWidget(_QT_COUNT_FIELD, 3, 2)

	create_button = QtWidgets.QPushButton("Create Instances")
	create_button.setMinimumHeight(30)
	create_button.clicked.connect(partial(_create_instances))
	grid.addWidget(create_button, 4, 0, 1, 3)

	grid.addWidget(QtWidgets.QLabel("Export Sets"), 5, 0, 1, 3)

	scroll_area = QtWidgets.QScrollArea()
	scroll_area.setWidgetResizable(True)
	scroll_area.setMinimumHeight(125)
	scroll_widget = QtWidgets.QWidget()
	_QT_SETS_LAYOUT = QtWidgets.QVBoxLayout(scroll_widget)
	_QT_SETS_LAYOUT.setContentsMargins(4, 4, 4, 4)
	_QT_SETS_LAYOUT.setSpacing(4)
	scroll_area.setWidget(scroll_widget)
	grid.addWidget(scroll_area, 6, 0, 1, 3)

	refresh_button = QtWidgets.QPushButton("Refresh Sets")
	refresh_button.clicked.connect(lambda *_args: _refresh_set_checkboxes(maya_cmds()))
	grid.addWidget(refresh_button, 7, 0, 1, 3)

	check_button = QtWidgets.QPushButton("Check Sets")
	check_button.setToolTip(
		"Add instances tagged with {0} that are missing from their checked export set.".format(ASSET_ID_ATTRIBUTE)
	)
	check_button.clicked.connect(partial(_check_sets))
	grid.addWidget(check_button, 8, 0, 1, 3)

	fix_button = QtWidgets.QPushButton("Fix transforms")
	fix_button.setToolTip("Reset pivots and shear on checked sets' instances, keeping their world placement.")
	fix_button.clicked.connect(partial(_fix_transformations))
	grid.addWidget(fix_button, 9, 0, 1, 3)

	export_button = QtWidgets.QPushButton("Export Layout JSON...")
	export_button.setMinimumHeight(30)
	export_button.clicked.connect(partial(_export_json))
	grid.addWidget(export_button, 10, 0, 1, 3)

	_QT_DIALOG = dialog
	_refresh_set_checkboxes(cmds)
	dialog.show()


if __name__ == "__main__":
	show_ui()
