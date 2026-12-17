# maya_houdini_layout_bridge
Instancer tool for maya to create quick instances and export json file with name id and position data to rebuild layouts natively inside houdini using point transform data.

New instances of referenced sources receive a `publishedAssetPath` string attribute
containing the source reference file path. For local sources, the attribute is
omitted and Maya displays a warning. Existing instances are not updated.
