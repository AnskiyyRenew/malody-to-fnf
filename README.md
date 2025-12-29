# Malody to FNF Converter Tool

This is a graphical tool for converting Malody chart files (`.mc` or exported `.json` files) into the Friday Night Funkin' (FNF) JSON format. The tool also supports automatic metadata extraction (such as song name, BPM, offset, etc.) from the last special note in the chart.

## Key Features

- **Supported File Formats**: Malody `.mc` and `.json` files.
- **Column Mapping Configuration**: Customize the mapping relationship between Malody note columns and FNF note columns.
- **Automatic Metadata Extraction**: Extract song name, BPM, and offset from the last special note.
- **Drag-and-Drop Support** (Optional): Supports dragging and dropping files directly into the interface for quick loading.
- **Preview Function**: Real-time preview of converted note data and extracted metadata.
- **JSON Output**: Save the conversion result as a standard FNF JSON file.

## Installation Requirements

### Basic Dependencies

- Python 3.6 or higher
- Python's built-in `tkinter` library (usually installed by default)

### Optional Dependencies (for Drag-and-Drop Support)

```bash
pip install tkinterdnd2
```

## Usage

### Starting the Program

Run the following command to start the graphical interface:

```bash
python mc2fnf_dnd_with_meta.py
```

### Steps

1. **Load File**:
   - Click the "Open" button to select a `.mc` or `.json` file.
   - Or, drag and drop the file directly into the drop area (requires `tkinterdnd2`).

2. **Configure Options**:
   - Set the note column mapping.
   - Choose whether to ignore the last special note containing metadata.

3. **Convert and Preview**:
   - Click the "Convert and Preview" button to view the conversion result and metadata.

4. **Save Result**:
   - Click the "Save as JSON" button to save the result as an FNF JSON file.

## Output File Structure

The converted JSON file contains the following fields:

- `song`: Song name
- `bpm`: Beats per minute
- `offset`: Time offset (milliseconds)
- `notes`: Note data grouped by measure
- Standard FNF fields like `gfVersion`, `speed`, `format`, etc.

## Metadata Extraction Rules

- **Song Name**: Extracted sequentially from the `song`, `music`, `file`, and `name` fields, with the filename as a fallback.
- **BPM**: Prioritized from the `bpm` field; otherwise, calculated from the BPM timeline based on note position.
- **Offset**: Extracted from the `offset`, `timeOffset`, or `ms` fields, or calculated based on beat position.

## Common Issues

**Q: Drag-and-drop not working?**
A: Ensure `tkinterdnd2` is installed: `pip install tkinterdnd2`

**Q: Inaccurate timing after conversion?**
A: Check the BPM settings in the source file, or try manually adjusting the offset.

**Q: Incorrect note column mapping?**
A: Check and adjust the "Column Mapping" settings before conversion.

**Q: Metadata extraction failed?**
A: Ensure the last note contains complete metadata.

## Important Notes

- It is recommended to back up the original files before conversion.
- After conversion, it is advisable to test the chart in the FNF game.
- For multi-BPM charts, manual timeline adjustments may be necessary.

## Technical Support

If you encounter issues, please check:

- If the Python environment is functioning correctly
- If the source file format is correct
- If there are any error messages output to the console

---
This tool greatly simplifies the process of converting Malody charts to the FNF format. The automatic metadata extraction feature, in particular, can significantly reduce manual configuration time.


