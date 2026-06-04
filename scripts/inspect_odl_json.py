#!/usr/bin/env python3
"""
odl-pdf skill wrapper: inspect_odl_json.py
Inspects an opendataloader-pdf JSON output file and produces a structured summary.

Usage:
    python3 inspect_odl_json.py <path_to_document.json>

Outputs JSON to stdout:
{
  "status": "PASS" | "PARTIAL" | "FAIL",
  "file": "...",
  "element_count": int,
  "type_counts": {...},
  "page_fields_found": [...],
  "bbox_fields_found": [...],
  "table_like_elements": int,
  "list_like_elements": int,
  "sample_element_keys": [...],
  "errors": [...]
}
"""

import json
import sys
from pathlib import Path

def inspect_json(json_path: str) -> dict:
    """Inspect an opendataloader-pdf JSON file."""
    
    result = {
        "status": "FAIL",
        "file": json_path,
        "element_count": 0,
        "type_counts": {},
        "page_fields_found": [],
        "bbox_fields_found": [],
        "table_like_elements": 0,
        "list_like_elements": 0,
        "sample_element_keys": [],
        "errors": [],
    }
    
    try:
        with open(json_path) as f:
            data = json.load(f)
    except FileNotFoundError:
        result["errors"].append(f"File not found: {json_path}")
        return result
    except json.JSONDecodeError as e:
        result["errors"].append(f"Invalid JSON: {e}")
        return result
    
    # Find kids or equivalent top-level elements
    kids = data.get("kids", None)
    
    if kids is None:
        # Try other structures
        if isinstance(data, list):
            kids = data
        elif isinstance(data, dict):
            # Check for "pages", "elements", "content" etc.
            for key in ["pages", "elements", "content", "children", "objects"]:
                if key in data and isinstance(data[key], list):
                    kids = data[key]
                    break
    
    if not kids:
        result["errors"].append("No kids[] or equivalent array found in JSON")
        return result
    
    result["element_count"] = len(kids)
    
    # Collect type counts
    type_counts = {}
    page_fields = set()
    bbox_fields = []
    table_like = 0
    list_like = 0
    sample_keys = set()
    
    ELEMENT_TYPES_TABLE = {"table", "table row", "table cell"}
    ELEMENT_TYPES_LIST = {"list", "list item", "list bullet", "unordered list", "ordered list"}
    
    for el in kids:
        if not isinstance(el, dict):
            continue
        
        # Type
        el_type = el.get("type", "unknown")
        type_counts[el_type] = type_counts.get(el_type, 0) + 1
        
        # Table detection
        if el_type in ELEMENT_TYPES_TABLE:
            table_like += 1
        
        # List detection
        if el_type in ELEMENT_TYPES_LIST:
            list_like += 1
        
        # Page number fields
        for key in el.keys():
            if "page" in key.lower():
                page_fields.add(key)
        
        # Bounding box fields
        for key in el.keys():
            key_lower = key.lower()
            if any(x in key_lower for x in ["bounding", "bbox", "box", "coords", "rect"]):
                val = el[key]
                if isinstance(val, list) and len(val) in (2, 4):
                    bbox_fields.append(key)
                    sample_keys.add(key)
        
        # Sample keys
        for k in list(el.keys())[:8]:
            sample_keys.add(k)
    
    result["type_counts"] = type_counts
    result["page_fields_found"] = sorted(list(page_fields))
    result["bbox_fields_found"] = sorted(list(set(bbox_fields)))
    result["table_like_elements"] = table_like
    result["list_like_elements"] = list_like
    result["sample_element_keys"] = sorted(list(sample_keys))[:20]
    
    # Determine status
    has_page = len(result["page_fields_found"]) > 0
    has_bbox = len(result["bbox_fields_found"]) > 0
    has_elements = result["element_count"] > 0
    
    if has_elements and has_page and has_bbox:
        result["status"] = "PASS"
    elif has_elements and (has_page or has_bbox):
        result["status"] = "PARTIAL"
    else:
        result["status"] = "FAIL"
    
    return result

def main():
    if len(sys.argv) < 2:
        print("Usage: inspect_odl_json.py <path_to_document.json>", file=sys.stderr)
        sys.exit(1)
    
    json_path = sys.argv[1]
    result = inspect_json(json_path)
    
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # Exit code based on status
    if result["status"] == "FAIL":
        sys.exit(1)
    elif result["status"] == "PARTIAL":
        sys.exit(0)  # Valid but partial

if __name__ == "__main__":
    main()