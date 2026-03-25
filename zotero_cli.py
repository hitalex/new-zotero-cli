#!/usr/bin/env python3
"""
Zotero CLI tool for querying Zotero SQLite database.
"""

import sqlite3
import sys
import os
from typing import List, Dict, Any, Optional
import click

def safe_echo(text: str):
    """
    Safely output text, handling encoding issues on Windows.
    """
    try:
        click.echo(text)
    except UnicodeEncodeError:
        # On Windows, stdout might not support UTF-8
        # Try to encode with 'utf-8' and decode with 'gbk' for Windows console
        try:
            # First try to encode with 'gbk' (Windows default)
            encoded = text.encode('gbk', errors='ignore')
            click.echo(encoded.decode('gbk', errors='ignore'))
        except:
            # Fallback: remove non-ASCII characters
            ascii_text = ''.join(char for char in text if ord(char) < 128)
            click.echo(ascii_text)

class ZoteroDB:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row

    def search_items(self, query: str, item_type: str = "journalArticle") -> List[Dict[str, Any]]:
        """
        Search items by title, author, or other fields.
        """
        # First, get itemTypeID for the given item type
        cur = self.conn.cursor()
        cur.execute("SELECT itemTypeID FROM itemTypes WHERE typeName = ?", (item_type,))
        result = cur.fetchone()
        if not result:
            return []
        item_type_id = result[0]

        # Get field IDs for title and other searchable fields
        field_ids = {}
        cur.execute("SELECT fieldID, fieldName FROM fields WHERE fieldName IN ('title', 'author', 'publicationTitle', 'date')")
        for row in cur.fetchall():
            field_ids[row['fieldName']] = row['fieldID']

        # Build query to search across multiple fields
        # This is a simple LIKE search across title and author
        # More advanced search could use full-text search tables
        query_lower = query.lower()

        # Get items of the specified type
        items = []
        cur.execute("""
            SELECT i.itemID, i.key, i.dateAdded
            FROM items i
            WHERE i.itemTypeID = ?
        """, (item_type_id,))

        for item_row in cur.fetchall():
            item_id = item_row['itemID']
            # Get title and author for this item
            cur.execute("""
                SELECT f.fieldName, v.value
                FROM itemData d
                JOIN fields f ON d.fieldID = f.fieldID
                JOIN itemDataValues v ON d.valueID = v.valueID
                WHERE d.itemID = ? AND f.fieldName IN ('title', 'author', 'publicationTitle', 'date')
            """, (item_id,))
            fields = {row['fieldName']: row['value'] for row in cur.fetchall()}

            # Get authors from creators table
            authors = self.get_authors_for_item(item_id)
            author_string = ", ".join(authors)

            # Check if query matches any field or author
            matches = False
            for field_value in fields.values():
                if query_lower in field_value.lower():
                    matches = True
                    break
            if not matches:
                # Check authors
                for author in authors:
                    if query_lower in author.lower():
                        matches = True
                        break

            if matches:
                items.append({
                    'itemID': item_id,
                    'key': item_row['key'],
                    'title': fields.get('title', ''),
                    'author': author_string,
                    'authors': authors,
                    'publication': fields.get('publicationTitle', ''),
                    'date': fields.get('date', ''),
                    'dateAdded': item_row['dateAdded']
                })

        return items

    def get_authors_for_item(self, item_id: int) -> List[str]:
        """
        Get list of authors for an item.
        """
        cur = self.conn.cursor()
        cur.execute("""
            SELECT c.firstName, c.lastName, c.fieldMode
            FROM creators c
            JOIN itemCreators ic ON c.creatorID = ic.creatorID
            WHERE ic.itemID = ?
            ORDER BY ic.orderIndex
        """, (item_id,))
        authors = []
        for row in cur.fetchall():
            if row['fieldMode'] == 1:
                # fieldMode=1 means the full name is in lastName
                authors.append(row['lastName'])
            else:
                # Combine first and last name
                name_parts = []
                if row['firstName']:
                    name_parts.append(row['firstName'])
                if row['lastName']:
                    name_parts.append(row['lastName'])
                authors.append(' '.join(name_parts))
        return authors

    def get_collections(self) -> List[Dict[str, Any]]:
        """
        Get all collections.
        """
        cur = self.conn.cursor()
        cur.execute("""
            SELECT collectionID, collectionName, parentCollectionID, key
            FROM collections
            ORDER BY collectionName
        """)
        collections = []
        for row in cur.fetchall():
            collections.append({
                'id': row['collectionID'],
                'name': row['collectionName'],
                'parent_id': row['parentCollectionID'],
                'key': row['key']
            })
        return collections

    def get_items_in_collection(self, collection_name: str) -> List[Dict[str, Any]]:
        """
        Get all items in a specific collection.
        """
        cur = self.conn.cursor()
        # Find collection ID by name
        cur.execute("SELECT collectionID FROM collections WHERE collectionName = ?", (collection_name,))
        result = cur.fetchone()
        if not result:
            return []
        collection_id = result[0]

        # Get items in this collection
        cur.execute("""
            SELECT i.itemID, i.key, i.itemTypeID, i.dateAdded
            FROM items i
            JOIN collectionItems ci ON i.itemID = ci.itemID
            WHERE ci.collectionID = ?
        """, (collection_id,))

        items = []
        for row in cur.fetchall():
            # Get title
            cur.execute("""
                SELECT v.value
                FROM itemData d
                JOIN fields f ON d.fieldID = f.fieldID
                JOIN itemDataValues v ON d.valueID = v.valueID
                WHERE d.itemID = ? AND f.fieldName = 'title'
            """, (row['itemID'],))
            title_result = cur.fetchone()
            title = title_result['value'] if title_result else ''

            items.append({
                'itemID': row['itemID'],
                'key': row['key'],
                'title': title,
                'itemTypeID': row['itemTypeID'],
                'dateAdded': row['dateAdded']
            })

        return items

    def get_pdf_attachment(self, item_key: str) -> Optional[Dict[str, Any]]:
        """
        Get PDF attachment for an item by its key.
        Returns path and other info.
        """
        cur = self.conn.cursor()
        # Find item by key
        cur.execute("SELECT itemID FROM items WHERE key = ?", (item_key,))
        result = cur.fetchone()
        if not result:
            return None
        item_id = result[0]

        # Find PDF attachment
        cur.execute("""
            SELECT a.itemID, a.parentItemID, a.linkMode, a.contentType, a.path
            FROM itemAttachments a
            WHERE a.parentItemID = ? AND a.contentType = 'application/pdf'
        """, (item_id,))

        attachment = cur.fetchone()
        if not attachment:
            return None

        return {
            'itemID': attachment['itemID'],
            'parentItemID': attachment['parentItemID'],
            'linkMode': attachment['linkMode'],
            'contentType': attachment['contentType'],
            'path': attachment['path']
        }

    def get_item_details(self, item_key: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about an item.
        """
        cur = self.conn.cursor()
        cur.execute("SELECT itemID, itemTypeID, dateAdded FROM items WHERE key = ?", (item_key,))
        item_row = cur.fetchone()
        if not item_row:
            return None

        item_id = item_row['itemID']

        # Get all field values
        cur.execute("""
            SELECT f.fieldName, v.value
            FROM itemData d
            JOIN fields f ON d.fieldID = f.fieldID
            JOIN itemDataValues v ON d.valueID = v.valueID
            WHERE d.itemID = ?
        """, (item_id,))

        fields = {row['fieldName']: row['value'] for row in cur.fetchall()}

        return {
            'itemID': item_id,
            'key': item_key,
            'itemTypeID': item_row['itemTypeID'],
            'dateAdded': item_row['dateAdded'],
            'fields': fields
        }

    def close(self):
        self.conn.close()

@click.group()
@click.option('--db', default='zotero.sqlite.bak', help='Path to Zotero SQLite database')
@click.pass_context
def cli(ctx, db):
    """Zotero CLI tool for querying Zotero database."""
    ctx.ensure_object(dict)
    ctx.obj['DB'] = ZoteroDB(db)

@cli.command()
@click.argument('query')
@click.option('--type', default='journalArticle', help='Item type to search')
@click.pass_context
def search(ctx, query, type):
    """Search for items by keyword."""
    db = ctx.obj['DB']
    items = db.search_items(query, type)

    if not items:
        safe_echo("No items found.")
        return

    for item in items:
        safe_echo(f"Key: {item['key']}")
        safe_echo(f"Title: {item['title']}")
        safe_echo(f"Author: {item['author']}")
        safe_echo(f"Publication: {item['publication']}")
        safe_echo(f"Date: {item['date']}")
        safe_echo(f"Date Added: {item['dateAdded']}")
        safe_echo("---")

@cli.command()
@click.pass_context
def collections(ctx):
    """List all collections."""
    db = ctx.obj['DB']
    collections = db.get_collections()

    for col in collections:
        parent_info = f" (Parent: {col['parent_id']})" if col['parent_id'] else ""
        safe_echo(f"{col['id']}: {col['name']}{parent_info} - Key: {col['key']}")

@cli.command()
@click.argument('collection_name')
@click.pass_context
def items(ctx, collection_name):
    """List items in a collection."""
    db = ctx.obj['DB']
    items = db.get_items_in_collection(collection_name)

    if not items:
        safe_echo(f"No items found in collection '{collection_name}'.")
        return

    for item in items:
        safe_echo(f"Key: {item['key']}")
        safe_echo(f"Title: {item['title']}")
        safe_echo(f"Item Type ID: {item['itemTypeID']}")
        safe_echo(f"Date Added: {item['dateAdded']}")
        safe_echo("---")

@cli.command()
@click.argument('item_key')
@click.option('--storage-root', help='Root directory of Zotero storage folder')
@click.pass_context
def pdf(ctx, item_key, storage_root):
    """Get PDF attachment path for an item."""
    db = ctx.obj['DB']
    attachment = db.get_pdf_attachment(item_key)

    if not attachment:
        safe_echo(f"No PDF attachment found for item {item_key}.")
        return

    safe_echo(f"PDF attachment for item {item_key}:")
    safe_echo(f"Path: {attachment['path']}")
    safe_echo(f"Link Mode: {attachment['linkMode']}")
    safe_echo(f"Content Type: {attachment['contentType']}")

    # If storage root is provided, try to resolve full path
    if storage_root:
        path = attachment['path']
        # Remove storage: prefix if present
        if path.startswith('storage:'):
            path = path[8:]  # Remove 'storage:' prefix
        # Check if path is relative
        if not os.path.isabs(path):
            # Try to locate file in storage root
            # Zotero storage structure: <storage_root>/<item_key>/<filename>
            # But path might already be just filename
            # First try: join with storage root directly
            full_path = os.path.join(storage_root, path)
            if os.path.exists(full_path):
                safe_echo(f"Resolved path: {full_path}")
            else:
                # Try with item key subdirectory
                full_path = os.path.join(storage_root, item_key, path)
                if os.path.exists(full_path):
                    safe_echo(f"Resolved path (in item folder): {full_path}")
                else:
                    safe_echo(f"Could not find file in storage root. Tried:")
                    safe_echo(f"  {os.path.join(storage_root, path)}")
                    safe_echo(f"  {os.path.join(storage_root, item_key, path)}")

@cli.command()
@click.argument('item_key')
@click.pass_context
def info(ctx, item_key):
    """Get detailed information about an item."""
    db = ctx.obj['DB']
    details = db.get_item_details(item_key)

    if not details:
        safe_echo(f"Item {item_key} not found.")
        return

    safe_echo(f"Item Key: {details['key']}")
    safe_echo(f"Item ID: {details['itemID']}")
    safe_echo(f"Item Type ID: {details['itemTypeID']}")
    safe_echo(f"Date Added: {details['dateAdded']}")

    # Get authors
    authors = db.get_authors_for_item(details['itemID'])
    if authors:
        safe_echo(f"Authors: {', '.join(authors)}")
    else:
        safe_echo("Authors: None")

    safe_echo("\nFields:")
    for field_name, value in details['fields'].items():
        safe_echo(f"  {field_name}: {value}")

if __name__ == '__main__':
    cli()