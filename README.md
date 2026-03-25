# Zotero CLI Tool

A command-line interface for querying Zotero SQLite database. This tool allows you to search papers, list collections, find papers in collections, and locate PDF attachments.

## Features

- **Search papers**: Search for journal articles (or other item types) by keyword in title, author, publication, or date fields.
- **List collections**: Show all collections (folders) in your Zotero library.
- **List items in collection**: Show all papers in a specific collection.
- **Get PDF attachment**: Find PDF attachment path for a paper, with optional storage root resolution.
- **Get item details**: Show complete metadata for a paper including authors and all fields.

## Requirements

- Python 3.6+
- `click` library

## Installation

1. Clone or download this repository.
2. Install dependencies:

```bash
pip install click
```

Or install from requirements.txt:

```bash
pip install -r requirements.txt
```

## Setup

### Finding your Zotero database

The tool needs access to your Zotero SQLite database file. The default location depends on your operating system:

- **Windows**: `C:\Users\<username>\Zotero\zotero.sqlite`
- **macOS**: `/Users/<username>/Zotero/zotero.sqlite`
- **Linux**: `/home/<username>/Zotero/zotero.sqlite`

**Important**: Zotero locks the database while it's running. You have two options:
1. **Use a backup copy**: Copy `zotero.sqlite` to another location (e.g., `zotero.sqlite.bak`) and use that copy.
2. **Close Zotero**: Exit Zotero completely before using this tool.

### Default database name

By default, the tool looks for `zotero.sqlite.bak` in the current directory. You can:
- Rename your database copy to `zotero.sqlite.bak`
- Or use the `--db` option to specify the path

## Usage

### Basic commands

```bash
# Show help
python zotero_cli.py --help

# Search for papers containing "machine learning"
python zotero_cli.py search "machine learning"

# List all collections
python zotero_cli.py collections

# List papers in the "NLP" collection
python zotero_cli.py items "NLP"

# Get PDF attachment for a paper with key "2JST864W"
python zotero_cli.py pdf 2JST864W

# Get detailed information about a paper
python zotero_cli.py info 2JST864W
```

### Database location

By default, the tool looks for `zotero.sqlite.bak` in the current directory. To specify a different database:

```bash
python zotero_cli.py --db /path/to/zotero.sqlite search "query"
```

### Advanced options

#### Search options

- **Search by item type**: Use `--type` to specify the item type (default: `journalArticle`)

  ```bash
  # Search for books
  python zotero_cli.py search "learning" --type book

  # Search for conference papers (itemTypeID may vary)
  python zotero_cli.py search "conference" --type conferencePaper
  ```

- **Case-insensitive search**: All searches are case-insensitive.

#### PDF path resolution

When using `pdf` command with `--storage-root`, the tool tries multiple locations:

```bash
python zotero_cli.py pdf 2JST864W --storage-root "C:\Users\username\Zotero\storage"
```

The tool will check:
1. `<storage-root>/filename.pdf` (if path is just a filename)
2. `<storage-root>/<item-key>/filename.pdf` (Zotero's standard storage structure)

### Output examples

#### Search output:
```
Key: 2JST864W
Title: Graph Embedding and Extensions: A General Framework for Dimensionality Reduction
Author: Shuicheng Yan, Dong Xu, Benyu Zhang, Hong-Jiang Zhang, Qiang Yang, S. Lin
Publication: IEEE Transactions on Pattern Analysis and Machine Intelligence
Date: 2007-00-00 2007
Date Added: 2013-11-04 08:53:32
---
```

#### Collections output:
```
13: !Not categorized - Key: AXQSI76R
95: !thesis - Key: RPWB9K7V
280: AI4Science&AI4Research (Parent: 234) - Key: J6ZVTYSM
```

#### PDF output:
```
PDF attachment for item 2JST864W:
Path: storage:Yan et al. - 2007 - Graph Embedding and Extensions A General Framewor.pdf
Link Mode: 1
Content Type: application/pdf
```

### Collection structure

Zotero collections are organized in a tree-like hierarchy. Each collection can contain both items (papers) and subcollections. The `collections` command shows this structure:

- **Collection ID**: Numeric identifier
- **Collection Name**: Name of the collection/folder
- **Parent ID**: If present, indicates the parent collection (shown as "Parent: X" in output)
- **Collection Key**: A unique key for the collection (format similar to item keys, e.g., `J6ZVTYSM`)

Example output showing parent-child relationships:
```
13: !Not categorized - Key: AXQSI76R
95: !thesis - Key: RPWB9K7V
280: AI4Science&AI4Research (Parent: 234) - Key: J6ZVTYSM
```

In this example:
- Collection 280 "AI4Science&AI4Research" has parent collection 234
- Collections without a parent are top-level collections

**Note**: Collection keys follow the same format as item keys (8-character alphanumeric strings). This means a key alone doesn't indicate whether it refers to a collection or an item - you need to use it with the appropriate command.

### PDF storage resolution

After obtaining an item key (from `search` or `items` command output), you can use the `pdf` command with `--storage-root` to locate the actual PDF file on disk.

Zotero stores PDFs in a storage folder, typically with paths like `storage:filename.pdf`. To resolve these paths to actual file locations, use the `--storage-root` option with the `pdf` command:

```bash
python zotero_cli.py pdf 2JST864W --storage-root /path/to/zotero/storage
```

The tool will try to locate the file in:
1. `<storage-root>/filename.pdf`
2. `<storage-root>/<item-key>/filename.pdf`

## Database schema notes

The tool queries the following tables:
- `items`: Main item records
- `collections`: Collections (folders)
- `collectionItems`: Relationship between items and collections
- `itemData`, `fields`, `itemDataValues`: Item metadata (title, publication, etc.)
- `creators`, `itemCreators`: Author information
- `itemAttachments`: PDF attachments

## Troubleshooting

### Common issues

#### 1. Database locked or not found
- **Error**: `sqlite3.OperationalError: unable to open database file`
- **Solution**: Ensure Zotero is closed, or use a backup copy of the database.

#### 2. Encoding issues on Windows
- **Error**: `UnicodeEncodeError: 'gbk' codec can't encode character...`
- **Solution**: The tool includes automatic encoding handling. If you still encounter issues, set the environment variable:
  ```bash
  set PYTHONIOENCODING=utf-8  # Windows
  # or
  export PYTHONIOENCODING=utf-8  # Linux/macOS
  ```

#### 3. No results found
- **Possible causes**:
  - Search query doesn't match any titles/authors
  - Wrong item type (use `--type` option)
  - Collection name doesn't exist (check exact name with `collections` command)

#### 4. PDF file not found with --storage-root
- **Possible causes**:
  - Wrong storage root path
  - PDF not attached to the item
  - PDF stored in a different location
  - Try looking for the PDF manually in your Zotero storage folder

### Getting item keys

Item keys (like `2JST864W`) are used to identify specific papers. You can get them from:
- `search` command output (first line: `Key: ...`)
- `items` command output (when listing papers in a collection)
- Zotero desktop app (right-click item → "Show Item Key")

Once you have an item key, you can use it with the `pdf` command to locate the PDF attachment. For example:

```bash
# Get the PDF path for a paper (shows database path)
python zotero_cli.py pdf 2JST864W

# Resolve the full file path using storage root
python zotero_cli.py pdf 2JST864W --storage-root "/path/to/zotero/storage"
```

## Limitations

- Currently optimized for journal articles (`itemTypeID=4`). Use `--type` option to search other types.
- Search is simple substring matching (case-insensitive). No advanced full-text search.
- The database file must be accessible (not locked by Zotero).

## License

MIT