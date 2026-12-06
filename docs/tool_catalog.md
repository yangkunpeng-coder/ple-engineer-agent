# PLE-EngineerAgent Python 工具清单

本文件由 `python -m tool_system.catalog` 自动生成，请勿手工编辑。
包含原 Minimal Agent 工具与自研工具；任务 MCP 工具随会话加载，不在此静态清单中。

当前 Python 工具总数：**126**。

## `bash`

- 模块：`tools.builtin`
- 描述：Run a bash command inside the task container (120 s limit).
- 返回：Exit code and command output, including reported timeout or truncation.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "command": {
      "description": "Shell command to execute in the task working directory.",
      "title": "Command",
      "type": "string"
    }
  },
  "required": [
    "command"
  ],
  "title": "bash_input",
  "type": "object"
}
```

## `read_file`

- 模块：`tools.builtin`
- 描述：Read a text file in the task container.
- 返回：UTF-8 text, with invalid byte sequences replaced.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "File path in the task container.",
      "title": "Path",
      "type": "string"
    }
  },
  "required": [
    "path"
  ],
  "title": "read_file_input",
  "type": "object"
}
```

## `write_file`

- 模块：`tools.builtin`
- 描述：Create or overwrite a text file in the task container; create parent folders.
- 返回：Number of bytes written and output path.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Output file path in the task container.",
      "title": "Path",
      "type": "string"
    },
    "content": {
      "description": "Text content to write.",
      "title": "Content",
      "type": "string"
    }
  },
  "required": [
    "path",
    "content"
  ],
  "title": "write_file_input",
  "type": "object"
}
```

## `memory_read`

- 模块：`tools.memory`
- 描述：Read the current task's complete working memory before repeating work or after context loss.
- 返回：Complete Markdown memory or a controlled error.
- 执行上下文：Agent Memory Store 注入

```json
{
  "additionalProperties": false,
  "properties": {},
  "title": "memory_read_input",
  "type": "object"
}
```

## `memory_update`

- 模块：`tools.memory`
- 描述：Update important facts, decisions or progress by replacing one unique exact memory excerpt.
- 返回：Save confirmation with size and optional consolidation reminder, or an error.
- 执行上下文：Agent Memory Store 注入

```json
{
  "additionalProperties": false,
  "properties": {
    "old_str": {
      "description": "Nonempty exact text from current memory, matching once only.",
      "title": "Old Str",
      "type": "string"
    },
    "new_str": {
      "description": "Replacement text; empty deletes the excerpt. Preserve main headings.",
      "title": "New Str",
      "type": "string"
    }
  },
  "required": [
    "old_str",
    "new_str"
  ],
  "title": "memory_update_input",
  "type": "object"
}
```

## `memory_write`

- 模块：`tools.memory`
- 描述：Rewrite or consolidate current task memory, preserving important evidence and state.
- 返回：Save confirmation with size and optional consolidation reminder, or an error.
- 执行上下文：Agent Memory Store 注入

```json
{
  "additionalProperties": false,
  "properties": {
    "content": {
      "description": "Full Markdown with # MEMORY and exactly three ordered H2 sections TASK, KNOWLEDGE, STATE. Maximum 16384 UTF-8 bytes. Use deeper subheadings.",
      "title": "Content",
      "type": "string"
    }
  },
  "required": [
    "content"
  ],
  "title": "memory_write_input",
  "type": "object"
}
```

## `inspect_json`

- 模块：`tools.data.json_tools`
- 描述：Inspect the top-level structure of a JSON file without returning all its values.
- 返回：JSON type, size, and sample keys or list item types.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Input JSON file path in the task container (UTF-8).",
      "title": "Path",
      "type": "string"
    },
    "max_items": {
      "default": 20,
      "description": "Maximum top-level object keys to show (1 to 100).",
      "maximum": 100,
      "minimum": 1,
      "title": "Max Items",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "inspect_json_input",
  "type": "object"
}
```

## `preview_csv`

- 模块：`tools.data.csv_tools`
- 描述：Preview a UTF-8 CSV file with its header and a limited number of rows.
- 返回：Header, sample data rows and whether more rows exist.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "CSV file path in the task container.",
      "title": "Path",
      "type": "string"
    },
    "max_rows": {
      "default": 10,
      "description": "Maximum number of data rows, from 1 to 100.",
      "maximum": 100,
      "minimum": 1,
      "title": "Max Rows",
      "type": "integer"
    },
    "delimiter": {
      "default": ",",
      "description": "Single-character field separator; comma by default.",
      "maxLength": 1,
      "minLength": 1,
      "title": "Delimiter",
      "type": "string"
    }
  },
  "required": [
    "path"
  ],
  "title": "preview_csv_input",
  "type": "object"
}
```

## `calculate_statistics`

- 模块：`tools.data.statistics`
- 描述：Calculate basic descriptive statistics for a nonempty numeric sample.
- 返回：Count, minimum, maximum, mean, median and sample standard deviation (null when fewer than two values exist).
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "values": {
      "description": "Finite numeric values in consistent units, up to 10000 entries.",
      "items": {
        "type": "number"
      },
      "maxItems": 10000,
      "minItems": 1,
      "title": "Values",
      "type": "array"
    }
  },
  "required": [
    "values"
  ],
  "title": "calculate_statistics_input",
  "type": "object"
}
```

## `read_pdf_pages`

- 模块：`tools.document.pdf`
- 描述：Extract PDF text with page numbers and bounded output. Use for standards, letters and reports.
- 返回：Total page count, page-labelled text, next page and per-page continuation offsets; flags pages with no text.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "PDF file path inside the task container (TaskBridge single-read size limit applies).",
      "title": "Path",
      "type": "string"
    },
    "start_page": {
      "default": 1,
      "description": "First page, numbered from 1.",
      "minimum": 1,
      "title": "Start Page",
      "type": "integer"
    },
    "page_count": {
      "default": 3,
      "description": "Number of consecutive pages requested, at most 10. Fewer may fit the output budget.",
      "maximum": 10,
      "minimum": 1,
      "title": "Page Count",
      "type": "integer"
    },
    "max_chars_per_page": {
      "default": 3000,
      "description": "Maximum extracted characters for each page.",
      "maximum": 8000,
      "minimum": 100,
      "title": "Max Chars Per Page",
      "type": "integer"
    },
    "char_offset": {
      "default": 0,
      "description": "Character offset within the first requested page; use next_char_offset to continue a long page.",
      "minimum": 0,
      "title": "Char Offset",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "read_pdf_pages_input",
  "type": "object"
}
```

## `search_pdf_text`

- 模块：`tools.document.pdf`
- 描述：Find literal case-insensitive keywords in PDF text, with page references and excerpts; not semantic search or OCR.
- 返回：Matches with page numbers and excerpts, pages lacking text, and continuation or truncation information.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "PDF path inside the task container.",
      "title": "Path",
      "type": "string"
    },
    "queries": {
      "description": "One to ten literal keywords or phrases; matches any keyword.",
      "items": {
        "maxLength": 200,
        "minLength": 1,
        "type": "string"
      },
      "maxItems": 10,
      "minItems": 1,
      "title": "Queries",
      "type": "array"
    },
    "start_page": {
      "default": 1,
      "description": "First page to search, numbered from 1.",
      "minimum": 1,
      "title": "Start Page",
      "type": "integer"
    },
    "max_pages": {
      "default": 30,
      "description": "Maximum pages to scan in this call.",
      "maximum": 100,
      "minimum": 1,
      "title": "Max Pages",
      "type": "integer"
    },
    "max_hits": {
      "default": 15,
      "description": "Maximum returned matches; incomplete_page indicates a page whose matches were omitted.",
      "maximum": 40,
      "minimum": 1,
      "title": "Max Hits",
      "type": "integer"
    },
    "context_chars": {
      "default": 120,
      "description": "Characters of surrounding context on either side of each match.",
      "maximum": 300,
      "minimum": 20,
      "title": "Context Chars",
      "type": "integer"
    },
    "match_offset": {
      "default": 0,
      "description": "Skip this many matches on start_page; use next_match_offset and next_page together with unchanged queries to continue.",
      "minimum": 0,
      "title": "Match Offset",
      "type": "integer"
    }
  },
  "required": [
    "path",
    "queries"
  ],
  "title": "search_pdf_text_input",
  "type": "object"
}
```

## `inspect_excel`

- 模块：`tools.document.excel`
- 描述：List worksheets and reported dimensions in an XLSX or XLSM file before reading ranges.
- 返回：Worksheet names, visibility, reported row and column counts, and pagination.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Workbook path inside the task container. Legacy XLS is not supported.",
      "title": "Path",
      "type": "string"
    },
    "start_sheet": {
      "default": 1,
      "description": "First worksheet index, starting at 1.",
      "minimum": 1,
      "title": "Start Sheet",
      "type": "integer"
    },
    "max_sheets": {
      "default": 40,
      "description": "Maximum worksheet names returned per call.",
      "maximum": 100,
      "minimum": 1,
      "title": "Max Sheets",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "inspect_excel_input",
  "type": "object"
}
```

## `read_excel_range`

- 模块：`tools.document.excel`
- 描述：Read a bounded rectangular Excel range, with original row numbers and column letters. Does not edit or recalculate.
- 返回：Column labels, rows with values, next row if available, and addresses of truncated cells.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "XLSX or XLSM workbook path inside the task container.",
      "title": "Path",
      "type": "string"
    },
    "sheet": {
      "description": "Exact worksheet name from inspect_excel.",
      "title": "Sheet",
      "type": "string"
    },
    "start_row": {
      "default": 1,
      "description": "First row number, starting at 1.",
      "maximum": 1048576,
      "minimum": 1,
      "title": "Start Row",
      "type": "integer"
    },
    "row_count": {
      "default": 20,
      "description": "Requested number of rows, at most 100.",
      "maximum": 100,
      "minimum": 1,
      "title": "Row Count",
      "type": "integer"
    },
    "start_column": {
      "default": 1,
      "description": "First column index, A=1, B=2, and so on.",
      "maximum": 16384,
      "minimum": 1,
      "title": "Start Column",
      "type": "integer"
    },
    "column_count": {
      "default": 15,
      "description": "Requested number of columns, at most 50.",
      "maximum": 50,
      "minimum": 1,
      "title": "Column Count",
      "type": "integer"
    },
    "mode": {
      "default": "cached",
      "description": "cached returns stored values; formula returns formula strings where present.",
      "enum": [
        "cached",
        "formula"
      ],
      "title": "Mode",
      "type": "string"
    },
    "max_cell_chars": {
      "default": 300,
      "description": "Maximum characters per text cell; clipped cells are reported by address.",
      "maximum": 2000,
      "minimum": 20,
      "title": "Max Cell Chars",
      "type": "integer"
    }
  },
  "required": [
    "path",
    "sheet"
  ],
  "title": "read_excel_range_input",
  "type": "object"
}
```

## `create_docx`

- 模块：`tools.document.word`
- 描述：Create a new Word document for letters, memos or reports from supplied content. Overwrites the specified DOCX path; does not invent content or edit templates.
- 返回：Output path, written file size and body block count. Does not render or visually verify the document.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "WordBlock": {
      "properties": {
        "kind": {
          "description": "Type of document body block",
          "enum": [
            "paragraph",
            "heading",
            "bullet",
            "numbered",
            "table",
            "page_break"
          ],
          "title": "Kind",
          "type": "string"
        },
        "text": {
          "default": "",
          "description": "Paragraph, heading or list item text; empty for table or page break",
          "maxLength": 12000,
          "title": "Text",
          "type": "string"
        },
        "level": {
          "default": 1,
          "description": "Heading level, 1 to 3; ignored for other kinds",
          "maximum": 3,
          "minimum": 1,
          "title": "Level",
          "type": "integer"
        },
        "rows": {
          "description": "Table rows including optional header as first row; rectangular, at most 12 columns",
          "items": {
            "items": {
              "type": "string"
            },
            "type": "array"
          },
          "maxItems": 100,
          "title": "Rows",
          "type": "array"
        }
      },
      "required": [
        "kind"
      ],
      "title": "WordBlock",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Destination .docx file path in the task container; parent directory must exist.",
      "title": "Path",
      "type": "string"
    },
    "blocks": {
      "description": "Ordered paragraphs, headings, list items, rectangular tables, or page breaks. Provide all wording explicitly.",
      "items": {
        "$ref": "#/$defs/WordBlock"
      },
      "maxItems": 150,
      "minItems": 1,
      "title": "Blocks",
      "type": "array"
    },
    "title": {
      "default": "",
      "description": "Optional displayed title; omit for a letter that starts with an address or date.",
      "maxLength": 300,
      "title": "Title",
      "type": "string"
    }
  },
  "required": [
    "path",
    "blocks"
  ],
  "title": "create_docx_input",
  "type": "object"
}
```

## `read_docx_blocks`

- 模块：`tools.document.word`
- 描述：Read Word body paragraphs and tables in document order, preserving block indices and paragraph styles.
- 返回：Ordered body blocks, total block count, truncation flags, and next block for pagination.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "DOCX file path inside the task container (not legacy DOC).",
      "title": "Path",
      "type": "string"
    },
    "start_block": {
      "default": 1,
      "description": "First body paragraph or table index, starting at 1.",
      "minimum": 1,
      "title": "Start Block",
      "type": "integer"
    },
    "block_count": {
      "default": 30,
      "description": "Maximum number of consecutive blocks to return.",
      "maximum": 100,
      "minimum": 1,
      "title": "Block Count",
      "type": "integer"
    },
    "max_chars_per_block": {
      "default": 2000,
      "description": "Text budget per paragraph or table; truncated blocks are flagged.",
      "maximum": 8000,
      "minimum": 100,
      "title": "Max Chars Per Block",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "read_docx_blocks_input",
  "type": "object"
}
```

## `inspect_dxf`

- 模块：`tools.cad_bim.dxf`
- 描述：Inspect a DXF drawing's layers, layouts, block definitions, entity counts and declared units before querying geometry.
- 返回：DXF version, unit code, capped layer/layout/block inventories and entity counts.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "DXF file path in the task container; TaskBridge single-read limit applies.",
      "title": "Path",
      "type": "string"
    }
  },
  "required": [
    "path"
  ],
  "title": "inspect_dxf_input",
  "type": "object"
}
```

## `query_dxf_entities`

- 模块：`tools.cad_bim.dxf`
- 描述：Read DXF text labels and basic geometry by layer/type/layout, retaining handles and coordinates for drawing interpretation.
- 返回：Matched entity count, text/geometry records, continuation offset and coordinate limitations.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "DXF file path in the task container.",
      "title": "Path",
      "type": "string"
    },
    "space": {
      "default": "Model",
      "description": "Layout name (Model by default), or block:NAME to inspect a block definition.",
      "title": "Space",
      "type": "string"
    },
    "layers": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional exact layer names, case insensitive.",
      "title": "Layers"
    },
    "entity_types": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional DXF entity types, for example TEXT, MTEXT, LINE, LWPOLYLINE, INSERT, CIRCLE.",
      "title": "Entity Types"
    },
    "text_contains": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional case-insensitive substring filter for text entities only.",
      "title": "Text Contains"
    },
    "offset": {
      "default": 0,
      "description": "Zero-based index among matched entities; use next_offset for continuation.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 30,
      "description": "Maximum entities per call; fewer may fit result budget.",
      "maximum": 100,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    },
    "max_vertices": {
      "default": 40,
      "description": "Maximum vertices returned per polyline; truncation is explicitly flagged.",
      "maximum": 200,
      "minimum": 2,
      "title": "Max Vertices",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "query_dxf_entities_input",
  "type": "object"
}
```

## `calculate_pipe_hydraulics`

- 模块：`tools.engineering.hydraulics`
- 描述：Calculate full circular pipe volume, mean velocity, Reynolds number, Darcy-Weisbach friction and minor head losses for a single segment. No static lift or equipment losses included.
- 返回：Volume in US gallons, velocity in ft/s, Reynolds number, Darcy factor and losses in feet of fluid and psi.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "flow_gpm": {
      "description": "Flow through this segment in US gallons per minute, not total parallel-branch flow.",
      "minimum": 0,
      "title": "Flow Gpm",
      "type": "number"
    },
    "inside_diameter_in": {
      "description": "Actual internal diameter in inches, not nominal pipe size.",
      "exclusiveMinimum": 0,
      "title": "Inside Diameter In",
      "type": "number"
    },
    "length_ft": {
      "description": "Physical pipe length in feet, not schematic drawing length.",
      "minimum": 0,
      "title": "Length Ft",
      "type": "number"
    },
    "density_kg_m3": {
      "description": "Fluid density in kg/m³ at the operating condition.",
      "exclusiveMinimum": 0,
      "title": "Density Kg M3",
      "type": "number"
    },
    "dynamic_viscosity_pa_s": {
      "description": "Fluid dynamic viscosity in Pa·s at the operating condition.",
      "exclusiveMinimum": 0,
      "title": "Dynamic Viscosity Pa S",
      "type": "number"
    },
    "roughness_ft": {
      "description": "Absolute internal roughness in feet.",
      "minimum": 0,
      "title": "Roughness Ft",
      "type": "number"
    },
    "minor_loss_k": {
      "default": 0,
      "description": "Sum of dimensionless minor-loss coefficients referenced to this segment velocity.",
      "minimum": 0,
      "title": "Minor Loss K",
      "type": "number"
    },
    "darcy_friction_factor": {
      "anyOf": [
        {
          "exclusiveMinimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional supplied Darcy factor; otherwise 64/Re for laminar and Haaland for turbulent flow. Transitional flow requires an explicit factor.",
      "title": "Darcy Friction Factor"
    }
  },
  "required": [
    "flow_gpm",
    "inside_diameter_in",
    "length_ft",
    "density_kg_m3",
    "dynamic_viscosity_pa_s",
    "roughness_ft"
  ],
  "title": "calculate_pipe_hydraulics_input",
  "type": "object"
}
```

## `interpolate_curve`

- 模块：`tools.engineering.curves`
- 描述：Piecewise linear interpolation of tabulated engineering curves, e.g. pump head versus flow; never extrapolates.
- 返回：Interpolated y, bounding table points and method; an error for duplicate x or out-of-range input.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "CurvePoint": {
      "properties": {
        "x": {
          "description": "Independent coordinate in consistent user-selected units",
          "title": "X",
          "type": "number"
        },
        "y": {
          "description": "Dependent coordinate in consistent user-selected units",
          "title": "Y",
          "type": "number"
        }
      },
      "required": [
        "x",
        "y"
      ],
      "title": "CurvePoint",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "points": {
      "description": "At least two unique x/y points from one curve, using consistent units; order may be arbitrary.",
      "items": {
        "$ref": "#/$defs/CurvePoint"
      },
      "maxItems": 200,
      "minItems": 2,
      "title": "Points",
      "type": "array"
    },
    "x": {
      "description": "Requested independent coordinate in the same units as the table x values.",
      "title": "X",
      "type": "number"
    }
  },
  "required": [
    "points",
    "x"
  ],
  "title": "interpolate_curve_input",
  "type": "object"
}
```

## `check_schedule_resources`

- 模块：`tools.optimization.schedule`
- 描述：Check exclusive equipment/crew overlaps and allocate uniform activity quantities across calendar days. Does not optimize schedules or verify dependencies.
- 返回：Daily quantity totals, limit violations, exclusive resource overlap count and examples, and total quantity; daily details capped at 90 days.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Activity": {
      "properties": {
        "id": {
          "description": "Unique activity identifier",
          "maxLength": 100,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "start_h": {
          "description": "Start hour from time origin",
          "maximum": 87600,
          "minimum": 0,
          "title": "Start H",
          "type": "number"
        },
        "finish_h": {
          "description": "Finish hour from time origin",
          "maximum": 87600,
          "minimum": 0,
          "title": "Finish H",
          "type": "number"
        },
        "quantity": {
          "default": 0,
          "description": "Total uniform resource draw across the interval, e.g. gallons",
          "minimum": 0,
          "title": "Quantity",
          "type": "number"
        },
        "resources": {
          "description": "Exclusive resource IDs used for the entire activity, e.g. crew or equipment unit",
          "items": {
            "type": "string"
          },
          "maxItems": 20,
          "title": "Resources",
          "type": "array"
        }
      },
      "required": [
        "id",
        "start_h",
        "finish_h"
      ],
      "title": "Activity",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "activities": {
      "description": "Activities with unique IDs, start/finish hours, optional quantity and exclusive resource IDs.",
      "items": {
        "$ref": "#/$defs/Activity"
      },
      "maxItems": 300,
      "minItems": 1,
      "title": "Activities",
      "type": "array"
    },
    "daily_quantity_limit": {
      "anyOf": [
        {
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional maximum total quantity per calendar day, in the same units as activity quantity.",
      "title": "Daily Quantity Limit"
    },
    "origin_hour_of_day": {
      "default": 0,
      "description": "Local clock hour at time zero; 0 means midnight. Days are numbered from 0.",
      "exclusiveMaximum": 24,
      "minimum": 0,
      "title": "Origin Hour Of Day",
      "type": "number"
    }
  },
  "required": [
    "activities"
  ],
  "title": "check_schedule_resources_input",
  "type": "object"
}
```

## `validate_csv`

- 模块：`tools.verification.csv_validation`
- 描述：Validate a UTF-8 comma-separated deliverable: exact headers (case-insensitive), row width, finite numeric fields, and optional composite-key uniqueness. Reports errors without altering the file.
- 返回：Validity, row count, missing columns, total issue count and bounded examples. Does not check engineering correctness.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "CSV file path in the task container.",
      "title": "Path",
      "type": "string"
    },
    "required_columns": {
      "description": "Required header names, compared case-insensitively after stripping whitespace.",
      "items": {
        "type": "string"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Required Columns",
      "type": "array"
    },
    "numeric_columns": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Columns that must contain finite numbers; blank values are errors unless nullable.",
      "title": "Numeric Columns"
    },
    "nullable_numeric_columns": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Subset of numeric columns in which null tokens are allowed.",
      "title": "Nullable Numeric Columns"
    },
    "unique_key_columns": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional composite key; duplicate keys and empty key components are errors.",
      "title": "Unique Key Columns"
    },
    "null_tokens": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Allowed null markers only in nullable numeric columns; defaults to empty string, N/A, NONE and -- (case insensitive).",
      "title": "Null Tokens"
    },
    "max_examples": {
      "default": 20,
      "description": "Maximum validation issue examples to return; all rows are still checked.",
      "maximum": 40,
      "minimum": 1,
      "title": "Max Examples",
      "type": "integer"
    }
  },
  "required": [
    "path",
    "required_columns"
  ],
  "title": "validate_csv_input",
  "type": "object"
}
```

## `create_zip_archive`

- 模块：`tools.data.archive`
- 描述：Create a ZIP deliverable from explicitly named task files. Does not discover files or include directories implicitly. Existing destination is overwritten only after all inputs are read and ZIP creation succeeds.
- 返回：Destination path, bytes written and archive member names. A failed remote write can leave a partial output.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "ArchiveMember": {
      "properties": {
        "path": {
          "description": "Source file path in the task container",
          "minLength": 1,
          "title": "Path",
          "type": "string"
        },
        "name": {
          "description": "Relative archive member name, with forward slashes",
          "maxLength": 240,
          "minLength": 1,
          "title": "Name",
          "type": "string"
        }
      },
      "required": [
        "path",
        "name"
      ],
      "title": "ArchiveMember",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Destination ZIP path in the task container; must end in .zip.",
      "title": "Path",
      "type": "string"
    },
    "files": {
      "description": "Source paths and relative archive member names. Each source is subject to TaskBridge's single-read limit; total uncompressed input is capped at 40 MiB.",
      "items": {
        "$ref": "#/$defs/ArchiveMember"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Files",
      "type": "array"
    }
  },
  "required": [
    "path",
    "files"
  ],
  "title": "create_zip_archive_input",
  "type": "object"
}
```

## `check_site_layout`

- 模块：`tools.cad_bim.geometry`
- 描述：Check candidate planar building footprints against caller-supplied parcel, exclusions, setbacks, area, aspect, overlaps and separations. Use separately for each phase with the active footprints. Does not infer requirements from prose.
- 返回：Per-footprint area, centroid, boundary distance and aspect; sum of counted areas, union area, coverage fraction, total violations and first 40 violation records. A pass covers only supplied rules.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Footprint": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique footprint identifier",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "polygon": {
          "description": "Exterior polygon vertices in metres, no holes",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 3,
          "title": "Polygon",
          "type": "array"
        },
        "setback_m": {
          "default": 0,
          "description": "Minimum distance from parcel boundary",
          "minimum": 0,
          "title": "Setback M",
          "type": "number"
        },
        "min_area_m2": {
          "default": 0,
          "description": "Minimum footprint area",
          "minimum": 0,
          "title": "Min Area M2",
          "type": "number"
        },
        "max_aspect": {
          "anyOf": [
            {
              "minimum": 1,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Maximum long-to-short side ratio of minimum rotated bounding rectangle",
          "title": "Max Aspect"
        },
        "count_coverage": {
          "default": true,
          "description": "Include this footprint in total covered area",
          "title": "Count Coverage",
          "type": "boolean"
        }
      },
      "required": [
        "id",
        "polygon"
      ],
      "title": "Footprint",
      "type": "object"
    },
    "Obstacle": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Exclusion identifier",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "polygon": {
          "description": "Exterior polygon vertices in metres",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 3,
          "title": "Polygon",
          "type": "array"
        },
        "buffer_m": {
          "default": 0,
          "description": "Required additional clearance around exclusion",
          "minimum": 0,
          "title": "Buffer M",
          "type": "number"
        }
      },
      "required": [
        "id",
        "polygon"
      ],
      "title": "Obstacle",
      "type": "object"
    },
    "Separation": {
      "additionalProperties": false,
      "properties": {
        "a": {
          "description": "First footprint ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "A",
          "type": "string"
        },
        "b": {
          "description": "Second footprint ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "B",
          "type": "string"
        },
        "min_distance_m": {
          "description": "Minimum edge-to-edge separation in metres",
          "minimum": 0,
          "title": "Min Distance M",
          "type": "number"
        }
      },
      "required": [
        "a",
        "b",
        "min_distance_m"
      ],
      "title": "Separation",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "parcel": {
      "description": "Exterior vertices of the lot polygon in metres, no holes.",
      "items": {
        "maxItems": 2,
        "minItems": 2,
        "prefixItems": [
          {
            "type": "number"
          },
          {
            "type": "number"
          }
        ],
        "type": "array"
      },
      "maxItems": 500,
      "minItems": 3,
      "title": "Parcel",
      "type": "array"
    },
    "footprints": {
      "description": "Candidate footprints, individual setbacks, area and aspect rules, and coverage flags.",
      "items": {
        "$ref": "#/$defs/Footprint"
      },
      "maxItems": 40,
      "minItems": 1,
      "title": "Footprints",
      "type": "array"
    },
    "obstacles": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Obstacle"
          },
          "maxItems": 40,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Exclusion polygons and required buffers, applicable to all supplied footprints.",
      "title": "Obstacles"
    },
    "separations": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Separation"
          },
          "maxItems": 200,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Explicit footprint pairs with minimum edge-to-edge distances.",
      "title": "Separations"
    },
    "max_coverage_ratio": {
      "anyOf": [
        {
          "maximum": 1,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional maximum covered fraction of the parcel (0 to 1, not percent).",
      "title": "Max Coverage Ratio"
    }
  },
  "required": [
    "parcel",
    "footprints"
  ],
  "title": "check_site_layout_input",
  "type": "object"
}
```

## `route_planar_path`

- 模块：`tools.cad_bim.geometry`
- 描述：Find a short straight-segment centreline inside a planar parcel using a visibility graph and Dijkstra search. Uses conservative mitred obstacle buffers; boundary touching is allowed. Not a road design or turning-radius solver. For a road, supply half the width plus desired safety margin as clearance; a frontage endpoint needs boundary_clearance_m=0.
- 返回：Found flag, polyline coordinates, length and vertex count, or explanation when no route or search limit reached.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Obstacle": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Exclusion identifier",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "polygon": {
          "description": "Exterior polygon vertices in metres",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 3,
          "title": "Polygon",
          "type": "array"
        },
        "buffer_m": {
          "default": 0,
          "description": "Required additional clearance around exclusion",
          "minimum": 0,
          "title": "Buffer M",
          "type": "number"
        }
      },
      "required": [
        "id",
        "polygon"
      ],
      "title": "Obstacle",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "parcel": {
      "description": "Exterior vertices of the allowed region in metres, no holes.",
      "items": {
        "maxItems": 2,
        "minItems": 2,
        "prefixItems": [
          {
            "type": "number"
          },
          {
            "type": "number"
          }
        ],
        "type": "array"
      },
      "maxItems": 500,
      "minItems": 3,
      "title": "Parcel",
      "type": "array"
    },
    "start": {
      "description": "Start centreline point [x,y] in metres.",
      "maxItems": 2,
      "minItems": 2,
      "prefixItems": [
        {
          "type": "number"
        },
        {
          "type": "number"
        }
      ],
      "title": "Start",
      "type": "array"
    },
    "end": {
      "description": "End centreline point [x,y] in metres.",
      "maxItems": 2,
      "minItems": 2,
      "prefixItems": [
        {
          "type": "number"
        },
        {
          "type": "number"
        }
      ],
      "title": "End",
      "type": "array"
    },
    "obstacles": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Obstacle"
          },
          "maxItems": 40,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Exclusion polygons with individual extra buffers.",
      "title": "Obstacles"
    },
    "clearance_m": {
      "default": 0,
      "description": "Extra clearance added to every obstacle buffer, e.g. half road width.",
      "minimum": 0,
      "title": "Clearance M",
      "type": "number"
    },
    "boundary_clearance_m": {
      "default": 0,
      "description": "Inward offset of parcel boundary for centreline search; zero allows frontage endpoints.",
      "minimum": 0,
      "title": "Boundary Clearance M",
      "type": "number"
    }
  },
  "required": [
    "parcel",
    "start",
    "end"
  ],
  "title": "route_planar_path_input",
  "type": "object"
}
```

## `check_planar_network`

- 模块：`tools.cad_bim.networks`
- 描述：Check one network type at a time: geometric connectivity, segment lengths, point connection distances, exclusion conflicts and quantities. Joins are based on minimum distance between whole polylines, not only endpoints. Corridor area uses flat caps and mitred joins. To assess a phase, supply only active lines. No graph semantics, common-bus exceptions, turning radii or road frontage exceptions are inferred.
- 返回：Drawn length, unique corridor area, connected components, point distances and first 40 violations plus total violation count.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "ConnectionPoint": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Point ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "point": {
          "description": "Connection location in metres",
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "type": "number"
            },
            {
              "type": "number"
            }
          ],
          "title": "Point",
          "type": "array"
        },
        "max_distance_m": {
          "description": "Maximum distance to a line of the selected network",
          "minimum": 0,
          "title": "Max Distance M",
          "type": "number"
        }
      },
      "required": [
        "id",
        "point",
        "max_distance_m"
      ],
      "title": "ConnectionPoint",
      "type": "object"
    },
    "NetworkLine": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique polyline ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "type": {
          "description": "Network type, e.g. road or mv_power",
          "maxLength": 80,
          "minLength": 1,
          "title": "Type",
          "type": "string"
        },
        "geom": {
          "description": "Ordered centreline vertices in metres",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 2,
          "title": "Geom",
          "type": "array"
        },
        "width_m": {
          "anyOf": [
            {
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Full corridor width in metres; omit for a zero-width utility",
          "title": "Width M"
        },
        "phase": {
          "default": 1,
          "description": "Construction phase",
          "maximum": 100,
          "minimum": 1,
          "title": "Phase",
          "type": "integer"
        }
      },
      "required": [
        "id",
        "type",
        "geom"
      ],
      "title": "NetworkLine",
      "type": "object"
    },
    "Obstacle": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Exclusion identifier",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "polygon": {
          "description": "Exterior polygon vertices in metres",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 3,
          "title": "Polygon",
          "type": "array"
        },
        "buffer_m": {
          "default": 0,
          "description": "Required additional clearance around exclusion",
          "minimum": 0,
          "title": "Buffer M",
          "type": "number"
        }
      },
      "required": [
        "id",
        "polygon"
      ],
      "title": "Obstacle",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "lines": {
      "description": "Candidate polylines with types, optional full widths and phase tags.",
      "items": {
        "$ref": "#/$defs/NetworkLine"
      },
      "maxItems": 60,
      "minItems": 1,
      "title": "Lines",
      "type": "array"
    },
    "network_type": {
      "description": "Exact type to select from lines, e.g. road.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Network Type",
      "type": "string"
    },
    "join_tolerance_m": {
      "default": 0,
      "description": "Maximum gap between polylines that counts as a connection.",
      "minimum": 0,
      "title": "Join Tolerance M",
      "type": "number"
    },
    "min_segment_length_m": {
      "default": 0,
      "description": "Minimum allowed length of every drawn segment.",
      "minimum": 0,
      "title": "Min Segment Length M",
      "type": "number"
    },
    "points": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/ConnectionPoint"
          },
          "maxItems": 40,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Connection points that must be within their supplied distances of the selected network.",
      "title": "Points"
    },
    "obstacles": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Obstacle"
          },
          "maxItems": 40,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Exclusions with extra buffers that the line/corridor must not enter.",
      "title": "Obstacles"
    },
    "parcel": {
      "anyOf": [
        {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 3,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional parcel polygon; both centreline and full corridor must stay inside, no entrance exception.",
      "title": "Parcel"
    },
    "max_length_m": {
      "anyOf": [
        {
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional cap on total drawn length (overlapping lengths counted separately).",
      "title": "Max Length M"
    },
    "require_connected": {
      "default": true,
      "description": "Whether disconnected components constitute a violation.",
      "title": "Require Connected",
      "type": "boolean"
    }
  },
  "required": [
    "lines",
    "network_type"
  ],
  "title": "check_planar_network_input",
  "type": "object"
}
```

## `create_ifc_site_model`

- 模块：`tools.cad_bim.ifc`
- 描述：Generate a small raw IFC4 STEP site massing model with SI metre units, one project/site, true extruded IfcBuilding solids, storeys, and identity property sets. The default DCD property-set names match the published site-layout interchange convention; network/graph data are embedded JSON, not physical road or cable solids. Validates supplied input structure, not design feasibility or IFC tessellation. Writes via TaskBridge; no BIM library is needed in the task container. Remote write failure may leave a partial file.
- 返回：Destination path, bytes written, building areas/heights/storeys/GFA and network count. Geometry is not independently tessellated; external IFC parser validation is recommended.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "NetworkEdge": {
      "additionalProperties": false,
      "properties": {
        "u": {
          "description": "First node ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "U",
          "type": "string"
        },
        "v": {
          "description": "Second node ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "V",
          "type": "string"
        },
        "type": {
          "description": "Edge type",
          "maxLength": 80,
          "minLength": 1,
          "title": "Type",
          "type": "string"
        },
        "via": {
          "anyOf": [
            {
              "maxLength": 80,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "ID of the polyline realizing this edge, when applicable",
          "title": "Via"
        }
      },
      "required": [
        "u",
        "v",
        "type"
      ],
      "title": "NetworkEdge",
      "type": "object"
    },
    "NetworkGraph": {
      "additionalProperties": false,
      "properties": {
        "nodes": {
          "description": "Distinct graph node IDs",
          "items": {
            "maxLength": 80,
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 200,
          "title": "Nodes",
          "type": "array"
        },
        "edges": {
          "description": "Typed edges linking graph nodes",
          "items": {
            "$ref": "#/$defs/NetworkEdge"
          },
          "maxItems": 300,
          "title": "Edges",
          "type": "array"
        }
      },
      "required": [
        "nodes",
        "edges"
      ],
      "title": "NetworkGraph",
      "type": "object"
    },
    "NetworkLine": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique polyline ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "type": {
          "description": "Network type, e.g. road or mv_power",
          "maxLength": 80,
          "minLength": 1,
          "title": "Type",
          "type": "string"
        },
        "geom": {
          "description": "Ordered centreline vertices in metres",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 2,
          "title": "Geom",
          "type": "array"
        },
        "width_m": {
          "anyOf": [
            {
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Full corridor width in metres; omit for a zero-width utility",
          "title": "Width M"
        },
        "phase": {
          "default": 1,
          "description": "Construction phase",
          "maximum": 100,
          "minimum": 1,
          "title": "Phase",
          "type": "integer"
        }
      },
      "required": [
        "id",
        "type",
        "geom"
      ],
      "title": "NetworkLine",
      "type": "object"
    },
    "SiteBuilding": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique building ID, also used in the graph",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "type": {
          "description": "Program or use classification",
          "maxLength": 80,
          "minLength": 1,
          "title": "Type",
          "type": "string"
        },
        "polygon": {
          "description": "Simple footprint vertices in world metres; no holes",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 3,
          "title": "Polygon",
          "type": "array"
        },
        "top_z_m": {
          "description": "Top of solid above grade, zero allowed for below-grade works",
          "title": "Top Z M",
          "type": "number"
        },
        "base_z_m": {
          "default": 0,
          "description": "Base elevation of solid in metres; must be below top",
          "title": "Base Z M",
          "type": "number"
        },
        "phase": {
          "default": 1,
          "description": "Construction phase",
          "maximum": 100,
          "minimum": 1,
          "title": "Phase",
          "type": "integer"
        },
        "storeys": {
          "default": 1,
          "description": "Number of actual IfcBuildingStorey entities; use zero for non-storeyed works if permitted",
          "maximum": 100,
          "minimum": 0,
          "title": "Storeys",
          "type": "integer"
        }
      },
      "required": [
        "id",
        "type",
        "polygon",
        "top_z_m"
      ],
      "title": "SiteBuilding",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Destination IFC file in task container; must end in .ifc. Overwrites existing file after generation succeeds.",
      "title": "Path",
      "type": "string"
    },
    "name": {
      "description": "Project name.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Name",
      "type": "string"
    },
    "buildings": {
      "description": "Program buildings with exterior world-coordinate footprints, vertical extents, phases and storey counts. For an at-grade top of zero set a negative base elevation.",
      "items": {
        "$ref": "#/$defs/SiteBuilding"
      },
      "maxItems": 40,
      "minItems": 1,
      "title": "Buildings",
      "type": "array"
    },
    "networks": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/NetworkLine"
          },
          "maxItems": 60,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional road/utility centreline records, widths and phase tags; provide graph when nonempty.",
      "title": "Networks"
    },
    "graph": {
      "anyOf": [
        {
          "$ref": "#/$defs/NetworkGraph"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Graph nodes including all building IDs and typed connectivity edges; omitted only for a building-only model."
    },
    "layout_pset_name": {
      "default": "DCD_Layout",
      "description": "Identity property-set name on each building.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Layout Pset Name",
      "type": "string"
    },
    "network_pset_name": {
      "default": "DCD_Networks",
      "description": "JSON network property-set name on site.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Network Pset Name",
      "type": "string"
    }
  },
  "required": [
    "path",
    "name",
    "buildings"
  ],
  "title": "create_ifc_site_model_input",
  "type": "object"
}
```

## `calculate_screened_sound`

- 模块：`tools.engineering.acoustics`
- 描述：Calculate free-field spherical spreading of point sound sources and energetic summation at each receiver. Credit one fixed insertion loss when the 3D sightline crosses a supplied solid screen (not per screen). Also reports blocked sightlines for screening studies; rerun with actual eye/source heights for visibility. No diffraction, atmospheric or ground correction.
- 返回：Receiver totals and compliance, individual contributions and blocker IDs for first 25 pairs, total pair count and truncation flag.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Receiver": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Receiver identifier",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "point": {
          "description": "Receiver x,y,z in metres",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            }
          ],
          "title": "Point",
          "type": "array"
        }
      },
      "required": [
        "id",
        "point"
      ],
      "title": "Receiver",
      "type": "object"
    },
    "Screen": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Screen identifier; matching source or receiver ID is excluded from its own sightline",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "polygon": {
          "description": "Solid screen footprint in metres",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 3,
          "title": "Polygon",
          "type": "array"
        },
        "top_z_m": {
          "description": "Screen top elevation in metres",
          "title": "Top Z M",
          "type": "number"
        },
        "bottom_z_m": {
          "default": 0,
          "description": "Screen bottom elevation in metres",
          "title": "Bottom Z M",
          "type": "number"
        }
      },
      "required": [
        "id",
        "polygon",
        "top_z_m"
      ],
      "title": "Screen",
      "type": "object"
    },
    "SoundSource": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Source identifier",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "point": {
          "description": "Source x,y,z in metres",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            }
          ],
          "title": "Point",
          "type": "array"
        },
        "sound_power_db": {
          "description": "Sound power level in dB",
          "maximum": 250,
          "minimum": -100,
          "title": "Sound Power Db",
          "type": "number"
        }
      },
      "required": [
        "id",
        "point",
        "sound_power_db"
      ],
      "title": "SoundSource",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "sources": {
      "description": "Source positions and sound power levels; use actual equipment elevations.",
      "items": {
        "$ref": "#/$defs/SoundSource"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Sources",
      "type": "array"
    },
    "receivers": {
      "description": "Receiver positions including receiver height.",
      "items": {
        "$ref": "#/$defs/Receiver"
      },
      "maxItems": 15,
      "minItems": 1,
      "title": "Receivers",
      "type": "array"
    },
    "screens": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Screen"
          },
          "maxItems": 50,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Solid screening prisms; do not include objects that are not eligible barriers.",
      "title": "Screens"
    },
    "insertion_loss_db": {
      "default": 10,
      "description": "Single attenuation credited to a screened source-receiver ray.",
      "maximum": 100,
      "minimum": 0,
      "title": "Insertion Loss Db",
      "type": "number"
    },
    "spreading_constant_db": {
      "default": 11,
      "description": "Constant C in Lp = Lw - 20 log10(distance_m) - C.",
      "maximum": 50,
      "minimum": 0,
      "title": "Spreading Constant Db",
      "type": "number"
    },
    "limit_db": {
      "anyOf": [
        {
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional cumulative sound level limit at each receiver.",
      "title": "Limit Db"
    }
  },
  "required": [
    "sources",
    "receivers"
  ],
  "title": "calculate_screened_sound_input",
  "type": "object"
}
```

## `find_image_components`

- 模块：`tools.image.raster`
- 描述：Find bounded connected dark-ink components in an image crop. Use to locate legend marks, inspect candidate symbol sizes or separate small marks from drawing lines. Coordinates refer to original image pixels.
- 返回：Total filtered component count, bounding boxes, centroids and continuation offset; not a semantic count.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task raster image path.",
      "title": "Path",
      "type": "string"
    },
    "region": {
      "anyOf": [
        {
          "maxItems": 4,
          "minItems": 4,
          "prefixItems": [
            {
              "type": "integer"
            },
            {
              "type": "integer"
            },
            {
              "type": "integer"
            },
            {
              "type": "integer"
            }
          ],
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional [left,top,right,bottom] crop; right/bottom exclusive.",
      "title": "Region"
    },
    "threshold": {
      "default": 160,
      "description": "Maximum grayscale intensity counted as foreground.",
      "maximum": 254,
      "minimum": 0,
      "title": "Threshold",
      "type": "integer"
    },
    "min_area": {
      "default": 20,
      "description": "Minimum foreground component pixel area.",
      "minimum": 1,
      "title": "Min Area",
      "type": "integer"
    },
    "max_area": {
      "default": 10000,
      "description": "Maximum foreground component pixel area.",
      "minimum": 1,
      "title": "Max Area",
      "type": "integer"
    },
    "min_size": {
      "default": 3,
      "description": "Minimum bounding box width and height in pixels.",
      "minimum": 1,
      "title": "Min Size",
      "type": "integer"
    },
    "max_size": {
      "default": 150,
      "description": "Maximum bounding box width and height in pixels.",
      "minimum": 1,
      "title": "Max Size",
      "type": "integer"
    },
    "close_px": {
      "default": 1,
      "description": "Morphological closing kernel size; 1 disables closing; larger sizes can join separate ink strokes.",
      "maximum": 9,
      "minimum": 1,
      "title": "Close Px",
      "type": "integer"
    },
    "offset": {
      "default": 0,
      "description": "Component pagination offset, sorted top-to-bottom then left-to-right.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 40,
      "description": "Maximum components returned per call.",
      "maximum": 60,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "find_image_components_input",
  "type": "object"
}
```

## `inspect_image_region`

- 模块：`tools.image.raster`
- 描述：Inspect raster dimensions and an approximate ASCII darkness map of a selected crop. Useful for locating drawing details or checking a symbol in a text-only agent; not OCR.
- 返回：Original dimensions, crop coordinates, dark fraction and a bounded text raster preview.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task image path, e.g. PNG or JPEG, within the TaskBridge single-read limit.",
      "title": "Path",
      "type": "string"
    },
    "region": {
      "anyOf": [
        {
          "maxItems": 4,
          "minItems": 4,
          "prefixItems": [
            {
              "type": "integer"
            },
            {
              "type": "integer"
            },
            {
              "type": "integer"
            },
            {
              "type": "integer"
            }
          ],
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional [left,top,right,bottom] in original pixels, right/bottom exclusive; defaults to full image.",
      "title": "Region"
    },
    "threshold": {
      "default": 160,
      "description": "Grayscale values at or below this value are treated as dark ink.",
      "maximum": 254,
      "minimum": 0,
      "title": "Threshold",
      "type": "integer"
    },
    "columns": {
      "default": 60,
      "description": "Maximum ASCII preview columns.",
      "maximum": 100,
      "minimum": 8,
      "title": "Columns",
      "type": "integer"
    },
    "rows": {
      "default": 30,
      "description": "Maximum ASCII preview rows.",
      "maximum": 60,
      "minimum": 4,
      "title": "Rows",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "inspect_image_region_input",
  "type": "object"
}
```

## `match_image_symbols`

- 模块：`tools.image.raster`
- 描述：Search a raster drawing using caller-selected symbol crops and normalized binary template correlation, with scale/rotation options and same-label overlap suppression. Counts are candidates only: review ambiguous overlaps, unmatched symbols, note-only devices, revision and match-line rules independently.
- 返回：Candidate counts by label, ambiguous count, cap warnings, paginated coordinates and scores; optionally a full candidate CSV. Never an exact or verified takeoff.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "SymbolTemplate": {
      "additionalProperties": false,
      "properties": {
        "label": {
          "description": "Caller-assigned symbol identifier",
          "maxLength": 80,
          "minLength": 1,
          "title": "Label",
          "type": "string"
        },
        "region": {
          "description": "Template crop [left,top,right,bottom] in template image; include the whole symbol but no other marks",
          "maxItems": 4,
          "minItems": 4,
          "prefixItems": [
            {
              "type": "integer"
            },
            {
              "type": "integer"
            },
            {
              "type": "integer"
            },
            {
              "type": "integer"
            }
          ],
          "title": "Region",
          "type": "array"
        }
      },
      "required": [
        "label",
        "region"
      ],
      "title": "SymbolTemplate",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task plan image path.",
      "title": "Path",
      "type": "string"
    },
    "template_path": {
      "description": "Task image containing reference symbols, usually a legend.",
      "title": "Template Path",
      "type": "string"
    },
    "templates": {
      "description": "Unique labels and template crop boxes in the reference image.",
      "items": {
        "$ref": "#/$defs/SymbolTemplate"
      },
      "maxItems": 24,
      "minItems": 1,
      "title": "Templates",
      "type": "array"
    },
    "region": {
      "anyOf": [
        {
          "maxItems": 4,
          "minItems": 4,
          "prefixItems": [
            {
              "type": "integer"
            },
            {
              "type": "integer"
            },
            {
              "type": "integer"
            },
            {
              "type": "integer"
            }
          ],
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional plan search crop [left,top,right,bottom], in original pixels.",
      "title": "Region"
    },
    "threshold": {
      "default": 160,
      "description": "Maximum grayscale intensity counted as dark ink in both images.",
      "maximum": 254,
      "minimum": 0,
      "title": "Threshold",
      "type": "integer"
    },
    "min_score": {
      "default": 0.8,
      "description": "Minimum normalized correlation; calibrate on known marks before using counts.",
      "maximum": 1,
      "minimum": 0.1,
      "title": "Min Score",
      "type": "number"
    },
    "scales": {
      "anyOf": [
        {
          "items": {
            "maximum": 4,
            "minimum": 0.25,
            "type": "number"
          },
          "maxItems": 5,
          "minItems": 1,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional template scale factors; defaults to [1.0].",
      "title": "Scales"
    },
    "rotations": {
      "anyOf": [
        {
          "items": {
            "maximum": 270,
            "minimum": 0,
            "multipleOf": 90,
            "type": "integer"
          },
          "maxItems": 4,
          "minItems": 1,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Counterclockwise template rotations in degrees, multiples of 90; defaults to [0].",
      "title": "Rotations"
    },
    "overlap": {
      "default": 0.3,
      "description": "Bounding-box intersection-over-union above which same-label hits merge or different labels are flagged.",
      "exclusiveMaximum": 1,
      "exclusiveMinimum": 0,
      "title": "Overlap",
      "type": "number"
    },
    "max_candidates": {
      "default": 500,
      "description": "Per-label and per-variant candidate cap; any cap hit marks results incomplete.",
      "maximum": 2000,
      "minimum": 1,
      "title": "Max Candidates",
      "type": "integer"
    },
    "offset": {
      "default": 0,
      "description": "Offset into sorted match list, for bounded text pagination.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 25,
      "description": "Maximum candidate records returned to the LLM per call.",
      "maximum": 35,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    },
    "output_csv": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional task CSV path for all candidate records, including ambiguous flags; overwrites existing file, not either input.",
      "title": "Output Csv"
    }
  },
  "required": [
    "path",
    "template_path",
    "templates"
  ],
  "title": "match_image_symbols_input",
  "type": "object"
}
```

## `aggregate_csv`

- 模块：`tools.data.tabular`
- 描述：Group CSV records by exact key fields, sum specified numeric columns with decimal arithmetic, and count records. Use to reconcile location counts, quantities or cost subtotals; no filtering or semantic deduplication is inferred.
- 返回：Source row count, group count, output columns and paginated rows; decimal sums are exact text. Optional full CSV.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "UTF-8 source CSV task path with a header.",
      "title": "Path",
      "type": "string"
    },
    "group_by": {
      "description": "Exact header names forming the composite grouping key.",
      "items": {
        "type": "string"
      },
      "maxItems": 12,
      "minItems": 1,
      "title": "Group By",
      "type": "array"
    },
    "sum_columns": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "maxItems": 12,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Numeric columns to sum, or omit for simple row counting. Blank/nonfinite values are rejected.",
      "title": "Sum Columns"
    },
    "count_column": {
      "default": "row_count",
      "description": "Name of the generated record-count column; must not conflict with output keys/sums.",
      "title": "Count Column",
      "type": "string"
    },
    "output_csv": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional distinct task CSV path for all grouped records, overwriting an existing file.",
      "title": "Output Csv"
    },
    "offset": {
      "default": 0,
      "description": "Offset into the sorted groups for text preview.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 20,
      "description": "Maximum number of groups in the preview.",
      "maximum": 40,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "path",
    "group_by"
  ],
  "title": "aggregate_csv_input",
  "type": "object"
}
```

## `write_csv_rows`

- 模块：`tools.data.tabular`
- 描述：Write a UTF-8 CSV deliverable with explicit columns and rows, preserving quoting and field order. Validates row width before writing; does not invent missing values.
- 返回：Destination path, number of rows and bytes written, or a validation error before writing.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Destination CSV path inside the task container; overwrites an existing file.",
      "title": "Path",
      "type": "string"
    },
    "columns": {
      "description": "Unique nonempty header names, in desired output order.",
      "items": {
        "type": "string"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Columns",
      "type": "array"
    },
    "rows": {
      "description": "Data rows in header order; null becomes an empty cell. Maximum 10000 rows and 5 MiB encoded output.",
      "items": {
        "items": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "integer"
            },
            {
              "type": "number"
            },
            {
              "type": "boolean"
            },
            {
              "type": "null"
            }
          ]
        },
        "type": "array"
      },
      "maxItems": 10000,
      "title": "Rows",
      "type": "array"
    }
  },
  "required": [
    "path",
    "columns",
    "rows"
  ],
  "title": "write_csv_rows_input",
  "type": "object"
}
```

## `locate_plan_points`

- 模块：`tools.cad_bim.plan_locations`
- 描述：Locate supplied points in reference polygons and grid intervals, and find nearest reference polylines by distance. Optional affine transform maps coordinates across sheets. Does not infer walls, grid coordinates, mounting, condition precedence or semantic device identity from drawings.
- 返回：Point count, paginated transformed coordinates, grid labels, region membership and nearest-line IDs/distances; optional full CSV. Internal grid boundaries belong to the higher-coordinate interval, outer maximum to the final interval.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "Affine": {
      "additionalProperties": false,
      "properties": {
        "x": {
          "default": [
            1,
            0,
            0
          ],
          "description": "Coefficients a,b,c of reference X = a*source X + b*source Y + c",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            }
          ],
          "title": "X",
          "type": "array"
        },
        "y": {
          "default": [
            0,
            1,
            0
          ],
          "description": "Coefficients d,e,f of reference Y = d*source X + e*source Y + f",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            }
          ],
          "title": "Y",
          "type": "array"
        }
      },
      "title": "Affine",
      "type": "object"
    },
    "GridAxis": {
      "additionalProperties": false,
      "properties": {
        "boundaries": {
          "description": "Strictly increasing grid boundary positions",
          "items": {
            "type": "number"
          },
          "maxItems": 501,
          "minItems": 2,
          "title": "Boundaries",
          "type": "array"
        },
        "labels": {
          "description": "Label of each interval between consecutive boundaries",
          "items": {
            "maxLength": 100,
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 500,
          "minItems": 1,
          "title": "Labels",
          "type": "array"
        }
      },
      "required": [
        "boundaries",
        "labels"
      ],
      "title": "GridAxis",
      "type": "object"
    },
    "PlanPoint": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique input location ID",
          "maxLength": 100,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "xy": {
          "description": "Point coordinates in the source drawing",
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "type": "number"
            },
            {
              "type": "number"
            }
          ],
          "title": "Xy",
          "type": "array"
        }
      },
      "required": [
        "id",
        "xy"
      ],
      "title": "PlanPoint",
      "type": "object"
    },
    "PointCSV": {
      "additionalProperties": false,
      "properties": {
        "path": {
          "description": "Task CSV file with source point coordinates",
          "title": "Path",
          "type": "string"
        },
        "x_column": {
          "default": "cx",
          "description": "X-coordinate column",
          "maxLength": 100,
          "minLength": 1,
          "title": "X Column",
          "type": "string"
        },
        "y_column": {
          "default": "cy",
          "description": "Y-coordinate column",
          "maxLength": 100,
          "minLength": 1,
          "title": "Y Column",
          "type": "string"
        },
        "id_column": {
          "anyOf": [
            {
              "maxLength": 100,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Unique ID column; if omitted use one-based data-row index",
          "title": "Id Column"
        }
      },
      "required": [
        "path"
      ],
      "title": "PointCSV",
      "type": "object"
    },
    "ReferenceLine": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique line identifier, e.g. a wall centerline",
          "maxLength": 100,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "vertices": {
          "description": "Polyline vertices in reference coordinates",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 2,
          "title": "Vertices",
          "type": "array"
        }
      },
      "required": [
        "id",
        "vertices"
      ],
      "title": "ReferenceLine",
      "type": "object"
    },
    "Region": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Region label, e.g. a room or area condition",
          "maxLength": 100,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "vertices": {
          "description": "Polygon exterior vertices in the reference coordinate system",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 500,
          "minItems": 3,
          "title": "Vertices",
          "type": "array"
        }
      },
      "required": [
        "id",
        "vertices"
      ],
      "title": "Region",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "points": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/PlanPoint"
          },
          "maxItems": 1000,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Explicit uniquely identified source coordinates; supply this or point_csv, not both.",
      "title": "Points"
    },
    "point_csv": {
      "anyOf": [
        {
          "$ref": "#/$defs/PointCSV"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Task CSV containing coordinates, e.g. reviewed symbol candidates from match_image_symbols. Every row is used, including any unreviewed candidates."
    },
    "regions": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Region"
          },
          "maxItems": 200,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Reference polygon labels and vertices; boundary counts as inside and all overlapping regions are reported.",
      "title": "Regions"
    },
    "lines": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/ReferenceLine"
          },
          "maxItems": 200,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Reference polyline IDs and vertices, e.g. wall centerlines; all distance ties are reported.",
      "title": "Lines"
    },
    "x_grid": {
      "anyOf": [
        {
          "$ref": "#/$defs/GridAxis"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional increasing X grid boundaries and interval labels, in reference units."
    },
    "y_grid": {
      "anyOf": [
        {
          "$ref": "#/$defs/GridAxis"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional increasing Y grid boundaries and interval labels, in reference units."
    },
    "transform": {
      "anyOf": [
        {
          "$ref": "#/$defs/Affine"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional affine transform from source to reference coordinates; defaults to identity."
    },
    "tie_tolerance": {
      "default": 1e-06,
      "description": "Absolute distance tolerance for nearest-line ties, in reference units.",
      "minimum": 0,
      "title": "Tie Tolerance",
      "type": "number"
    },
    "output_csv": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional distinct output task CSV with all location records; list fields encoded as JSON.",
      "title": "Output Csv"
    },
    "offset": {
      "default": 0,
      "description": "Offset into point results for preview.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 20,
      "description": "Maximum point records returned in the preview.",
      "maximum": 30,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "title": "locate_plan_points_input",
  "type": "object"
}
```

## `calculate_assembly_bom`

- 模块：`tools.engineering.bom`
- 描述：Calculate required parts per assembly type/condition, select each item's price band using its total REQUIRED quantity, and calculate purchased units with spare stock and whole-carton rounding. Separates attributed work cost from procurement value. Caller must determine compliant assemblies and price bands from actual documents; does not select or validate engineering assemblies.
- 返回：Required and purchased quantities, exact decimal unit/extended prices, basket total excluding spares/cartons and procurement value at the same required-quantity rates, optional BOM CSV and pagination offsets.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "AssemblyGroup": {
      "additionalProperties": false,
      "properties": {
        "type_mark": {
          "description": "Device or assembly type identifier",
          "maxLength": 100,
          "minLength": 1,
          "title": "Type Mark",
          "type": "string"
        },
        "condition": {
          "description": "Installation or configuration condition identifier",
          "maxLength": 100,
          "minLength": 1,
          "title": "Condition",
          "type": "string"
        },
        "count": {
          "description": "Number of devices of this type and condition",
          "maximum": 100000000,
          "minimum": 0,
          "title": "Count",
          "type": "integer"
        },
        "parts": {
          "description": "One caller-selected assembly, with unique part IDs and multiplicities",
          "items": {
            "$ref": "#/$defs/AssemblyPart"
          },
          "maxItems": 100,
          "minItems": 1,
          "title": "Parts",
          "type": "array"
        }
      },
      "required": [
        "type_mark",
        "condition",
        "count",
        "parts"
      ],
      "title": "AssemblyGroup",
      "type": "object"
    },
    "AssemblyPart": {
      "additionalProperties": false,
      "properties": {
        "item": {
          "description": "Catalogue item ID",
          "maxLength": 100,
          "minLength": 1,
          "title": "Item",
          "type": "string"
        },
        "multiplicity": {
          "description": "Number of units required per assembled device",
          "maximum": 100000000,
          "minimum": 1,
          "title": "Multiplicity",
          "type": "integer"
        }
      },
      "required": [
        "item",
        "multiplicity"
      ],
      "title": "AssemblyPart",
      "type": "object"
    },
    "CatalogItem": {
      "additionalProperties": false,
      "properties": {
        "item": {
          "description": "Unique catalogue item ID",
          "maxLength": 100,
          "minLength": 1,
          "title": "Item",
          "type": "string"
        },
        "description": {
          "description": "Item description",
          "maxLength": 300,
          "title": "Description",
          "type": "string"
        },
        "unit": {
          "description": "Unit of measure",
          "maxLength": 100,
          "minLength": 1,
          "title": "Unit",
          "type": "string"
        },
        "carton": {
          "description": "Purchase pack size in units",
          "maximum": 100000000,
          "minimum": 1,
          "title": "Carton",
          "type": "integer"
        },
        "bands": {
          "description": "Required-quantity price breaks, starting at 1",
          "items": {
            "$ref": "#/$defs/PriceBand"
          },
          "maxItems": 30,
          "minItems": 1,
          "title": "Bands",
          "type": "array"
        }
      },
      "required": [
        "item",
        "description",
        "unit",
        "carton",
        "bands"
      ],
      "title": "CatalogItem",
      "type": "object"
    },
    "PriceBand": {
      "additionalProperties": false,
      "properties": {
        "minimum": {
          "description": "Inclusive lower required-quantity threshold",
          "maximum": 100000000,
          "minimum": 1,
          "title": "Minimum",
          "type": "integer"
        },
        "unit_price": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,9}|(?=[\\d.]{1,16}0*$)\\d{0,9}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Unit rate for quantities from this threshold to the next; decimal string recommended",
          "title": "Unit Price"
        }
      },
      "required": [
        "minimum",
        "unit_price"
      ],
      "title": "PriceBand",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "groups": {
      "description": "Unique type/condition groups with device counts and explicitly selected part IDs and multiplicities.",
      "items": {
        "$ref": "#/$defs/AssemblyGroup"
      },
      "maxItems": 1000,
      "minItems": 1,
      "title": "Groups",
      "type": "array"
    },
    "catalog": {
      "description": "Catalogue items, units, carton sizes and price bands with inclusive minimum thresholds starting at 1.",
      "items": {
        "$ref": "#/$defs/CatalogItem"
      },
      "maxItems": 1000,
      "minItems": 1,
      "title": "Catalog",
      "type": "array"
    },
    "spare_percent": {
      "anyOf": [
        {
          "maximum": 1000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,4}|(?=[\\d.]{1,9}0*$)\\d{0,4}\\.\\d{0,4}0*$)",
          "type": "string"
        }
      ],
      "default": "0",
      "description": "Extra procurement percentage, e.g. \"5\" for five percent, not a fraction.",
      "title": "Spare Percent"
    },
    "purchase_mark": {
      "default": "(PURCHASE)",
      "description": "Reserved type mark identifying procurement rows.",
      "maxLength": 100,
      "minLength": 1,
      "title": "Purchase Mark",
      "type": "string"
    },
    "purchase_condition": {
      "default": "(STOCK)",
      "description": "Condition label for procurement rows.",
      "maxLength": 100,
      "minLength": 1,
      "title": "Purchase Condition",
      "type": "string"
    },
    "output_csv": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional destination CSV task path; writes every attribution and purchase row.",
      "title": "Output Csv"
    },
    "offset": {
      "default": 0,
      "description": "Offset into sorted item summaries and BOM row preview.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 20,
      "description": "Maximum records per preview list.",
      "maximum": 30,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "groups",
    "catalog"
  ],
  "title": "calculate_assembly_bom_input",
  "type": "object"
}
```

## `check_rectilinear_network_3d`

- 模块：`tools.cad_bim.routing3d`
- 描述：Check axis-aligned route segments against supplied solid/exclusion boxes, other segments, entry connectivity, parallel row coverage, equipment proximity and cross-service separation. Rectangular solids use exact world boxes; circular pipe boxes are conservative. Touching is not a volume clash; overlapping by more than clash tolerance on all three axes is a clash, including same-service segments. No implicit sprinkler or building-code rules: encode forbidden regions as obstacles. Connectivity is centreline contact, not IFC ports. Bounded to 600 segments and 600 obstacle boxes.
- 返回：Total length and components by service, entry distances, target coverage, point distances, violation count and first 40 violations. A pass applies only to supplied geometry and rules.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Box3D": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique box ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "low": {
          "description": "Minimum world X,Y,Z in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Low",
          "type": "array"
        },
        "high": {
          "description": "Maximum world X,Y,Z in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "High",
          "type": "array"
        }
      },
      "required": [
        "id",
        "low",
        "high"
      ],
      "title": "Box3D",
      "type": "object"
    },
    "Entry3D": {
      "additionalProperties": false,
      "properties": {
        "service": {
          "description": "Network/service name",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service",
          "type": "string"
        },
        "point": {
          "description": "Required entry point in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Point",
          "type": "array"
        }
      },
      "required": [
        "service",
        "point"
      ],
      "title": "Entry3D",
      "type": "object"
    },
    "Point3D": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique equipment/target ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "service": {
          "description": "Service required near point",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service",
          "type": "string"
        },
        "point": {
          "description": "Equipment target in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Point",
          "type": "array"
        },
        "max_distance_mm": {
          "description": "Maximum plan or 3-D distance to centreline",
          "maximum": 10000000.0,
          "minimum": 0,
          "title": "Max Distance Mm",
          "type": "number"
        },
        "plan_only": {
          "default": true,
          "description": "Ignore Z in distance check if true",
          "title": "Plan Only",
          "type": "boolean"
        }
      },
      "required": [
        "id",
        "service",
        "point",
        "max_distance_mm"
      ],
      "title": "Point3D",
      "type": "object"
    },
    "Row3D": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique row/linear target ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "service": {
          "description": "Service required along the target",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service",
          "type": "string"
        },
        "start": {
          "description": "Horizontal axis-aligned row start in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Start",
          "type": "array"
        },
        "end": {
          "description": "Horizontal row end in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "End",
          "type": "array"
        },
        "max_across_mm": {
          "description": "Maximum perpendicular plan distance from row to parallel service centreline",
          "maximum": 10000000.0,
          "minimum": 0,
          "title": "Max Across Mm",
          "type": "number"
        },
        "min_fraction": {
          "description": "Required fraction of row length covered",
          "maximum": 1,
          "minimum": 0,
          "title": "Min Fraction",
          "type": "number"
        }
      },
      "required": [
        "id",
        "service",
        "start",
        "end",
        "max_across_mm",
        "min_fraction"
      ],
      "title": "Row3D",
      "type": "object"
    },
    "Segment3D": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique segment ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "service": {
          "description": "Network/service name",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service",
          "type": "string"
        },
        "start": {
          "description": "Centreline start in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Start",
          "type": "array"
        },
        "end": {
          "description": "Centreline end in mm, axis-aligned",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "End",
          "type": "array"
        },
        "section_mm": {
          "description": "Full cross-section dimensions along the two remaining world axes in ascending X,Y,Z order; include insulation",
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "exclusiveMinimum": 0,
              "maximum": 10000000.0,
              "type": "number"
            },
            {
              "exclusiveMinimum": 0,
              "maximum": 10000000.0,
              "type": "number"
            }
          ],
          "title": "Section Mm",
          "type": "array"
        }
      },
      "required": [
        "id",
        "service",
        "start",
        "end",
        "section_mm"
      ],
      "title": "Segment3D",
      "type": "object"
    },
    "Separation3D": {
      "additionalProperties": false,
      "properties": {
        "service_a": {
          "description": "First service",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service A",
          "type": "string"
        },
        "service_b": {
          "description": "Second, different service",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service B",
          "type": "string"
        },
        "min_gap_mm": {
          "description": "Required edge-to-edge gap on at least one world axis",
          "maximum": 10000000.0,
          "minimum": 0,
          "title": "Min Gap Mm",
          "type": "number"
        }
      },
      "required": [
        "service_a",
        "service_b",
        "min_gap_mm"
      ],
      "title": "Separation3D",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "segments": {
      "description": "All candidate service segments with full world-axis cross sections (include insulation).",
      "items": {
        "$ref": "#/$defs/Segment3D"
      },
      "maxItems": 600,
      "minItems": 1,
      "title": "Segments",
      "type": "array"
    },
    "obstacles": {
      "description": "Physical or service-specific forbidden boxes. For service-specific exclusions call separately with that service only.",
      "items": {
        "$ref": "#/$defs/Box3D"
      },
      "maxItems": 600,
      "title": "Obstacles",
      "type": "array"
    },
    "entries": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Entry3D"
          },
          "maxItems": 40,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Required service entry points, one per service if checking entry reachability.",
      "title": "Entries"
    },
    "rows": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Row3D"
          },
          "maxItems": 120,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Horizontal linear service targets, checked by union of parallel projected coverage intervals.",
      "title": "Rows"
    },
    "points": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Point3D"
          },
          "maxItems": 120,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Required equipment proximity targets; use plan_only if elevation is irrelevant.",
      "title": "Points"
    },
    "separations": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Separation3D"
          },
          "maxItems": 20,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional service-pair minimum edge gap on at least one axis.",
      "title": "Separations"
    },
    "clash_tolerance_mm": {
      "default": 0,
      "description": "Overlap tolerance on each axis; zero flags any positive volumetric overlap.",
      "maximum": 10000000.0,
      "minimum": 0,
      "title": "Clash Tolerance Mm",
      "type": "number"
    },
    "join_tolerance_mm": {
      "default": 0.001,
      "description": "Maximum Euclidean centreline gap counted as network contact.",
      "maximum": 10000000.0,
      "minimum": 0,
      "title": "Join Tolerance Mm",
      "type": "number"
    }
  },
  "required": [
    "segments",
    "obstacles"
  ],
  "title": "check_rectilinear_network_3d_input",
  "type": "object"
}
```

## `route_rectilinear_3d`

- 模块：`tools.cad_bim.routing3d`
- 描述：Find a bounded shortest axis-aligned centreline on caller-selected nonuniform X/Y/Z levels in millimetres. A* uses sparse state, not a dense voxel model. Each edge uses a bounded per-coordinate obstacle index before exact box intersection; touching is blocked. Use conservative half extents including insulation and clearance on all axes. Only supplied levels plus endpoints are searched; no solution on this lattice does not prove physical infeasibility. Route one branch at a time.
- 返回：Status found, no_path or budget_exhausted; merged centreline vertices, length in mm, graph size and work counters (index comparisons separately from exact box tests). No partial path is presented as a valid route.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Box3D": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique box ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "low": {
          "description": "Minimum world X,Y,Z in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Low",
          "type": "array"
        },
        "high": {
          "description": "Maximum world X,Y,Z in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "High",
          "type": "array"
        }
      },
      "required": [
        "id",
        "low",
        "high"
      ],
      "title": "Box3D",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "start": {
      "description": "Exact world start X,Y,Z in mm.",
      "maxItems": 3,
      "minItems": 3,
      "prefixItems": [
        {
          "maximum": 100000000.0,
          "minimum": -100000000.0,
          "type": "number"
        },
        {
          "maximum": 100000000.0,
          "minimum": -100000000.0,
          "type": "number"
        },
        {
          "maximum": 100000000.0,
          "minimum": -100000000.0,
          "type": "number"
        }
      ],
      "title": "Start",
      "type": "array"
    },
    "end": {
      "description": "Exact world end X,Y,Z in mm; must differ from start.",
      "maxItems": 3,
      "minItems": 3,
      "prefixItems": [
        {
          "maximum": 100000000.0,
          "minimum": -100000000.0,
          "type": "number"
        },
        {
          "maximum": 100000000.0,
          "minimum": -100000000.0,
          "type": "number"
        },
        {
          "maximum": 100000000.0,
          "minimum": -100000000.0,
          "type": "number"
        }
      ],
      "title": "End",
      "type": "array"
    },
    "x_levels_mm": {
      "description": "Candidate X coordinates including corridor edges and detours; endpoints automatically inserted.",
      "items": {
        "maximum": 100000000.0,
        "minimum": -100000000.0,
        "type": "number"
      },
      "maxItems": 120,
      "minItems": 1,
      "title": "X Levels Mm",
      "type": "array"
    },
    "y_levels_mm": {
      "description": "Candidate Y coordinates in mm.",
      "items": {
        "maximum": 100000000.0,
        "minimum": -100000000.0,
        "type": "number"
      },
      "maxItems": 120,
      "minItems": 1,
      "title": "Y Levels Mm",
      "type": "array"
    },
    "z_levels_mm": {
      "description": "Candidate elevations in mm; use only permitted tiers. Forbid transitions through prohibited zones with obstacles.",
      "items": {
        "maximum": 100000000.0,
        "minimum": -100000000.0,
        "type": "number"
      },
      "maxItems": 120,
      "minItems": 1,
      "title": "Z Levels Mm",
      "type": "array"
    },
    "obstacles": {
      "description": "Closed axis-aligned exclusion boxes; include structures, other services and rule-specific forbidden space as appropriate.",
      "items": {
        "$ref": "#/$defs/Box3D"
      },
      "maxItems": 600,
      "title": "Obstacles",
      "type": "array"
    },
    "half_extent_mm": {
      "default": [
        0,
        0,
        0
      ],
      "description": "Conservative per-world-axis half extent plus clearance for this route; inflated even at segment ends.",
      "maxItems": 3,
      "minItems": 3,
      "prefixItems": [
        {
          "maximum": 10000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "maximum": 10000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "maximum": 10000000.0,
          "minimum": 0,
          "type": "number"
        }
      ],
      "title": "Half Extent Mm",
      "type": "array"
    },
    "max_expansions": {
      "default": 12000,
      "description": "Hard cap on expanded graph vertices.",
      "maximum": 25000,
      "minimum": 1,
      "title": "Max Expansions",
      "type": "integer"
    },
    "max_box_tests": {
      "default": 600000,
      "description": "Hard cap on obstacle intersection tests.",
      "maximum": 2000000,
      "minimum": 1,
      "title": "Max Box Tests",
      "type": "integer"
    }
  },
  "required": [
    "start",
    "end",
    "x_levels_mm",
    "y_levels_mm",
    "z_levels_mm",
    "obstacles"
  ],
  "title": "route_rectilinear_3d_input",
  "type": "object"
}
```

## `write_ifc_extrusion_script`

- 模块：`tools.cad_bim.ifc_script`
- 描述：Write a standalone Python IFC4 authoring script into the task container. Embeds only caller-supplied literal data and builds one project/site/building/storey with rectangular or circular extruded IfcElement solids, explicit IFC classes, profile orientation and scalar property sets. Project length units are mm; no SI-matrix conversion is needed. Runtime imports only stdlib and task-provided IfcOpenShell and performs EXPRESS validation before writing IFC to argv[1] or default_output. This is a generic solid model scaffold, not automatic task reconstruction, clash validation, ports, material layers, hollow pipes, or a guarantee of task-specific class/pset contract. Use task Bash to run and verify it.
- 返回：Script path, bytes written and element count. The script is syntax-checked but not executed by this tool.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "ExtrudedElement": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Stable unique element ID and IFC tag",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "ifc_class": {
          "description": "Concrete IFC4 subtype of IfcElement, e.g. IfcFurniture or IfcPipeSegment",
          "pattern": "^Ifc[A-Za-z0-9]{1,60}$",
          "title": "Ifc Class",
          "type": "string"
        },
        "name": {
          "description": "IFC element Name",
          "maxLength": 300,
          "title": "Name",
          "type": "string"
        },
        "object_type": {
          "anyOf": [
            {
              "maxLength": 300,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "IFC ObjectType, required for USERDEFINED where applicable",
          "title": "Object Type"
        },
        "predefined_type": {
          "anyOf": [
            {
              "pattern": "^[A-Z][A-Z0-9_]{0,59}$",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Caller-selected valid enumeration of concrete IFC class; omit where not applicable",
          "title": "Predefined Type"
        },
        "base_center_mm": {
          "description": "World centre of the starting profile in mm; rotation is about this centre",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Base Center Mm",
          "type": "array"
        },
        "axis": {
          "default": "+Z",
          "description": "Extrusion axis in world coordinates",
          "enum": [
            "+X",
            "-X",
            "+Y",
            "-Y",
            "+Z",
            "-Z"
          ],
          "title": "Axis",
          "type": "string"
        },
        "depth_mm": {
          "description": "Extrusion length in mm",
          "exclusiveMinimum": 0,
          "maximum": 10000000.0,
          "title": "Depth Mm",
          "type": "number"
        },
        "rectangle_mm": {
          "anyOf": [
            {
              "maxItems": 2,
              "minItems": 2,
              "prefixItems": [
                {
                  "exclusiveMinimum": 0,
                  "maximum": 10000000.0,
                  "type": "number"
                },
                {
                  "exclusiveMinimum": 0,
                  "maximum": 10000000.0,
                  "type": "number"
                }
              ],
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Full dimensions of local 2-D rectangular profile; first axis is RefDirection, second is perpendicular",
          "title": "Rectangle Mm"
        },
        "radius_mm": {
          "anyOf": [
            {
              "exclusiveMinimum": 0,
              "maximum": 10000000.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Solid circular profile radius in mm, include insulation if modelling insulated outer envelope",
          "title": "Radius Mm"
        },
        "rotation_deg": {
          "default": 0,
          "description": "Profile rotation around extrusion axis in degrees, right-handed; for +Z rotates about footprint centre",
          "maximum": 100000000.0,
          "minimum": -100000000.0,
          "title": "Rotation Deg",
          "type": "number"
        },
        "property_sets": {
          "additionalProperties": {
            "additionalProperties": {
              "anyOf": [
                {
                  "type": "boolean"
                },
                {
                  "type": "integer"
                },
                {
                  "type": "number"
                },
                {
                  "maxLength": 300,
                  "type": "string"
                }
              ]
            },
            "propertyNames": {
              "maxLength": 80,
              "minLength": 1
            },
            "type": "object"
          },
          "description": "Explicit named property sets and scalar values; booleans, integers, reals and text are typed in IFC",
          "propertyNames": {
            "maxLength": 80,
            "minLength": 1
          },
          "title": "Property Sets",
          "type": "object"
        }
      },
      "required": [
        "id",
        "ifc_class",
        "name",
        "base_center_mm",
        "depth_mm"
      ],
      "title": "ExtrudedElement",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task path of generated .py script, overwritten if present.",
      "title": "Path",
      "type": "string"
    },
    "project": {
      "description": "Project name.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Project",
      "type": "string"
    },
    "elements": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/ExtrudedElement"
          },
          "maxItems": 1500,
          "minItems": 1,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Inline element specifications, up to 1500; each exactly one profile. Mutually exclusive with elements_json_path.",
      "title": "Elements"
    },
    "elements_json_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Task-side UTF-8 JSON file containing the same list of element specifications, up to 2 MB. Allows incremental preparation with Bash without repeating large arrays in model context.",
      "title": "Elements Json Path"
    },
    "site": {
      "default": "Site",
      "description": "Site name.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Site",
      "type": "string"
    },
    "building": {
      "default": "Building",
      "description": "Building name.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Building",
      "type": "string"
    },
    "storey": {
      "default": "Storey",
      "description": "Single storey name.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Storey",
      "type": "string"
    },
    "storey_elevation_mm": {
      "default": 0,
      "description": "Storey world elevation in mm; element base centres remain absolute world coordinates.",
      "maximum": 100000000.0,
      "minimum": -100000000.0,
      "title": "Storey Elevation Mm",
      "type": "number"
    },
    "default_output": {
      "default": "output/model.ifc",
      "description": "IFC output path used by script if no CLI argument supplied.",
      "title": "Default Output",
      "type": "string"
    }
  },
  "required": [
    "path",
    "project"
  ],
  "title": "write_ifc_extrusion_script_input",
  "type": "object"
}
```

## `rank_equipment_offsets`

- 模块：`tools.cad_bim.layout_offsets`
- 描述：Rank explicitly allowed XY translations of an entire group of equipment boxes. Preserve relative positions, dimensions and Z. Reject overlapping solids and boxes outside optional rectangular bounds. Rank feasible candidates by off-grid anchor count, summed grid deviation, translation distance, then XY coordinates; grid alignment is a soft preference, never overrides a clash. The anchor is each box's lower XY corner. Caller must derive valid candidate offsets and forbidden areas from drawings; this does not reposition individual bays, infer facing or modify a model. No proof of feasibility beyond tested offsets.
- 返回：Status ranked, no_feasible_offset or budget_exhausted, best tested feasible offset, first 10 ranked feasible candidates, rejection summary and work counter. A budget-exhausted result is not a complete ranking.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Box3D": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique box ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "low": {
          "description": "Minimum world X,Y,Z in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Low",
          "type": "array"
        },
        "high": {
          "description": "Maximum world X,Y,Z in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "High",
          "type": "array"
        }
      },
      "required": [
        "id",
        "low",
        "high"
      ],
      "title": "Box3D",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "moving": {
      "description": "Equipment boxes to translate together, world coordinates in mm.",
      "items": {
        "$ref": "#/$defs/Box3D"
      },
      "maxItems": 150,
      "minItems": 1,
      "title": "Moving",
      "type": "array"
    },
    "fixed": {
      "description": "Stationary obstacles, including forbidden regions if appropriate, in mm.",
      "items": {
        "$ref": "#/$defs/Box3D"
      },
      "maxItems": 300,
      "title": "Fixed",
      "type": "array"
    },
    "candidate_offsets_mm": {
      "description": "Explicit permitted horizontal translations, including zero if permitted.",
      "items": {
        "maxItems": 2,
        "minItems": 2,
        "prefixItems": [
          {
            "maximum": 100000000.0,
            "minimum": -100000000.0,
            "type": "number"
          },
          {
            "maximum": 100000000.0,
            "minimum": -100000000.0,
            "type": "number"
          }
        ],
        "type": "array"
      },
      "maxItems": 81,
      "minItems": 1,
      "title": "Candidate Offsets Mm",
      "type": "array"
    },
    "grid_origin_mm": {
      "description": "World XY origin of the reference grid in mm.",
      "maxItems": 2,
      "minItems": 2,
      "prefixItems": [
        {
          "maximum": 100000000.0,
          "minimum": -100000000.0,
          "type": "number"
        },
        {
          "maximum": 100000000.0,
          "minimum": -100000000.0,
          "type": "number"
        }
      ],
      "title": "Grid Origin Mm",
      "type": "array"
    },
    "grid_pitch_mm": {
      "description": "Positive grid spacing in X and Y in mm.",
      "maxItems": 2,
      "minItems": 2,
      "prefixItems": [
        {
          "exclusiveMinimum": 0,
          "maximum": 10000000.0,
          "type": "number"
        },
        {
          "exclusiveMinimum": 0,
          "maximum": 10000000.0,
          "type": "number"
        }
      ],
      "title": "Grid Pitch Mm",
      "type": "array"
    },
    "grid_tolerance_mm": {
      "default": 0.01,
      "description": "Maximum per-axis deviation counted as aligned.",
      "maximum": 10000000.0,
      "minimum": 0,
      "title": "Grid Tolerance Mm",
      "type": "number"
    },
    "clash_tolerance_mm": {
      "default": 0,
      "description": "Positive overlap must exceed this on all axes to count as a clash.",
      "maximum": 10000000.0,
      "minimum": 0,
      "title": "Clash Tolerance Mm",
      "type": "number"
    },
    "bounds": {
      "anyOf": [
        {
          "$ref": "#/$defs/Box3D"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional enclosing rectangular solid; all moved boxes must remain inside. Use fixed exclusions for nonrectangular areas."
    },
    "max_box_tests": {
      "default": 250000,
      "description": "Cap on exact overlap tests including internal group checks.",
      "maximum": 1000000,
      "minimum": 1,
      "title": "Max Box Tests",
      "type": "integer"
    }
  },
  "required": [
    "moving",
    "fixed",
    "candidate_offsets_mm",
    "grid_origin_mm",
    "grid_pitch_mm"
  ],
  "title": "rank_equipment_offsets_input",
  "type": "object"
}
```

## `check_mep_clearances`

- 模块：`tools.cad_bim.mep_diagnostics`
- 描述：Report sprinkler-to-service and equipment-to-service vertical clearance, pairwise service separation and centreline length split by elevation. Uses conservative world-axis solid boxes including caller-specified insulation. Sprinkler checks consider segments at or below the deflector within its square plan neighborhood; equipment checks consider segments extending above its top within the expanded footprint. Negative clearance means crossing the reference elevation. Service pair clearance is the maximum edge gap across X/Y/Z for each pair (separation on at least one axis), then the minimum across pairs. Length is split at finished floor and floor plus clear height, including vertical segments; does not certify headroom or all fire-code rules. Optional task-side JSON stores full target details without consuming model context.
- 返回：Rule violation count, first 12 violations, per-service elevation length totals, per-pair separation summaries and first 8 target rows of each type; optional full JSON report path. Null clearance means no applicable segment, not a verified code pass.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "Box3D": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique box ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "low": {
          "description": "Minimum world X,Y,Z in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Low",
          "type": "array"
        },
        "high": {
          "description": "Maximum world X,Y,Z in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "High",
          "type": "array"
        }
      },
      "required": [
        "id",
        "low",
        "high"
      ],
      "title": "Box3D",
      "type": "object"
    },
    "EquipmentClearance": {
      "additionalProperties": false,
      "properties": {
        "box": {
          "$ref": "#/$defs/Box3D",
          "description": "Equipment world solid box, top face is vertical reference"
        },
        "service": {
          "description": "Service restricted in space above this equipment",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service",
          "type": "string"
        },
        "min_vertical_mm": {
          "description": "Required vertical gap above top face",
          "maximum": 10000000.0,
          "minimum": 0,
          "title": "Min Vertical Mm",
          "type": "number"
        },
        "plan_margin_mm": {
          "default": 0,
          "description": "Expand equipment footprint by this amount on each side",
          "maximum": 10000000.0,
          "minimum": 0,
          "title": "Plan Margin Mm",
          "type": "number"
        }
      },
      "required": [
        "box",
        "service",
        "min_vertical_mm"
      ],
      "title": "EquipmentClearance",
      "type": "object"
    },
    "Segment3D": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique segment ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "service": {
          "description": "Network/service name",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service",
          "type": "string"
        },
        "start": {
          "description": "Centreline start in mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Start",
          "type": "array"
        },
        "end": {
          "description": "Centreline end in mm, axis-aligned",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "End",
          "type": "array"
        },
        "section_mm": {
          "description": "Full cross-section dimensions along the two remaining world axes in ascending X,Y,Z order; include insulation",
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "exclusiveMinimum": 0,
              "maximum": 10000000.0,
              "type": "number"
            },
            {
              "exclusiveMinimum": 0,
              "maximum": 10000000.0,
              "type": "number"
            }
          ],
          "title": "Section Mm",
          "type": "array"
        }
      },
      "required": [
        "id",
        "service",
        "start",
        "end",
        "section_mm"
      ],
      "title": "Segment3D",
      "type": "object"
    },
    "Separation3D": {
      "additionalProperties": false,
      "properties": {
        "service_a": {
          "description": "First service",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service A",
          "type": "string"
        },
        "service_b": {
          "description": "Second, different service",
          "maxLength": 80,
          "minLength": 1,
          "title": "Service B",
          "type": "string"
        },
        "min_gap_mm": {
          "description": "Required edge-to-edge gap on at least one world axis",
          "maximum": 10000000.0,
          "minimum": 0,
          "title": "Min Gap Mm",
          "type": "number"
        }
      },
      "required": [
        "service_a",
        "service_b",
        "min_gap_mm"
      ],
      "title": "Separation3D",
      "type": "object"
    },
    "SprinklerClearance": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique deflector ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "deflector_mm": {
          "description": "Deflector X,Y,Z in world mm",
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            },
            {
              "maximum": 100000000.0,
              "minimum": -100000000.0,
              "type": "number"
            }
          ],
          "title": "Deflector Mm",
          "type": "array"
        },
        "min_vertical_mm": {
          "description": "Caller-specified minimum clearance below deflector",
          "maximum": 10000000.0,
          "minimum": 0,
          "title": "Min Vertical Mm",
          "type": "number"
        },
        "plan_margin_mm": {
          "default": 0,
          "description": "Square plan neighborhood half-width about deflector; zero checks its exact vertical projection",
          "maximum": 10000000.0,
          "minimum": 0,
          "title": "Plan Margin Mm",
          "type": "number"
        }
      },
      "required": [
        "id",
        "deflector_mm",
        "min_vertical_mm"
      ],
      "title": "SprinklerClearance",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "segments": {
      "description": "Axis-aligned service segments; cross sections include insulation, all in mm.",
      "items": {
        "$ref": "#/$defs/Segment3D"
      },
      "maxItems": 600,
      "minItems": 1,
      "title": "Segments",
      "type": "array"
    },
    "finished_floor_mm": {
      "description": "World Z of finished floor in mm.",
      "maximum": 100000000.0,
      "minimum": -100000000.0,
      "title": "Finished Floor Mm",
      "type": "number"
    },
    "clear_height_mm": {
      "description": "Positive band height above finished floor in mm.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Clear Height Mm",
      "type": "number"
    },
    "sprinklers": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/SprinklerClearance"
          },
          "maxItems": 200,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Deflector points, plan margins and required vertical gaps; checked against every supplied service.",
      "title": "Sprinklers"
    },
    "equipment_zones": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/EquipmentClearance"
          },
          "maxItems": 100,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Equipment boxes, restricted service names, plan margins and required gaps above each top face.",
      "title": "Equipment Zones"
    },
    "separations": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/Separation3D"
          },
          "maxItems": 20,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Minimum required best-axis edge gaps between distinct service pairs.",
      "title": "Separations"
    },
    "detail_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional task-side .json path for full sprinkler/equipment rows and summaries; overwrites existing file.",
      "title": "Detail Path"
    }
  },
  "required": [
    "segments",
    "finished_floor_mm",
    "clear_height_mm"
  ],
  "title": "check_mep_clearances_input",
  "type": "object"
}
```

## `read_spec_guide`

- 模块：`tools.document.specifications`
- 描述：Read SpecsIntact SEC XML into numbered editable blocks. Designer notes, agency choices and unresolved brackets remain visible for explicit review. Both unit systems are retained. Tables are flattened to text; complex list numbering needs review.
- 返回：Source SHA-256, source block count, ordered blocks and continuation. Use block IDs and SHA-256 with write_spec_docx.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "SEC source file in the task container.",
      "title": "Path",
      "type": "string"
    },
    "start_block": {
      "default": 1,
      "description": "First stable source block ID, starting at 1.",
      "minimum": 1,
      "title": "Start Block",
      "type": "integer"
    },
    "block_count": {
      "default": 30,
      "description": "Maximum blocks in this response.",
      "maximum": 100,
      "minimum": 1,
      "title": "Block Count",
      "type": "integer"
    },
    "max_chars_per_block": {
      "default": 2500,
      "description": "Maximum characters of text per block.",
      "maximum": 8000,
      "minimum": 100,
      "title": "Max Chars Per Block",
      "type": "integer"
    },
    "text_offset": {
      "default": 0,
      "description": "Character offset into the first matching block for reading long blocks; use the returned next_text_offset with the same filters.",
      "minimum": 0,
      "title": "Text Offset",
      "type": "integer"
    },
    "kinds": {
      "default": [],
      "description": "Restrict to these block kinds, for example article to see a table of contents; empty means all.",
      "items": {
        "enum": [
          "header",
          "part",
          "article",
          "paragraph",
          "reference",
          "list_item",
          "table",
          "designer_note",
          "choice_marker",
          "end"
        ],
        "type": "string"
      },
      "maxItems": 10,
      "title": "Kinds",
      "type": "array"
    },
    "section_prefix": {
      "default": "",
      "description": "Restrict to a section number and descendants, e.g. 2.4, or empty for all.",
      "maxLength": 50,
      "title": "Section Prefix",
      "type": "string"
    },
    "query": {
      "default": "",
      "description": "Case-insensitive literal substring to match against full block text, or empty for all.",
      "maxLength": 200,
      "title": "Query",
      "type": "string"
    },
    "only_choices": {
      "default": false,
      "description": "Return choice markers and text with brackets or underscore placeholders only.",
      "title": "Only Choices",
      "type": "boolean"
    }
  },
  "required": [
    "path"
  ],
  "title": "read_spec_guide_input",
  "type": "object"
}
```

## `write_spec_docx`

- 模块：`tools.document.specifications`
- 描述：Create a project specification DOCX by preserving unedited guide paragraphs and applying explicit range edits to the original SEC guide. Designer notes are excluded. Does not automatically resolve engineering alternatives or renumber after deletions; review literal headings, lists, tables and citations before delivery.
- 返回：Output path, size, paragraph count and unresolved choice diagnostics; a rejected final write leaves the destination untouched.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "SpecEdit": {
      "additionalProperties": false,
      "properties": {
        "start_block": {
          "description": "First original block ID to replace, inclusive",
          "minimum": 1,
          "title": "Start Block",
          "type": "integer"
        },
        "end_block": {
          "description": "Last original block ID to replace, inclusive",
          "minimum": 1,
          "title": "End Block",
          "type": "integer"
        },
        "paragraphs": {
          "description": "Replacement literal paragraphs; empty list deletes the range. Include numbering explicitly.",
          "items": {
            "maxLength": 16000,
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 300,
          "title": "Paragraphs",
          "type": "array"
        }
      },
      "required": [
        "start_block",
        "end_block",
        "paragraphs"
      ],
      "title": "SpecEdit",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "source_path": {
      "description": "Original SEC guide path in the task container.",
      "title": "Source Path",
      "type": "string"
    },
    "path": {
      "description": "Destination DOCX path; must differ from the source and parent must exist.",
      "title": "Path",
      "type": "string"
    },
    "source_sha256": {
      "description": "SHA-256 returned by read_spec_guide; prevents editing a different revision.",
      "title": "Source Sha256",
      "type": "string"
    },
    "edits": {
      "description": "Nonoverlapping original block ranges and replacement paragraphs; an empty list preserves all body blocks. For iterative edits, supply the cumulative edits against the original source.",
      "items": {
        "$ref": "#/$defs/SpecEdit"
      },
      "maxItems": 500,
      "title": "Edits",
      "type": "array"
    },
    "allow_unresolved": {
      "default": false,
      "description": "Permit unresolved bracket choices and placeholders for a draft only; default rejects them without writing.",
      "title": "Allow Unresolved",
      "type": "boolean"
    },
    "edits_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional task JSON file containing the cumulative edit array in the same format as edits; if set, edits must be empty. Allows reuse of a saved edit plan without resending it.",
      "title": "Edits Path"
    }
  },
  "required": [
    "source_path",
    "path",
    "source_sha256",
    "edits"
  ],
  "title": "write_spec_docx_input",
  "type": "object"
}
```

## `write_xlsx_table`

- 模块：`tools.document.workbook_writer`
- 描述：Create a new XLSX or add, append or replace a named table sheet in an existing simple data workbook. Header is row 1; numeric values stay numeric and strings are literal, never formulas. Other worksheets are retained by openpyxl, but complex Excel objects and cached formula values may not survive a round trip.
- 返回：Destination, bytes written, sheet names and resulting data row count. Errors during input validation do not write output.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Destination XLSX in the task container; parent must exist.",
      "title": "Path",
      "type": "string"
    },
    "sheet": {
      "description": "Target worksheet name, case-insensitive unique, 1 to 31 characters.",
      "maxLength": 31,
      "minLength": 1,
      "title": "Sheet",
      "type": "string"
    },
    "columns": {
      "description": "Ordered, unique header strings.",
      "items": {
        "maxLength": 200,
        "minLength": 1,
        "type": "string"
      },
      "maxItems": 50,
      "minItems": 1,
      "title": "Columns",
      "type": "array"
    },
    "rows": {
      "description": "Rectangular data rows matching columns; use numbers for numeric results and null for blanks. No formulas are evaluated or created.",
      "items": {
        "items": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "integer"
            },
            {
              "type": "number"
            },
            {
              "type": "boolean"
            },
            {
              "type": "null"
            }
          ]
        },
        "type": "array"
      },
      "maxItems": 2000,
      "title": "Rows",
      "type": "array"
    },
    "mode": {
      "default": "new",
      "description": "new requires no base and creates a new workbook; append requires base and appends to matching headers or creates missing sheet; replace requires base and replaces the named sheet or creates it.",
      "enum": [
        "new",
        "append",
        "replace"
      ],
      "title": "Mode",
      "type": "string"
    },
    "base_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Existing XLSX for append or replace, may equal destination; omitted for new.",
      "title": "Base Path"
    }
  },
  "required": [
    "path",
    "sheet",
    "columns",
    "rows"
  ],
  "title": "write_xlsx_table_input",
  "type": "object"
}
```

## `query_ifc_entities`

- 模块：`tools.cad_bim.ifc_query`
- 描述：Inspect text IFC STEP records by entity type or ID without IfcOpenShell. Handles multiline simple records and quoted semicolons. Useful for following placements, quantities, property sets and unit references; does not interpret their meaning or validate IFC schema.
- 返回：Schema header, type counts, matching count, raw records, referenced IDs and next_after_id cursor.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "IFC file inside task container, at most 8 MiB.",
      "title": "Path",
      "type": "string"
    },
    "entity_types": {
      "default": [],
      "description": "Exact IFC entity names such as IFCSPACE; empty means all types.",
      "items": {
        "type": "string"
      },
      "maxItems": 30,
      "title": "Entity Types",
      "type": "array"
    },
    "entity_ids": {
      "default": [],
      "description": "Numeric STEP IDs without #; empty means all IDs. When both filters are set their intersection is returned.",
      "items": {
        "minimum": 1,
        "type": "integer"
      },
      "maxItems": 100,
      "title": "Entity Ids",
      "type": "array"
    },
    "after_id": {
      "default": 0,
      "description": "Return matching entities with IDs greater than this cursor.",
      "minimum": 0,
      "title": "After Id",
      "type": "integer"
    },
    "max_entities": {
      "default": 15,
      "description": "Maximum entities per call.",
      "maximum": 50,
      "minimum": 1,
      "title": "Max Entities",
      "type": "integer"
    },
    "max_chars": {
      "default": 1200,
      "description": "Maximum raw argument characters per entity; longer records are flagged, use task-side text tools for full contents.",
      "maximum": 4000,
      "minimum": 100,
      "title": "Max Chars",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "query_ifc_entities_input",
  "type": "object"
}
```

## `calculate_room_photometry`

- 模块：`tools.engineering.photometry`
- 描述：Compute maintained illuminance of a rectangular room with one luminaire type, using downward Type C LM-63 candela tables (TILT=NONE, rotational, quadrant, bilateral or full-circle horizontal data). Uses bilinear interpolation, cosine inverse-square direct illuminance and a simplified uniform interreflection model from area-weighted reflectance and unused luminous flux. Not a full radiosity or obstruction model.
- 返回：Grid dimensions, integrated emitted lumens, maintained average and minimum footcandles, average/minimum uniformity, total power and lighting power density W/ft². No compliance judgement.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "LuminairePosition": {
      "properties": {
        "x_ft": {
          "description": "X coordinate relative to room origin, feet",
          "title": "X Ft",
          "type": "number"
        },
        "y_ft": {
          "description": "Y coordinate relative to room origin, feet",
          "title": "Y Ft",
          "type": "number"
        },
        "mounting_height_ft": {
          "description": "Height above finished floor, feet",
          "exclusiveMinimum": 0,
          "title": "Mounting Height Ft",
          "type": "number"
        },
        "rotation_deg": {
          "default": 0,
          "description": "Counterclockwise rotation of horizontal zero-degree plane from +X axis",
          "title": "Rotation Deg",
          "type": "number"
        }
      },
      "required": [
        "x_ft",
        "y_ft",
        "mounting_height_ft"
      ],
      "title": "LuminairePosition",
      "type": "object"
    },
    "RoomReflectance": {
      "properties": {
        "floor": {
          "description": "Floor reflectance fraction",
          "exclusiveMaximum": 1,
          "minimum": 0,
          "title": "Floor",
          "type": "number"
        },
        "wall": {
          "description": "Wall reflectance fraction",
          "exclusiveMaximum": 1,
          "minimum": 0,
          "title": "Wall",
          "type": "number"
        },
        "ceiling": {
          "description": "Ceiling reflectance fraction",
          "exclusiveMaximum": 1,
          "minimum": 0,
          "title": "Ceiling",
          "type": "number"
        }
      },
      "required": [
        "floor",
        "wall",
        "ceiling"
      ],
      "title": "RoomReflectance",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "ies_path": {
      "description": "LM-63 .ies file in task container.",
      "title": "Ies Path",
      "type": "string"
    },
    "width_ft": {
      "description": "Room X extent in feet.",
      "exclusiveMinimum": 0,
      "maximum": 1000,
      "title": "Width Ft",
      "type": "number"
    },
    "depth_ft": {
      "description": "Room Y extent in feet.",
      "exclusiveMinimum": 0,
      "maximum": 1000,
      "title": "Depth Ft",
      "type": "number"
    },
    "ceiling_height_ft": {
      "description": "Ceiling height above floor in feet.",
      "exclusiveMinimum": 0,
      "maximum": 1000,
      "title": "Ceiling Height Ft",
      "type": "number"
    },
    "workplane_height_ft": {
      "description": "Horizontal work plane height above floor in feet.",
      "maximum": 1000,
      "minimum": 0,
      "title": "Workplane Height Ft",
      "type": "number"
    },
    "fixtures": {
      "description": "Luminaire coordinates in feet relative to room origin, mounting height above floor, and optional orientation; all use this IES type.",
      "items": {
        "$ref": "#/$defs/LuminairePosition"
      },
      "maxItems": 500,
      "minItems": 1,
      "title": "Fixtures",
      "type": "array"
    },
    "reflectance": {
      "$ref": "#/$defs/RoomReflectance",
      "description": "Floor, wall and ceiling reflectance fractions from governing input data."
    },
    "light_loss_factor": {
      "description": "Maintained illuminance multiplier from design basis.",
      "exclusiveMinimum": 0,
      "maximum": 1,
      "title": "Light Loss Factor",
      "type": "number"
    },
    "input_watts": {
      "description": "Scheduled input power per luminaire, W, not inferred from rated lamp lumens.",
      "maximum": 100000,
      "minimum": 0,
      "title": "Input Watts",
      "type": "number"
    },
    "grid_spacing_ft": {
      "description": "Horizontal grid spacing in feet; supply governing spacing.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Grid Spacing Ft",
      "type": "number"
    },
    "grid_offset_ft": {
      "description": "First grid point offset from each room wall in feet; same minimum far-wall clearance.",
      "maximum": 100,
      "minimum": 0,
      "title": "Grid Offset Ft",
      "type": "number"
    },
    "max_evaluations": {
      "default": 100000,
      "description": "Hard limit on point-luminaire pairs; no partial result if exceeded.",
      "maximum": 500000,
      "minimum": 1,
      "title": "Max Evaluations",
      "type": "integer"
    }
  },
  "required": [
    "ies_path",
    "width_ft",
    "depth_ft",
    "ceiling_height_ft",
    "workplane_height_ft",
    "fixtures",
    "reflectance",
    "light_loss_factor",
    "input_watts",
    "grid_spacing_ft",
    "grid_offset_ft"
  ],
  "title": "calculate_room_photometry_input",
  "type": "object"
}
```

## `calculate_radial_faults`

- 模块：`tools.engineering.electrical`
- 描述：Calculate symmetrical three-phase bolted short-circuit current for a single-source radial network at nominal prefault voltage. Complex impedance is referred across voltage changes; optional arithmetic motor contribution is propagated upstream only through equal-voltage branches. Not an arc-flash, unbalanced-fault, meshed-network or protection coordination solver.
- 返回：Symmetrical source fault current, arithmetic motor contribution, total available current and next permitted equipment rating for each bus. Missing feasible ratings are flagged; no compliance certification.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "FaultBranch": {
      "additionalProperties": false,
      "properties": {
        "upstream": {
          "description": "Parent bus ID",
          "title": "Upstream",
          "type": "string"
        },
        "downstream": {
          "description": "Child bus ID",
          "title": "Downstream",
          "type": "string"
        },
        "resistance_ohm": {
          "description": "Total branch resistance referred to downstream bus voltage, ohms; include transformer equivalent impedance if present",
          "maximum": 1000000.0,
          "minimum": 0,
          "title": "Resistance Ohm",
          "type": "number"
        },
        "reactance_ohm": {
          "description": "Total branch reactance referred to downstream bus voltage, ohms",
          "maximum": 1000000.0,
          "minimum": 0,
          "title": "Reactance Ohm",
          "type": "number"
        }
      },
      "required": [
        "upstream",
        "downstream",
        "resistance_ohm",
        "reactance_ohm"
      ],
      "title": "FaultBranch",
      "type": "object"
    },
    "FaultBus": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique bus ID",
          "maxLength": 60,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "voltage_v": {
          "description": "Nominal line-to-line voltage of bus, V",
          "exclusiveMinimum": 0,
          "maximum": 1000000.0,
          "title": "Voltage V",
          "type": "number"
        },
        "motor_fla_a": {
          "default": 0,
          "description": "Motor full-load current connected at this bus for arithmetic contribution, A; use zero if excluded by basis",
          "maximum": 1000000.0,
          "minimum": 0,
          "title": "Motor Fla A",
          "type": "number"
        },
        "ratings_ka": {
          "description": "Permitted standard symmetrical ratings, kA",
          "items": {
            "exclusiveMinimum": 0,
            "maximum": 10000,
            "type": "number"
          },
          "maxItems": 30,
          "minItems": 1,
          "title": "Ratings Ka",
          "type": "array"
        },
        "minimum_rating_ka": {
          "default": 0,
          "description": "Governing equipment minimum symmetrical rating, kA",
          "maximum": 10000,
          "minimum": 0,
          "title": "Minimum Rating Ka",
          "type": "number"
        }
      },
      "required": [
        "id",
        "voltage_v",
        "ratings_ka"
      ],
      "title": "FaultBus",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "source_bus": {
      "description": "ID of the root utility/source bus.",
      "title": "Source Bus",
      "type": "string"
    },
    "source_fault_mva": {
      "description": "Available three-phase short-circuit apparent power at root, MVA.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Source Fault Mva",
      "type": "number"
    },
    "source_x_over_r": {
      "description": "Root source impedance X/R ratio.",
      "maximum": 100000.0,
      "minimum": 0,
      "title": "Source X Over R",
      "type": "number"
    },
    "buses": {
      "description": "Bus voltage, supplied minimum/standard ratings and any included motor full-load current. Include intermediate buses if needed.",
      "items": {
        "$ref": "#/$defs/FaultBus"
      },
      "maxItems": 50,
      "minItems": 1,
      "title": "Buses",
      "type": "array"
    },
    "branches": {
      "description": "Exactly one incoming branch for each non-root bus. Supply complex ohms already referred to downstream voltage. For a transformer use magnitude (percent Z / 100) * downstream V² / rated VA and split by its X/R; for a cable use per-length impedance times one-way length divided by parallel sets.",
      "items": {
        "$ref": "#/$defs/FaultBranch"
      },
      "maxItems": 49,
      "title": "Branches",
      "type": "array"
    },
    "motor_multiplier": {
      "default": 0.0,
      "description": "Arithmetic multiple of connected motor full-load amps, per governing method; default zero excludes motors.",
      "maximum": 100,
      "minimum": 0,
      "title": "Motor Multiplier",
      "type": "number"
    }
  },
  "required": [
    "source_bus",
    "source_fault_mva",
    "source_x_over_r",
    "buses",
    "branches"
  ],
  "title": "calculate_radial_faults_input",
  "type": "object"
}
```

## `check_generator_steps`

- 模块：`tools.engineering.electrical`
- 描述：Validate an explicit generator step-load sequence using a supplied simplified subtransient voltage dip and linear recovery model. Each load appears exactly once; mandatory first-step loads and steady-state capacity are checked. Does not optimize sequences or replace manufacturer transient simulation.
- 返回：Per-step starting and prior running kVA, calculated voltage dip, recovery time, and violations including final running capacity.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "GeneratorLoad": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "description": "Unique transferred load tag",
          "maxLength": 60,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "running_kva": {
          "description": "Running apparent load, kVA",
          "maximum": 1000000.0,
          "minimum": 0,
          "title": "Running Kva",
          "type": "number"
        },
        "starting_kva": {
          "description": "Scheduled starting apparent load, kVA",
          "maximum": 1000000.0,
          "minimum": 0,
          "title": "Starting Kva",
          "type": "number"
        },
        "first_step_required": {
          "default": false,
          "description": "Must be included in first load step under governing sequence rules",
          "title": "First Step Required",
          "type": "boolean"
        }
      },
      "required": [
        "id",
        "running_kva",
        "starting_kva"
      ],
      "title": "GeneratorLoad",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "rated_kva": {
      "description": "Alternator standby apparent power, kVA.",
      "exclusiveMinimum": 0,
      "maximum": 1000000.0,
      "title": "Rated Kva",
      "type": "number"
    },
    "rated_kw": {
      "description": "Set standby real-power rating, kW.",
      "exclusiveMinimum": 0,
      "maximum": 1000000.0,
      "title": "Rated Kw",
      "type": "number"
    },
    "rated_power_factor": {
      "description": "Power factor to convert cumulative running kVA to kW under the specified method.",
      "exclusiveMinimum": 0,
      "maximum": 1,
      "title": "Rated Power Factor",
      "type": "number"
    },
    "subtransient_reactance_pu": {
      "description": "Saturated direct-axis subtransient reactance on alternator base, per unit.",
      "exclusiveMinimum": 0,
      "maximum": 10,
      "title": "Subtransient Reactance Pu",
      "type": "number"
    },
    "loads": {
      "description": "All transferred loads with scheduled running and starting kVA and first-step requirement flags.",
      "items": {
        "$ref": "#/$defs/GeneratorLoad"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Loads",
      "type": "array"
    },
    "steps": {
      "description": "Ordered nonempty groups of load tags, with each load exactly once.",
      "items": {
        "items": {
          "type": "string"
        },
        "type": "array"
      },
      "maxItems": 50,
      "minItems": 1,
      "title": "Steps",
      "type": "array"
    },
    "recovery_intercept_s": {
      "description": "Constant recovery time in supplied model, seconds.",
      "maximum": 1000,
      "minimum": 0,
      "title": "Recovery Intercept S",
      "type": "number"
    },
    "recovery_s_per_pct": {
      "description": "Recovery time coefficient per percentage point of voltage dip.",
      "maximum": 1000,
      "minimum": 0,
      "title": "Recovery S Per Pct",
      "type": "number"
    },
    "max_dip_pct": {
      "description": "Maximum permissible step voltage dip, percent.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Max Dip Pct",
      "type": "number"
    },
    "max_recovery_s": {
      "description": "Maximum permissible recovery time, seconds.",
      "exclusiveMinimum": 0,
      "maximum": 10000,
      "title": "Max Recovery S",
      "type": "number"
    }
  },
  "required": [
    "rated_kva",
    "rated_kw",
    "rated_power_factor",
    "subtransient_reactance_pu",
    "loads",
    "steps",
    "recovery_intercept_s",
    "recovery_s_per_pct",
    "max_dip_pct",
    "max_recovery_s"
  ],
  "title": "check_generator_steps_input",
  "type": "object"
}
```

## `evaluate_feeder_options`

- 模块：`tools.engineering.electrical`
- 描述：Evaluate three-phase lagging-power-factor feeder selections against ampacity, voltage drop and raceway fill. One equal-length parallel set per raceway. Prefer the installed raceway if any option fits; otherwise identify the smallest larger supplied raceway by interior area. No embedded conductor catalog or electrical-code judgement.
- 返回：Whether installed size has a feasible option, required size if not, candidate ampacity/drop/fill and search counts. Does not check cumulative voltage drop, harmonics, thermal conditions, protection or code beyond supplied constraints.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "ConductorOption": {
      "additionalProperties": false,
      "properties": {
        "size": {
          "description": "Conductor size label from source catalog",
          "maxLength": 40,
          "minLength": 1,
          "title": "Size",
          "type": "string"
        },
        "ampacity_a": {
          "description": "Allowable current of one conductor after applicable derating, A",
          "exclusiveMinimum": 0,
          "maximum": 1000000.0,
          "title": "Ampacity A",
          "type": "number"
        },
        "resistance_ohm_per_kft": {
          "description": "AC resistance of one conductor, ohm/1000 ft",
          "maximum": 100000.0,
          "minimum": 0,
          "title": "Resistance Ohm Per Kft",
          "type": "number"
        },
        "reactance_ohm_per_kft": {
          "description": "AC reactance of one conductor, ohm/1000 ft",
          "maximum": 100000.0,
          "minimum": 0,
          "title": "Reactance Ohm Per Kft",
          "type": "number"
        },
        "area_in2": {
          "description": "Overall insulated cross-sectional area of one phase conductor, in²",
          "exclusiveMinimum": 0,
          "maximum": 1000,
          "title": "Area In2",
          "type": "number"
        },
        "other_conductor_area_in2": {
          "description": "Combined area of all additional conductors in each raceway, e.g. grounding conductor, in²; exclude full-size conductors counted separately",
          "maximum": 1000,
          "minimum": 0,
          "title": "Other Conductor Area In2",
          "type": "number"
        },
        "parallel_allowed": {
          "default": true,
          "description": "Whether this size is allowed in parallel sets under governing rules",
          "title": "Parallel Allowed",
          "type": "boolean"
        }
      },
      "required": [
        "size",
        "ampacity_a",
        "resistance_ohm_per_kft",
        "reactance_ohm_per_kft",
        "area_in2",
        "other_conductor_area_in2"
      ],
      "title": "ConductorOption",
      "type": "object"
    },
    "RacewayOption": {
      "additionalProperties": false,
      "properties": {
        "size": {
          "description": "Raceway trade-size label",
          "maxLength": 40,
          "minLength": 1,
          "title": "Size",
          "type": "string"
        },
        "interior_area_in2": {
          "description": "Usable interior cross-sectional area, in²",
          "exclusiveMinimum": 0,
          "maximum": 100000.0,
          "title": "Interior Area In2",
          "type": "number"
        }
      },
      "required": [
        "size",
        "interior_area_in2"
      ],
      "title": "RacewayOption",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "voltage_v": {
      "description": "Nominal line-to-line voltage, V.",
      "exclusiveMinimum": 0,
      "maximum": 1000000.0,
      "title": "Voltage V",
      "type": "number"
    },
    "design_current_a": {
      "description": "Design current including required demand factors, A.",
      "exclusiveMinimum": 0,
      "maximum": 1000000.0,
      "title": "Design Current A",
      "type": "number"
    },
    "length_ft": {
      "description": "One-way developed route length, ft.",
      "maximum": 10000000.0,
      "minimum": 0,
      "title": "Length Ft",
      "type": "number"
    },
    "power_factor": {
      "description": "Lagging displacement power factor.",
      "exclusiveMinimum": 0,
      "maximum": 1,
      "title": "Power Factor",
      "type": "number"
    },
    "conductors": {
      "description": "Candidate conductor properties and additional conductor areas from governing data; caller determines allowed parallel sizes and derating.",
      "items": {
        "$ref": "#/$defs/ConductorOption"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Conductors",
      "type": "array"
    },
    "raceways": {
      "description": "Candidate raceways of the same permitted material and construction, from source catalog.",
      "items": {
        "$ref": "#/$defs/RacewayOption"
      },
      "maxItems": 50,
      "minItems": 1,
      "title": "Raceways",
      "type": "array"
    },
    "installed_raceway": {
      "description": "Exact size label of existing/modelled raceway.",
      "title": "Installed Raceway",
      "type": "string"
    },
    "available_raceways": {
      "description": "Maximum number of physical parallel raceways.",
      "maximum": 32,
      "minimum": 1,
      "title": "Available Raceways",
      "type": "integer"
    },
    "full_size_conductors_per_set": {
      "description": "Number of full-size insulated conductors in each raceway, including any full-size neutral.",
      "maximum": 20,
      "minimum": 1,
      "title": "Full Size Conductors Per Set",
      "type": "integer"
    },
    "max_voltage_drop_pct": {
      "description": "Allowed voltage drop for this feeder as percent, not fraction.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Max Voltage Drop Pct",
      "type": "number"
    },
    "max_fill_pct": {
      "description": "Allowed raceway fill as percent, not fraction.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Max Fill Pct",
      "type": "number"
    },
    "max_results": {
      "default": 10,
      "description": "Maximum candidate selections returned, sorted by raceway area then total conductor area and number of sets; not a cost optimization.",
      "maximum": 30,
      "minimum": 1,
      "title": "Max Results",
      "type": "integer"
    }
  },
  "required": [
    "voltage_v",
    "design_current_a",
    "length_ft",
    "power_factor",
    "conductors",
    "raceways",
    "installed_raceway",
    "available_raceways",
    "full_size_conductors_per_set",
    "max_voltage_drop_pct",
    "max_fill_pct"
  ],
  "title": "evaluate_feeder_options_input",
  "type": "object"
}
```

## `calculate_open_channel`

- 模块：`tools.engineering.drainage`
- 描述：Screen a straight prismatic trapezoidal (including rectangular or triangular) open channel with steady uniform Manning flow in US customary units. Solve normal depth by at most 80 bisection steps within supplied bank depth. No backwater, hydraulic jump, local scour or riprap sizing.
- 返回：Capacity at bank and allowed freeboard, normal depth if within physical bank, velocity, hydraulic radius, Froude number, mean shear and separate caller-defined checks. No extrapolation if flow exceeds bank capacity.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "flow_cfs": {
      "description": "Steady design flow in cubic feet per second.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Flow Cfs",
      "type": "number"
    },
    "bottom_width_ft": {
      "description": "Flat bottom width in ft (zero for a triangular section).",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Bottom Width Ft",
      "type": "number"
    },
    "side_slope_h_to_v": {
      "description": "Equal side slopes as horizontal to vertical ratio, zero for rectangular vertical sides.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Side Slope H To V",
      "type": "number"
    },
    "bed_slope_ft_per_ft": {
      "description": "Positive longitudinal energy slope approximated by bed slope, ft/ft (not percent).",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Bed Slope Ft Per Ft",
      "type": "number"
    },
    "manning_n": {
      "description": "Caller-supplied Manning roughness coefficient for wetted channel.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Manning N",
      "type": "number"
    },
    "maximum_depth_ft": {
      "description": "Physical bank depth in ft measured from invert, not water depth.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Maximum Depth Ft",
      "type": "number"
    },
    "required_freeboard_ft": {
      "default": 0,
      "description": "Required vertical margin below bank in ft from governing criteria.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Required Freeboard Ft",
      "type": "number"
    },
    "allowable_velocity_fps": {
      "anyOf": [
        {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional caller-supplied maximum mean velocity in ft/s.",
      "title": "Allowable Velocity Fps"
    },
    "allowable_shear_psf": {
      "anyOf": [
        {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional caller-supplied maximum mean boundary shear in lb/ft².",
      "title": "Allowable Shear Psf"
    },
    "water_unit_weight_pcf": {
      "default": 62.4,
      "description": "Water unit weight in lb/ft³; default 62.4 for fresh water.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Water Unit Weight Pcf",
      "type": "number"
    }
  },
  "required": [
    "flow_cfs",
    "bottom_width_ft",
    "side_slope_h_to_v",
    "bed_slope_ft_per_ft",
    "manning_n",
    "maximum_depth_ft"
  ],
  "title": "calculate_open_channel_input",
  "type": "object"
}
```

## `calculate_stage_storage`

- 模块：`tools.engineering.drainage`
- 描述：Recompute cumulative detention storage by average-end-area integration of elevation/area contours. Compare published cumulative volumes without silently replacing them. Assume linear area variation between contours; no extrapolation or storm routing.
- 返回：Stage-by-stage incremental and cumulative storage in acre-ft, reported minus computed differences, discrepancy count and optional query volumes.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "StageArea": {
      "additionalProperties": false,
      "properties": {
        "elevation_ft": {
          "description": "Contour elevation in ft, common datum",
          "maximum": 1000000.0,
          "minimum": -1000000.0,
          "title": "Elevation Ft",
          "type": "number"
        },
        "area_sqft": {
          "description": "Horizontal inundated area in square feet",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Area Sqft",
          "type": "number"
        },
        "reported_storage_acft": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Optional cumulative volume printed in the source, in acre-ft from first elevation",
          "title": "Reported Storage Acft"
        }
      },
      "required": [
        "elevation_ft",
        "area_sqft"
      ],
      "title": "StageArea",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "contours": {
      "description": "Two to 100 contour records, with unique elevations and nondecreasing horizontal inundated areas. Volume is zero at the lowest input elevation.",
      "items": {
        "$ref": "#/$defs/StageArea"
      },
      "maxItems": 100,
      "minItems": 2,
      "title": "Contours",
      "type": "array"
    },
    "query_elevations_ft": {
      "anyOf": [
        {
          "items": {
            "maximum": 1000000.0,
            "minimum": -1000000.0,
            "type": "number"
          },
          "maxItems": 20,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional intermediate elevations in ft within the provided range; integrate the partial interval rather than interpolate volume linearly.",
      "title": "Query Elevations Ft"
    },
    "reported_tolerance_acft": {
      "default": 0.01,
      "description": "Absolute discrepancy tolerance in acre-ft for comparisons with source-reported cumulative storage.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Reported Tolerance Acft",
      "type": "number"
    }
  },
  "required": [
    "contours"
  ],
  "title": "calculate_stage_storage_input",
  "type": "object"
}
```

## `check_hydrograph_storage`

- 模块：`tools.engineering.drainage`
- 描述：Audit a supplied inflow/outflow hydrograph by conservation of volume. Compute peak storage and compare against optional available capacity. Does not solve outlet rating or level-pool routing; negative computed storage indicates inconsistent inputs, not zero-clamped storage.
- 返回：Total inflow and outflow in acre-ft, final/peak/minimum computed storage (including interior extrema for linear net flow), peak time, optional capacity margin and negative storage flag.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "HydrographSample": {
      "additionalProperties": false,
      "properties": {
        "time_h": {
          "description": "Elapsed time in hours; strictly increasing in input order",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Time H",
          "type": "number"
        },
        "inflow_cfs": {
          "description": "Inflow in cubic feet per second",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Inflow Cfs",
          "type": "number"
        },
        "outflow_cfs": {
          "description": "Outflow in cubic feet per second",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Outflow Cfs",
          "type": "number"
        }
      },
      "required": [
        "time_h",
        "inflow_cfs",
        "outflow_cfs"
      ],
      "title": "HydrographSample",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "samples": {
      "description": "Ordered flow/time records, strictly increasing time in hours and flows in cfs. Maximum 500 points.",
      "items": {
        "$ref": "#/$defs/HydrographSample"
      },
      "maxItems": 500,
      "minItems": 2,
      "title": "Samples",
      "type": "array"
    },
    "initial_storage_acft": {
      "default": 0,
      "description": "Storage in acre-ft at the first time sample.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Initial Storage Acft",
      "type": "number"
    },
    "sample_method": {
      "default": "instantaneous_trapezoid",
      "description": "instantaneous_trapezoid for linear flow between timestamps; interval_end_mean when each later record gives mean flow for the preceding interval (first flow ignored).",
      "enum": [
        "instantaneous_trapezoid",
        "interval_end_mean"
      ],
      "title": "Sample Method",
      "type": "string"
    },
    "available_storage_acft": {
      "anyOf": [
        {
          "maximum": 1000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional available storage in acre-ft above the same datum as initial storage.",
      "title": "Available Storage Acft"
    },
    "detail_limit": {
      "default": 20,
      "description": "Maximum number of interval detail rows returned; summary always uses all samples.",
      "maximum": 100,
      "minimum": 0,
      "title": "Detail Limit",
      "type": "integer"
    }
  },
  "required": [
    "samples"
  ],
  "title": "check_hydrograph_storage_input",
  "type": "object"
}
```

## `check_weir_capacity`

- 模块：`tools.engineering.drainage`
- 描述：Screen a rectangular free-discharge weir using Q = C L H^1.5, with H approximated by water elevation minus crest (negligible approach velocity head). Keep design-storm freeboard separate from emergency-overflow head. No submerged-flow correction, routing, erosion design or code approval.
- 返回：Design freeboard, crest clearances, maximum screening head, conditional free-flow capacity, required head and effective length for supplied overflow target, and separate geometry and flow checks. Unknown tailwater leaves capacity conditional.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "crest_elevation_ft": {
      "description": "Weir crest elevation in ft, common vertical datum.",
      "maximum": 1000000.0,
      "minimum": -1000000.0,
      "title": "Crest Elevation Ft",
      "type": "number"
    },
    "berm_elevation_ft": {
      "description": "Lowest controlling non-spillway berm elevation in ft, same datum.",
      "maximum": 1000000.0,
      "minimum": -1000000.0,
      "title": "Berm Elevation Ft",
      "type": "number"
    },
    "design_water_elevation_ft": {
      "description": "Design-storm water surface elevation in ft, same datum.",
      "maximum": 1000000.0,
      "minimum": -1000000.0,
      "title": "Design Water Elevation Ft",
      "type": "number"
    },
    "effective_length_ft": {
      "description": "Effective weir crest length across flow in ft, after any contraction allowance; not crest dimension along flow.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Effective Length Ft",
      "type": "number"
    },
    "coefficient_us": {
      "description": "Caller-supplied coefficient C for Q in cfs, L and H in ft (ft^0.5/s), appropriate to crest geometry and free flow. No default or unit conversion.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Coefficient Us",
      "type": "number"
    },
    "required_design_freeboard_ft": {
      "description": "Required design-storm water-surface-to-berm freeboard in ft from governing record.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Required Design Freeboard Ft",
      "type": "number"
    },
    "overflow_target_cfs": {
      "anyOf": [
        {
          "maximum": 1000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional independently established emergency overflow flow in cfs. Omit when unknown; do not substitute unrelated inflow or shared outfall cap.",
      "title": "Overflow Target Cfs"
    },
    "overflow_residual_freeboard_ft": {
      "default": 0,
      "description": "Required remaining berm freeboard under emergency overflow in ft; zero gives an at-berm theoretical ceiling, not a safe design discharge.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Overflow Residual Freeboard Ft",
      "type": "number"
    },
    "tailwater_elevation_ft": {
      "anyOf": [
        {
          "maximum": 1000000.0,
          "minimum": -1000000.0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional downstream water elevation in ft. At or above crest, free-discharge assumption is not accepted by this screening tool.",
      "title": "Tailwater Elevation Ft"
    }
  },
  "required": [
    "crest_elevation_ft",
    "berm_elevation_ft",
    "design_water_elevation_ft",
    "effective_length_ft",
    "coefficient_us",
    "required_design_freeboard_ft"
  ],
  "title": "check_weir_capacity_input",
  "type": "object"
}
```

## `calculate_revised_bond`

- 模块：`tools.engineering.estimating`
- 描述：Replace one scope subtotal in an unrounded construction total, apply explicitly supplied allowances, and ceiling-round the final bond. No default schedule percentages; fixed and owner-carried/excluded allowances are not automatically converted to percentages.
- 返回：Original and revised construction and allowance totals, unrounded and rounded bonds, differences, allowance evidence and optional baseline match. Does not establish applicability of allowances or approve bond.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Allowance": {
      "additionalProperties": false,
      "properties": {
        "name": {
          "description": "Unique allowance ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Name",
          "type": "string"
        },
        "mode": {
          "description": "Agreed fixed amount, percentage of construction subtotal, or expressly excluded",
          "enum": [
            "fixed",
            "percent",
            "excluded"
          ],
          "title": "Mode",
          "type": "string"
        },
        "amount": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Fixed amount only",
          "title": "Amount"
        },
        "percent": {
          "anyOf": [
            {
              "maximum": 1000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,4}|(?=[\\d.]{1,11}0*$)\\d{0,4}\\.\\d{0,6}0*$)",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Percentage points, e.g. 5 for 5%; percent mode only",
          "title": "Percent"
        },
        "source": {
          "description": "Authority for applicable allowance or exclusion",
          "maxLength": 240,
          "minLength": 1,
          "title": "Source",
          "type": "string"
        }
      },
      "required": [
        "name",
        "mode",
        "source"
      ],
      "title": "Allowance",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "original_construction_subtotal": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        }
      ],
      "description": "Original unrounded construction subtotal, excluding allowances.",
      "title": "Original Construction Subtotal"
    },
    "original_scope_subtotal": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        }
      ],
      "description": "Original unrounded subtotal of the single scope being replaced.",
      "title": "Original Scope Subtotal"
    },
    "revised_scope_subtotal": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        }
      ],
      "description": "Revised priced subtotal of the same scope; caller must disclose unresolved pricing separately.",
      "title": "Revised Scope Subtotal"
    },
    "allowances": {
      "description": "Complete applicable allowance list, including documented fixed sums, percentages of construction subtotal, or excluded items. Empty means none.",
      "items": {
        "$ref": "#/$defs/Allowance"
      },
      "maxItems": 30,
      "title": "Allowances",
      "type": "array"
    },
    "rounding_increment": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        }
      ],
      "default": "1000",
      "description": "Positive currency increment for ceiling rounding; exact multiples remain unchanged.",
      "title": "Rounding Increment"
    },
    "reported_original_bond": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional published original rounded bond, used only for independent baseline check.",
      "title": "Reported Original Bond"
    }
  },
  "required": [
    "original_construction_subtotal",
    "original_scope_subtotal",
    "revised_scope_subtotal",
    "allowances"
  ],
  "title": "calculate_revised_bond_input",
  "type": "object"
}
```

## `reconcile_estimate_items`

- 模块：`tools.engineering.estimating`
- 描述：Reconcile caller-matched estimate rows against a published rate schedule. Retain original carried amount for Actual or unmatched existing items; include omitted scope at known rates. No automatic matching, unit conversion, approval, or inference of missing quantities. All amounts use one currency.
- 返回：Original and revised priced subtotal, exact delta, change and unresolved counts, completeness indicators, and paged original/revised quantities, rates, amounts and evidence. New Actual or unmatched items without a carried amount remain unpriced; the subtotal is provisional.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "EstimateGroup": {
      "additionalProperties": false,
      "properties": {
        "group_id": {
          "description": "Unique reconciliation group ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Group Id",
          "type": "string"
        },
        "original": {
          "anyOf": [
            {
              "$ref": "#/$defs/OriginalItem"
            },
            {
              "type": "null"
            }
          ],
          "description": "Original row or null for new omitted scope"
        },
        "revised": {
          "description": "One or more corrected components; explicit split allowed for fixed rates only",
          "items": {
            "$ref": "#/$defs/RevisedItem"
          },
          "maxItems": 12,
          "minItems": 1,
          "title": "Revised",
          "type": "array"
        }
      },
      "required": [
        "group_id",
        "original",
        "revised"
      ],
      "title": "EstimateGroup",
      "type": "object"
    },
    "OriginalItem": {
      "additionalProperties": false,
      "properties": {
        "item": {
          "description": "Original unique estimate row ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Item",
          "type": "string"
        },
        "unit": {
          "description": "Original quantity unit",
          "maxLength": 80,
          "minLength": 1,
          "title": "Unit",
          "type": "string"
        },
        "quantity": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Original quantity",
          "title": "Quantity"
        },
        "unit_price": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Original unit price",
          "title": "Unit Price"
        },
        "carried_amount": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Published extended amount if known; overrides computed original amount and is reported explicitly",
          "title": "Carried Amount"
        }
      },
      "required": [
        "item",
        "unit",
        "quantity",
        "unit_price"
      ],
      "title": "OriginalItem",
      "type": "object"
    },
    "RevisedItem": {
      "additionalProperties": false,
      "properties": {
        "schedule_code": {
          "anyOf": [
            {
              "maxLength": 80,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "Explicit caller-selected schedule item ID, or null only when no matching rate exists",
          "title": "Schedule Code"
        },
        "unit": {
          "description": "Corrected quantity unit",
          "maxLength": 80,
          "minLength": 1,
          "title": "Unit",
          "type": "string"
        },
        "quantity": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Evidence-based corrected quantity; null retains original quantity only for one-to-one same-unit lines",
          "title": "Quantity"
        },
        "source": {
          "description": "Plan sheet or reason for retaining original quantity; include description or mismatch reason",
          "maxLength": 240,
          "minLength": 1,
          "title": "Source",
          "type": "string"
        }
      },
      "required": [
        "schedule_code",
        "unit",
        "source"
      ],
      "title": "RevisedItem",
      "type": "object"
    },
    "ScheduleRate": {
      "additionalProperties": false,
      "properties": {
        "code": {
          "description": "Unique schedule item ID",
          "maxLength": 80,
          "minLength": 1,
          "title": "Code",
          "type": "string"
        },
        "unit": {
          "description": "Published unit, no implicit unit conversion",
          "maxLength": 80,
          "minLength": 1,
          "title": "Unit",
          "type": "string"
        },
        "kind": {
          "description": "Fixed numeric schedule rate or Actual carried amount",
          "enum": [
            "fixed",
            "actual"
          ],
          "title": "Kind",
          "type": "string"
        },
        "unit_price": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Fixed rate only; null for Actual",
          "title": "Unit Price"
        },
        "source": {
          "description": "Schedule edition, item or page evidence",
          "maxLength": 240,
          "minLength": 1,
          "title": "Source",
          "type": "string"
        }
      },
      "required": [
        "code",
        "unit",
        "kind",
        "source"
      ],
      "title": "ScheduleRate",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "groups": {
      "description": "Every original row in the scoped subtotal exactly once, plus omitted items. Split an existing row into multiple fixed-rate revised components when required.",
      "items": {
        "$ref": "#/$defs/EstimateGroup"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Groups",
      "type": "array"
    },
    "schedule": {
      "description": "Caller-extracted schedule rows with unique codes, units, fixed rates or Actual designation and evidence.",
      "items": {
        "$ref": "#/$defs/ScheduleRate"
      },
      "maxItems": 200,
      "title": "Schedule",
      "type": "array"
    },
    "extension_rounding": {
      "default": "exact",
      "description": "Round each computed line half-up to cents or dollars, or preserve exact products. Explicit carried amounts are always retained as provided.",
      "enum": [
        "exact",
        "cent",
        "dollar"
      ],
      "title": "Extension Rounding",
      "type": "string"
    },
    "expected_original_subtotal": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional original scope total to check for incomplete or duplicate baseline coverage.",
      "title": "Expected Original Subtotal"
    },
    "detail_offset": {
      "default": 0,
      "description": "Zero-based group detail offset for paging; all totals always use the entire input.",
      "maximum": 100,
      "minimum": 0,
      "title": "Detail Offset",
      "type": "integer"
    },
    "detail_limit": {
      "default": 15,
      "description": "Maximum groups returned with audit details, 0 for totals only.",
      "maximum": 30,
      "minimum": 0,
      "title": "Detail Limit",
      "type": "integer"
    }
  },
  "required": [
    "groups",
    "schedule"
  ],
  "title": "reconcile_estimate_items_input",
  "type": "object"
}
```

## `summarize_reach_lengths`

- 模块：`tools.engineering.estimating`
- 描述：Group pipe or other linear takeoff lengths with explicit stationing and ceiling policy. Detect overlapping station ranges on the same alignment and compare measured lengths to station differences. No automatic drawing interpretation, station equations or unit conversion.
- 返回：Raw and payable group lengths as decimal strings, discrepancy counts, total lengths and bounded reach evidence. Overlapping ranges or invalid station inputs are rejected, not silently counted.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Reach": {
      "additionalProperties": false,
      "properties": {
        "reach_id": {
          "description": "Unique reach ID; do not count the same physical reach twice",
          "maxLength": 80,
          "minLength": 1,
          "title": "Reach Id",
          "type": "string"
        },
        "group": {
          "description": "Quantity takeoff group, e.g. material and diameter",
          "maxLength": 80,
          "minLength": 1,
          "title": "Group",
          "type": "string"
        },
        "source": {
          "description": "Drawing sheet or schedule reference",
          "maxLength": 240,
          "minLength": 1,
          "title": "Source",
          "type": "string"
        },
        "alignment": {
          "anyOf": [
            {
              "maxLength": 80,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Alignment ID; required for station-based length",
          "title": "Alignment"
        },
        "start": {
          "anyOf": [
            {
              "maxLength": 32,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Start station, plain distance or major+minor notation",
          "title": "Start"
        },
        "end": {
          "anyOf": [
            {
              "maxLength": 32,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "End station on same alignment, no station equations",
          "title": "End"
        },
        "measured_length": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Published reach length in common units; may be supplied alongside stations for comparison",
          "title": "Measured Length"
        }
      },
      "required": [
        "reach_id",
        "group",
        "source"
      ],
      "title": "Reach",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "reaches": {
      "description": "Unique reaches with takeoff group, evidence and measured length or complete same-alignment station pair.",
      "items": {
        "$ref": "#/$defs/Reach"
      },
      "maxItems": 500,
      "minItems": 1,
      "title": "Reaches",
      "type": "array"
    },
    "station_interval": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        }
      ],
      "default": "100",
      "description": "Major station interval in common length units, e.g. 100 for US feet.",
      "title": "Station Interval"
    },
    "round_increment": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        }
      ],
      "default": "1",
      "description": "Positive length increment for ceiling, e.g. 1 foot.",
      "title": "Round Increment"
    },
    "rounding": {
      "default": "group",
      "description": "Group ceilings the summed unrounded lengths; reach ceilings each length before summing; none preserves raw lengths.",
      "enum": [
        "group",
        "reach",
        "none"
      ],
      "title": "Rounding",
      "type": "string"
    },
    "length_source": {
      "default": "measured",
      "description": "Prefer measured or station lengths where both supplied; otherwise use the only supplied source.",
      "enum": [
        "measured",
        "station"
      ],
      "title": "Length Source",
      "type": "string"
    },
    "tolerance": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        }
      ],
      "default": "0.01",
      "description": "Maximum absolute measured-versus-station difference before flagging, in common units.",
      "title": "Tolerance"
    },
    "detail_limit": {
      "default": 30,
      "description": "Maximum reach details to return; group totals and discrepancy counts always cover all inputs.",
      "maximum": 100,
      "minimum": 0,
      "title": "Detail Limit",
      "type": "integer"
    },
    "detail_offset": {
      "default": 0,
      "description": "Zero-based reach detail offset; continue at next_offset when returned.",
      "maximum": 500,
      "minimum": 0,
      "title": "Detail Offset",
      "type": "integer"
    }
  },
  "required": [
    "reaches"
  ],
  "title": "summarize_reach_lengths_input",
  "type": "object"
}
```

## `read_pdf_annotations`

- 模块：`tools.document.pdf_review`
- 描述：Read actual PDF annotation objects, including review author, date, color, layer, geometry and ID. Does not infer approval or modify the drawing.
- 返回：Page geometry, raw annotation metadata, rectangular extent in square inches and continuation offset.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task-container PDF path, at most 8 MiB.",
      "title": "Path",
      "type": "string"
    },
    "page_number": {
      "default": 1,
      "description": "One-based page to inspect.",
      "minimum": 1,
      "title": "Page Number",
      "type": "integer"
    },
    "include_popups": {
      "default": false,
      "description": "Include auxiliary Popup objects; normally false to avoid double-counting review markups.",
      "title": "Include Popups",
      "type": "boolean"
    },
    "offset": {
      "default": 0,
      "description": "Record offset within the selected page and popup filter.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 15,
      "description": "Maximum number of records; output size may reduce this.",
      "maximum": 40,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "read_pdf_annotations_input",
  "type": "object"
}
```

## `read_pdf_text_positions`

- 模块：`tools.document.pdf_review`
- 描述：Locate searchable text fragments in a drawing or PDF page to assist manual callout, title-block and reference interpretation.
- 返回：Page dimensions, text fragments with approximate origins, total matching fragments and continuation offset.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task-container PDF path, at most 8 MiB.",
      "title": "Path",
      "type": "string"
    },
    "page_number": {
      "default": 1,
      "description": "One-based page to inspect.",
      "minimum": 1,
      "title": "Page Number",
      "type": "integer"
    },
    "query": {
      "default": "",
      "description": "Optional case-insensitive literal substring filter on extracted fragments.",
      "maxLength": 200,
      "title": "Query",
      "type": "string"
    },
    "region": {
      "anyOf": [
        {
          "items": {
            "type": "number"
          },
          "maxItems": 4,
          "minItems": 4,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional [xmin, ymin, xmax, ymax] filter on fragment origins in unrotated PDF user units.",
      "title": "Region"
    },
    "offset": {
      "default": 0,
      "description": "Record offset within unchanged filters.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 40,
      "description": "Maximum fragments returned; output size may reduce this.",
      "maximum": 100,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "read_pdf_text_positions_input",
  "type": "object"
}
```

## `read_xml_records`

- 模块：`tools.data.xml_tools`
- 描述：Read XML records by element tag, preserving attributes and direct child fields, for review logs, regulation exports and other structured XML. No DTD or external entity support.
- 返回：Root tag, record count, selected records and continuation offset.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "UTF-8 XML file in task container, at most 4 MiB.",
      "title": "Path",
      "type": "string"
    },
    "tag": {
      "description": "Exact XML tag or local name (namespace prefix not required), matched anywhere in the tree.",
      "maxLength": 150,
      "minLength": 1,
      "title": "Tag",
      "type": "string"
    },
    "offset": {
      "default": 0,
      "description": "Record offset for the same tag and file.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 10,
      "description": "Maximum records, subject to output size limit.",
      "maximum": 50,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    },
    "max_text": {
      "default": 600,
      "description": "Maximum characters per text or attribute value; explicit truncation flags are returned.",
      "maximum": 1500,
      "minimum": 50,
      "title": "Max Text",
      "type": "integer"
    }
  },
  "required": [
    "path",
    "tag"
  ],
  "title": "read_xml_records_input",
  "type": "object"
}
```

## `trace_dependency_impact`

- 模块：`tools.verification.dependencies`
- 描述：Find all objects affected by a change, following reverse references transitively across disciplines or files. Cycles are safe; references must be supplied by the caller, not guessed.
- 返回：Total impacted count, initial count, transitive count, and paged records with a shortest witness parent and root. A null parent marks an initial change.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Reference": {
      "additionalProperties": false,
      "properties": {
        "dependent": {
          "description": "Object that refers to or depends on the target",
          "maxLength": 64,
          "minLength": 1,
          "title": "Dependent",
          "type": "string"
        },
        "target": {
          "description": "Referenced object whose change propagates to the dependent",
          "maxLength": 64,
          "minLength": 1,
          "title": "Target",
          "type": "string"
        }
      },
      "required": [
        "dependent",
        "target"
      ],
      "title": "Reference",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "objects": {
      "description": "Complete list of unique known object or sheet IDs.",
      "items": {
        "maxLength": 64,
        "minLength": 1,
        "type": "string"
      },
      "maxItems": 500,
      "minItems": 1,
      "title": "Objects",
      "type": "array"
    },
    "references": {
      "description": "Directed edges from dependent to target. Both IDs must appear in objects.",
      "items": {
        "$ref": "#/$defs/Reference"
      },
      "maxItems": 3000,
      "title": "References",
      "type": "array"
    },
    "changed": {
      "description": "IDs initially changed; each must appear in objects.",
      "items": {
        "maxLength": 64,
        "minLength": 1,
        "type": "string"
      },
      "maxItems": 500,
      "minItems": 1,
      "title": "Changed",
      "type": "array"
    },
    "offset": {
      "default": 0,
      "description": "Detail offset for identical input graph and changed IDs.",
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 40,
      "description": "Maximum detail records per call; total count covers the full closure.",
      "maximum": 50,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "objects",
    "references",
    "changed"
  ],
  "title": "trace_dependency_impact_input",
  "type": "object"
}
```

## `pack_indivisible_groups`

- 模块：`tools.optimization.bundling`
- 描述：Minimize the number of capacity-limited bundles of indivisible groups. Starts with first-fit decreasing and optionally improves it by bounded branch-and-bound; never splits groups.
- 返回：Bundle membership and totals, bundle-count lower bound, optimality proof flag and search budget status. Infeasible individual groups are reported explicitly.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "BundleGroup": {
      "additionalProperties": false,
      "properties": {
        "group_id": {
          "description": "Unique indivisible group ID (e.g. discipline)",
          "maxLength": 64,
          "minLength": 1,
          "title": "Group Id",
          "type": "string"
        },
        "size": {
          "description": "Combined group size in a common integer unit (e.g. bytes)",
          "maximum": 1000000000000,
          "minimum": 0,
          "title": "Size",
          "type": "integer"
        },
        "count": {
          "description": "Number of items in this group",
          "maximum": 100000,
          "minimum": 1,
          "title": "Count",
          "type": "integer"
        }
      },
      "required": [
        "group_id",
        "size",
        "count"
      ],
      "title": "BundleGroup",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "groups": {
      "description": "Groups with combined integer size and number of items. Group identifiers must be unique.",
      "items": {
        "$ref": "#/$defs/BundleGroup"
      },
      "maxItems": 60,
      "minItems": 1,
      "title": "Groups",
      "type": "array"
    },
    "capacity": {
      "description": "Maximum total size per bundle, in the same integer units as groups.",
      "maximum": 1000000000000,
      "minimum": 1,
      "title": "Capacity",
      "type": "integer"
    },
    "count_capacity": {
      "anyOf": [
        {
          "maximum": 100000,
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional maximum item count per bundle, independent of size.",
      "title": "Count Capacity"
    },
    "node_budget": {
      "default": 20000,
      "description": "Maximum search nodes; returns a feasible incumbent even when budget runs out, not a false optimality claim.",
      "maximum": 100000,
      "minimum": 1,
      "title": "Node Budget",
      "type": "integer"
    }
  },
  "required": [
    "groups",
    "capacity"
  ],
  "title": "pack_indivisible_groups_input",
  "type": "object"
}
```

## `calculate_issue_cost`

- 模块：`tools.engineering.issue_cost`
- 描述：Recompute drawing/document issue production costs and calendar delay from an explicitly supplied plan and rate schedule. No engineering or legal decisions are made.
- 返回：Production days, finish date, nonnegative delay, individual cost lines and exact decimal total as strings.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "IssueRates": {
      "additionalProperties": false,
      "properties": {
        "per_bundle": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Setup cost per bundle",
          "title": "Per Bundle"
        },
        "per_sheet": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Base cost per reissued sheet; caller defines whether added sheets also incur base cost",
          "title": "Per Sheet"
        },
        "per_markup_area": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Cost per area unit of incorporated markups",
          "title": "Per Markup Area"
        },
        "per_added_sheet": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Cost per newly added sheet",
          "title": "Per Added Sheet"
        },
        "per_marked_sheet": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Revision graphics cost per marked sheet",
          "title": "Per Marked Sheet"
        },
        "per_overflow_sheet": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Cost per sheet charged under selected overflow policy",
          "title": "Per Overflow Sheet"
        },
        "per_nonconcurrence": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Cost per documented non-concurrence",
          "title": "Per Nonconcurrence"
        },
        "delay_linear": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Linear coefficient in delay cost per day",
          "title": "Delay Linear"
        },
        "delay_quadratic": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
              "type": "string"
            }
          ],
          "description": "Quadratic coefficient in delay cost per squared day",
          "title": "Delay Quadratic"
        },
        "sheets_per_day": {
          "description": "Whole-day production throughput",
          "maximum": 10000,
          "minimum": 1,
          "title": "Sheets Per Day",
          "type": "integer"
        },
        "days_per_bundle": {
          "description": "Additional calendar days per bundle",
          "maximum": 1000,
          "minimum": 0,
          "title": "Days Per Bundle",
          "type": "integer"
        },
        "days_per_nonconcurrence": {
          "description": "Additional calendar days per non-concurrence",
          "maximum": 1000,
          "minimum": 0,
          "title": "Days Per Nonconcurrence",
          "type": "integer"
        }
      },
      "required": [
        "per_bundle",
        "per_sheet",
        "per_markup_area",
        "per_added_sheet",
        "per_marked_sheet",
        "per_overflow_sheet",
        "per_nonconcurrence",
        "delay_linear",
        "delay_quadratic",
        "sheets_per_day",
        "days_per_bundle",
        "days_per_nonconcurrence"
      ],
      "title": "IssueRates",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "rates": {
      "$ref": "#/$defs/IssueRates",
      "description": "Published cost and calendar-day coefficients; no embedded project rates."
    },
    "production_start": {
      "description": "First date of production, ISO YYYY-MM-DD.",
      "format": "date",
      "title": "Production Start",
      "type": "string"
    },
    "deadline": {
      "description": "Controlling deadline, ISO YYYY-MM-DD; caller determines which date governs.",
      "format": "date",
      "title": "Deadline",
      "type": "string"
    },
    "start_is_day_one": {
      "description": "True means a one-day job finishes on production_start; false means finish = start + duration days.",
      "title": "Start Is Day One",
      "type": "boolean"
    },
    "produced_sheets": {
      "description": "Total sheets produced for throughput including new sheets as applicable.",
      "maximum": 10000,
      "minimum": 0,
      "title": "Produced Sheets",
      "type": "integer"
    },
    "reissued_sheets": {
      "description": "Number of sheets subject to the base reissue charge, according to the governing rates.",
      "maximum": 10000,
      "minimum": 0,
      "title": "Reissued Sheets",
      "type": "integer"
    },
    "added_sheets": {
      "description": "Number subject to the added-sheet charge.",
      "maximum": 10000,
      "minimum": 0,
      "title": "Added Sheets",
      "type": "integer"
    },
    "bundles": {
      "description": "Number of delivered bundles.",
      "maximum": 10000,
      "minimum": 0,
      "title": "Bundles",
      "type": "integer"
    },
    "markup_area": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,13}|(?=[\\d.]{1,20}0*$)\\d{0,13}\\.\\d{0,6}0*$)",
          "type": "string"
        }
      ],
      "description": "Total billable incorporated markup extent in units consistent with the rate; overlaps and inclusion rules determined by caller.",
      "title": "Markup Area"
    },
    "marked_sheets": {
      "description": "Number subject to revision graphics charge.",
      "maximum": 10000,
      "minimum": 0,
      "title": "Marked Sheets",
      "type": "integer"
    },
    "overflow_sheets": {
      "description": "Number subject to the selected overflow charge.",
      "maximum": 10000,
      "minimum": 0,
      "title": "Overflow Sheets",
      "type": "integer"
    },
    "nonconcurrences": {
      "description": "Number of documented non-concurrences subject to cost and schedule charges.",
      "maximum": 10000,
      "minimum": 0,
      "title": "Nonconcurrences",
      "type": "integer"
    }
  },
  "required": [
    "rates",
    "production_start",
    "deadline",
    "start_is_day_one",
    "produced_sheets",
    "reissued_sheets",
    "added_sheets",
    "bundles",
    "markup_area",
    "marked_sheets",
    "overflow_sheets",
    "nonconcurrences"
  ],
  "title": "calculate_issue_cost_input",
  "type": "object"
}
```

## `check_fill_compaction`

- 模块：`tools.engineering.compaction`
- 描述：Recalculate each field density test against a caller-supplied laboratory compaction curve. Check dry density AND moisture independently, without averaging or rounding before comparison. A numerical pass is not an acceptance decision: material correspondence must be independently established and testing coverage, procedures and release requirements reviewed separately.
- 返回：Exact comparison thresholds, per-location compaction and moisture deviations, separate pass flags, reported-minus-recomputed discrepancy, all-point counts and reference evidence status. Conditional numerical results never certify material acceptance.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "FieldDensityPoint": {
      "additionalProperties": false,
      "properties": {
        "test_id": {
          "description": "Unique test location identifier",
          "maxLength": 80,
          "minLength": 1,
          "title": "Test Id",
          "type": "string"
        },
        "dry_density": {
          "description": "Measured dry density, same units as reference maximum",
          "exclusiveMinimum": 0,
          "maximum": 100000,
          "title": "Dry Density",
          "type": "number"
        },
        "moisture_percent": {
          "description": "Measured gravimetric water content, percent, not fraction",
          "maximum": 1000,
          "minimum": 0,
          "title": "Moisture Percent",
          "type": "number"
        },
        "reported_compaction_percent": {
          "anyOf": [
            {
              "maximum": 1000,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Optional compaction percent from original report",
          "title": "Reported Compaction Percent"
        }
      },
      "required": [
        "test_id",
        "dry_density",
        "moisture_percent"
      ],
      "title": "FieldDensityPoint",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "points": {
      "description": "Unique field test IDs with measured dry density and moisture; optional original reported percent for discrepancy comparison.",
      "items": {
        "$ref": "#/$defs/FieldDensityPoint"
      },
      "maxItems": 300,
      "minItems": 1,
      "title": "Points",
      "type": "array"
    },
    "maximum_dry_density": {
      "description": "Maximum laboratory dry density in the same units as all point densities. Do not substitute wet density.",
      "exclusiveMinimum": 0,
      "maximum": 100000,
      "title": "Maximum Dry Density",
      "type": "number"
    },
    "optimum_moisture_percent": {
      "description": "Laboratory optimum moisture content as percent (9.2 means 9.2%).",
      "maximum": 1000,
      "minimum": 0,
      "title": "Optimum Moisture Percent",
      "type": "number"
    },
    "minimum_compaction_percent": {
      "description": "Required minimum relative compaction from governing specification, percent.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Minimum Compaction Percent",
      "type": "number"
    },
    "moisture_below_optimum_pp": {
      "description": "Allowed moisture decrease below optimum, in percentage points, nonnegative.",
      "maximum": 1000,
      "minimum": 0,
      "title": "Moisture Below Optimum Pp",
      "type": "number"
    },
    "moisture_above_optimum_pp": {
      "description": "Allowed moisture increase above optimum, in percentage points, nonnegative.",
      "maximum": 1000,
      "minimum": 0,
      "title": "Moisture Above Optimum Pp",
      "type": "number"
    },
    "reference_correspondence": {
      "default": "unconfirmed",
      "description": "Caller-established evidence status for this curve versus actually placed material; unconfirmed by default. Use separate calls for different materials. Not inferred by tool.",
      "enum": [
        "confirmed",
        "unconfirmed",
        "mismatch"
      ],
      "title": "Reference Correspondence",
      "type": "string"
    },
    "reference_id": {
      "anyOf": [
        {
          "maxLength": 80,
          "minLength": 1,
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional laboratory curve identifier for traceability.",
      "title": "Reference Id"
    },
    "offset": {
      "default": 0,
      "description": "Zero-based detail offset; summaries always cover all points.",
      "maximum": 300,
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 20,
      "description": "Maximum detailed test rows returned.",
      "maximum": 40,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "points",
    "maximum_dry_density",
    "optimum_moisture_percent",
    "minimum_compaction_percent",
    "moisture_below_optimum_pp",
    "moisture_above_optimum_pp"
  ],
  "title": "check_fill_compaction_input",
  "type": "object"
}
```

## `check_fill_lift_coverage`

- 模块：`tools.engineering.compaction`
- 描述：Check per-lift testing frequency, recorded thickness and equipment passes against explicit specification limits. Do not pool tests across lifts, count retest attempts as new locations, or infer that a logged report proves acceptance. Does not certify spatial coverage, test procedure or engineering release.
- 返回：Required per-lift counts, logged and documented frequency checks, separate thickness/pass/release checks, totals, deficits and missing-evidence counts. Null means insufficient input, not a pass.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "FillLiftRecord": {
      "additionalProperties": false,
      "properties": {
        "lift_id": {
          "description": "Unique lift or independently tested area identifier",
          "maxLength": 80,
          "minLength": 1,
          "title": "Lift Id",
          "type": "string"
        },
        "area": {
          "description": "Placed area, same units as area per test",
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Area",
          "type": "number"
        },
        "logged_test_count": {
          "description": "Number of distinct test locations recorded in placement log; not retest attempts",
          "maximum": 100000,
          "minimum": 0,
          "title": "Logged Test Count",
          "type": "integer"
        },
        "documented_test_count": {
          "anyOf": [
            {
              "maximum": 100000,
              "minimum": 0,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Distinct test locations with actual reports reviewed; null if unknown",
          "title": "Documented Test Count"
        },
        "loose_thickness": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 1e-09,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Recorded loose thickness in caller-selected units; null if unknown",
          "title": "Loose Thickness"
        },
        "roller_passes": {
          "anyOf": [
            {
              "maximum": 10000,
              "minimum": 0,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Recorded coverage passes for specified equipment, null if unknown",
          "title": "Roller Passes"
        },
        "prior_lift_release": {
          "default": "unconfirmed",
          "description": "Evidence of prior lift or subgrade release before placement; independently assessed by caller",
          "enum": [
            "confirmed",
            "unconfirmed",
            "mismatch"
          ],
          "title": "Prior Lift Release",
          "type": "string"
        }
      },
      "required": [
        "lift_id",
        "area",
        "logged_test_count"
      ],
      "title": "FillLiftRecord",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "lifts": {
      "description": "Lift records with area, logged and independently documented distinct test counts, optional thickness, coverage passes and release evidence.",
      "items": {
        "$ref": "#/$defs/FillLiftRecord"
      },
      "maxItems": 200,
      "minItems": 1,
      "title": "Lifts",
      "type": "array"
    },
    "area_per_test": {
      "description": "Maximum area allowed per required test, in same area units as lifts; rounds each lift upward.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Area Per Test",
      "type": "number"
    },
    "minimum_tests_per_lift": {
      "description": "Independent minimum test locations required per lift.",
      "maximum": 100000,
      "minimum": 1,
      "title": "Minimum Tests Per Lift",
      "type": "integer"
    },
    "maximum_loose_thickness": {
      "anyOf": [
        {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional maximum allowed loose thickness in same units as lift records.",
      "title": "Maximum Loose Thickness"
    },
    "minimum_roller_passes": {
      "anyOf": [
        {
          "maximum": 10000,
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional required coverage passes established by a witnessed test strip for the specified equipment.",
      "title": "Minimum Roller Passes"
    },
    "offset": {
      "default": 0,
      "description": "Zero-based detail offset.",
      "maximum": 200,
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 20,
      "description": "Maximum detailed rows returned; totals include all lifts.",
      "maximum": 40,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "lifts",
    "area_per_test",
    "minimum_tests_per_lift"
  ],
  "title": "check_fill_lift_coverage_input",
  "type": "object"
}
```

## `edit_docx_template`

- 模块：`tools.document.template_editor`
- 描述：Fill or revise simple top-level Word template paragraphs by exact original text and block index from read_docx_blocks. Preserve the original document, paragraph styles, layout, untouched runs, headers, footers and tables; replacements inherit the first affected run's formatting. Reject edited rich-content paragraphs rather than destroying fields or drawings. Does not render, sign or certify documents.
- 返回：Destination path, source and output SHA-256, byte count, edited block count and unchanged total body block count. All edits validated before write; no visual layout verification.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "ParagraphEdit": {
      "additionalProperties": false,
      "properties": {
        "block": {
          "description": "One-based top-level body block from read_docx_blocks, not paragraph-only index",
          "maximum": 10000,
          "minimum": 1,
          "title": "Block",
          "type": "integer"
        },
        "expected_text": {
          "description": "Exact full original paragraph text, including tabs and newlines",
          "maxLength": 16000,
          "title": "Expected Text",
          "type": "string"
        },
        "mode": {
          "description": "Replace full paragraph or one unique substring, or append a new plain run",
          "enum": [
            "replace",
            "append"
          ],
          "title": "Mode",
          "type": "string"
        },
        "text": {
          "description": "Replacement or appended content; newlines produce line breaks in same paragraph",
          "maxLength": 16000,
          "title": "Text",
          "type": "string"
        },
        "target": {
          "anyOf": [
            {
              "maxLength": 16000,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Optional unique substring for replace; omit to replace entire paragraph; invalid for append",
          "title": "Target"
        }
      },
      "required": [
        "block",
        "expected_text",
        "mode",
        "text"
      ],
      "title": "ParagraphEdit",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "template_path": {
      "description": "Existing .docx template path in task container; not an Agent-local path.",
      "title": "Template Path",
      "type": "string"
    },
    "output_path": {
      "description": "Separate destination .docx path in task container; parent must exist. Existing destination overwritten only after all edits validate.",
      "title": "Output Path",
      "type": "string"
    },
    "edits": {
      "description": "At most one edit per original block; exact expected full text required. Append preserves labels; replace target must be unique. Newlines become line breaks, not new body blocks. No table or header edits.",
      "items": {
        "$ref": "#/$defs/ParagraphEdit"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Edits",
      "type": "array"
    },
    "expected_sha256": {
      "anyOf": [
        {
          "pattern": "^[0-9a-fA-F]{64}$",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional hash of source bytes to guard against changed template.",
      "title": "Expected Sha256"
    }
  },
  "required": [
    "template_path",
    "output_path",
    "edits"
  ],
  "title": "edit_docx_template_input",
  "type": "object"
}
```

## `assess_les_resolution`

- 模块：`tools.engineering.cfd_review`
- 描述：Calculate heat-release-based plume diameter D-star and LES resolution criteria using caller-supplied limits. Distinguish numerical TKE fraction from evidence of an adequate averaging window and probe location. Do not apply Richardson/GCI to LES or treat resolution as physical validation or a new-run acceptance.
- 返回：D-star in metres, per-grid dimensionless resolution and TKE margins, individual numeric and evidence checks, conditional status. Not a CFD simulation or validation result.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "LESGrid": {
      "additionalProperties": false,
      "properties": {
        "grid_id": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Grid Id",
          "type": "string"
        },
        "cell_size_m": {
          "maximum": 1000000000000.0,
          "minimum": 1e-09,
          "title": "Cell Size M",
          "type": "number"
        },
        "cell_count": {
          "anyOf": [
            {
              "maximum": 1000000000000,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Cell Count"
        },
        "resolved_tke_fraction": {
          "anyOf": [
            {
              "maximum": 1,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Resolved Tke Fraction"
        },
        "tke_window_periods": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Tke Window Periods"
        },
        "probe_in_region": {
          "anyOf": [
            {
              "type": "boolean"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Probe In Region"
        },
        "tke_stationarity_confirmed": {
          "anyOf": [
            {
              "type": "boolean"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Tke Stationarity Confirmed"
        },
        "cell_size_representative": {
          "anyOf": [
            {
              "type": "boolean"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Cell Size Representative"
        }
      },
      "required": [
        "grid_id",
        "cell_size_m"
      ],
      "title": "LESGrid",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "heat_release_w": {
      "description": "Total heat release rate in watts, not fireline intensity per metre.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Heat Release W",
      "type": "number"
    },
    "ambient_density_kg_m3": {
      "description": "Reference ambient density in kg/m3.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Ambient Density Kg M3",
      "type": "number"
    },
    "specific_heat_j_kg_k": {
      "description": "Reference heat capacity in J/(kg K), not kJ/(kg K).",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Specific Heat J Kg K",
      "type": "number"
    },
    "ambient_temperature_k": {
      "description": "Absolute reference temperature in kelvin.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Ambient Temperature K",
      "type": "number"
    },
    "gravity_m_s2": {
      "description": "Gravity in m/s2.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Gravity M S2",
      "type": "number"
    },
    "grids": {
      "description": "Grid identifiers, representative ROI cell sizes, optional cell counts, TKE fractions, averaging window in periods, confirmed probe location in ROI, confirmed statistical stationarity of the TKE window and whether the given cell size represents the ROI. Null evidence flags mean unconfirmed, not pass.",
      "items": {
        "$ref": "#/$defs/LESGrid"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Grids",
      "type": "array"
    },
    "resolution_min": {
      "description": "Inclusive lower D-star/dx bound from governing standard.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Resolution Min",
      "type": "number"
    },
    "resolution_max": {
      "description": "Inclusive upper D-star/dx bound from governing standard.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Resolution Max",
      "type": "number"
    },
    "minimum_resolved_tke_fraction": {
      "description": "Required fraction between zero and one.",
      "maximum": 1,
      "minimum": 0,
      "title": "Minimum Resolved Tke Fraction",
      "type": "number"
    },
    "minimum_tke_window_periods": {
      "description": "Caller-supplied minimum averaging duration measured in periods.",
      "maximum": 1000000000000.0,
      "minimum": 0,
      "title": "Minimum Tke Window Periods",
      "type": "number"
    }
  },
  "required": [
    "heat_release_w",
    "ambient_density_kg_m3",
    "specific_heat_j_kg_k",
    "ambient_temperature_k",
    "gravity_m_s2",
    "grids",
    "resolution_min",
    "resolution_max",
    "minimum_resolved_tke_fraction",
    "minimum_tke_window_periods"
  ],
  "title": "assess_les_resolution_input",
  "type": "object"
}
```

## `derive_plume_time_controls`

- 模块：`tools.engineering.cfd_review`
- 描述：Apply the caller-supplied empirical plume frequency law f = C/sqrt(D), and calculate bounded transient sampling controls. Do not infer a physical period from steady iteration numbers or treat this correlation as proof of convergence. Use an independently reported or measured physical oscillation period/frequency, not an iteration interval.
- 返回：Expected frequency and period, observed comparison with signed and absolute percentage differences, exact maximum write interval, conservative rounded write interval, minimum statistical duration and conditional end time. No solver or steady-state acceptance conclusion.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "diameter_m": {
      "description": "Physical characteristic source diameter in metres, not heat-release-based D-star.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Diameter M",
      "type": "number"
    },
    "frequency_coefficient": {
      "description": "Coefficient C of the governing f = C/sqrt(D) correlation, in Hz times sqrt(m).",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Frequency Coefficient",
      "type": "number"
    },
    "samples_per_period": {
      "description": "Required minimum samples per oscillation period.",
      "maximum": 10000,
      "minimum": 2,
      "title": "Samples Per Period",
      "type": "integer"
    },
    "minimum_periods": {
      "description": "Required number of physical periods in the statistics window.",
      "maximum": 10000,
      "minimum": 1,
      "title": "Minimum Periods",
      "type": "integer"
    },
    "startup_seconds": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Known elapsed physical startup duration from time zero; null means not established, so only the post-startup duration is determined.",
      "title": "Startup Seconds"
    },
    "observed_period_s": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Independently measured or reported physical oscillation period in seconds; mutually exclusive with observed_frequency_hz.",
      "title": "Observed Period S"
    },
    "observed_frequency_hz": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Independently measured or reported physical oscillation frequency in Hz; mutually exclusive with observed_period_s.",
      "title": "Observed Frequency Hz"
    },
    "write_decimal_places": {
      "default": 4,
      "description": "Decimal places for the actual write interval, rounded down to preserve the sampling requirement.",
      "maximum": 9,
      "minimum": 0,
      "title": "Write Decimal Places",
      "type": "integer"
    },
    "end_decimal_places": {
      "default": 2,
      "description": "Decimal places for the minimum duration/end time, rounded up to preserve the required window.",
      "maximum": 9,
      "minimum": 0,
      "title": "End Decimal Places",
      "type": "integer"
    }
  },
  "required": [
    "diameter_m",
    "frequency_coefficient",
    "samples_per_period",
    "minimum_periods"
  ],
  "title": "derive_plume_time_controls_input",
  "type": "object"
}
```

## `project_solver_wallclock`

- 模块：`tools.engineering.cfd_review`
- 描述：Linearly scale an explicitly supplied solver wall-clock projection basis and expose its conditional applicability. A scalar Courant estimate U*dt/dx is a screening calculation, not the actual maximum face-flux Courant number. This tool does not run CFD, predict I/O or certify actual runtime.
- 返回：Per-case and aggregate conditional wall seconds and hours/minutes, assumption statuses, implied average step, ceiling comparison, approximate Courant and margin, prior-attempt cost comparison. Unknown or failed conditions prevent treating the projection as an applicable forecast.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "BasisCondition": {
      "additionalProperties": false,
      "properties": {
        "condition": {
          "maxLength": 160,
          "minLength": 1,
          "title": "Condition",
          "type": "string"
        },
        "status": {
          "enum": [
            "met",
            "not_met",
            "unknown"
          ],
          "title": "Status",
          "type": "string"
        }
      },
      "required": [
        "condition",
        "status"
      ],
      "title": "BasisCondition",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "simulated_duration_s": {
      "description": "Physical simulated duration of one authorized case, seconds including any known startup.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Simulated Duration S",
      "type": "number"
    },
    "case_count": {
      "description": "Number of cases, reported as sum of solver wall times, not concurrent calendar makespan.",
      "maximum": 10000,
      "minimum": 1,
      "title": "Case Count",
      "type": "integer"
    },
    "basis_simulated_duration_s": {
      "description": "Physical simulated duration covered by the reference projection, seconds.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Basis Simulated Duration S",
      "type": "number"
    },
    "basis_wall_seconds": {
      "description": "Reference solver wall time in seconds for that duration.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Basis Wall Seconds",
      "type": "number"
    },
    "conditions": {
      "description": "Every applicability condition stated by the projection basis, with caller-confirmed met/not_met/unknown status.",
      "items": {
        "$ref": "#/$defs/BasisCondition"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Conditions",
      "type": "array"
    },
    "basis_step_count": {
      "anyOf": [
        {
          "maximum": 1000000000000,
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional number of integration steps underlying the reference basis, used to infer average time step.",
      "title": "Basis Step Count"
    },
    "max_delta_t_s": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional prescribed time step ceiling in seconds.",
      "title": "Max Delta T S"
    },
    "velocity_m_s": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional representative local velocity for a scalar Courant estimate; supply together with local_cell_size_m and max_courant.",
      "title": "Velocity M S"
    },
    "local_cell_size_m": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Local cell size in metres for that screening estimate.",
      "title": "Local Cell Size M"
    },
    "max_courant": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Governing Courant ceiling for that screening estimate.",
      "title": "Max Courant"
    },
    "previous_wall_seconds": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional measured earlier attempt wall time, seconds, for conditional cost comparison.",
      "title": "Previous Wall Seconds"
    }
  },
  "required": [
    "simulated_duration_s",
    "case_count",
    "basis_simulated_duration_s",
    "basis_wall_seconds",
    "conditions"
  ],
  "title": "project_solver_wallclock_input",
  "type": "object"
}
```

## `compare_foam_dictionaries`

- 模块：`tools.engineering.foam_dictionary`
- 描述：Compare top-level literal OpenFOAM dictionary entries against a reference plus explicit caller-selected overrides. Does not evaluate includes, variables, macros or code, and does not interpret or compare nested blocks. Intended for simple controlDict time-control audits; not a full OpenFOAM parser.
- 返回：Delivered versus effective reference differences (added, missing, changed), counts, pagination and names of skipped nested blocks. Numeric lexical equivalents compare equal. Never writes or executes dictionary contents.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "delivered_path": {
      "description": "Delivered UTF-8 dictionary in the task container.",
      "title": "Delivered Path",
      "type": "string"
    },
    "reference_path": {
      "description": "Reference UTF-8 dictionary in the task container.",
      "title": "Reference Path",
      "type": "string"
    },
    "overrides": {
      "anyOf": [
        {
          "additionalProperties": {
            "type": "string"
          },
          "maxProperties": 40,
          "type": "object"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional top-level key/value strings to replace or add to the reference; caller must determine governing values, including units and time controls.",
      "title": "Overrides"
    },
    "offset": {
      "default": 0,
      "description": "Zero-based offset into differing entries.",
      "maximum": 200,
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 20,
      "description": "Maximum number of differing entries returned; counts cover all entries.",
      "maximum": 30,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "delivered_path",
    "reference_path"
  ],
  "title": "compare_foam_dictionaries_input",
  "type": "object"
}
```

## `analyze_threshold_crossings`

- 模块：`tools.engineering.validation`
- 描述：Find first inclusive threshold crossings in a sampled CSV time series using piecewise linear interpolation, not the first sample beyond the limit. Compare criteria and interpolate requested raw channels at the earliest crossing. No extrapolation; a criterion already met at the initial sample is left-censored. All selected measurement columns must have the same units. Supports initial hash-comment lines before the header.
- 返回：Each criterion's crossing status, interpolated time and bracketing samples, governing criterion(s), inter-criterion time gaps and requested channel values at governance. Left-censored or missing events are explicitly distinguished; no governing time is invented. Numeric results are accompanied by time and value units.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "ThresholdCriterion": {
      "additionalProperties": false,
      "properties": {
        "criterion_id": {
          "description": "Unique criterion label",
          "maxLength": 100,
          "minLength": 1,
          "title": "Criterion Id",
          "type": "string"
        },
        "column": {
          "description": "CSV measurement column, not an unrelated internal model quantity",
          "maxLength": 100,
          "minLength": 1,
          "title": "Column",
          "type": "string"
        },
        "threshold": {
          "description": "Limit in the measurement units; rise above baseline if baseline is nonzero",
          "maximum": 1000000000000000.0,
          "minimum": -1000000000000000.0,
          "title": "Threshold",
          "type": "number"
        },
        "baseline": {
          "default": 0,
          "description": "Reference value to subtract from raw measurements; zero if already expressed as a rise",
          "maximum": 1000000000000000.0,
          "minimum": -1000000000000000.0,
          "title": "Baseline",
          "type": "number"
        },
        "direction": {
          "default": "above",
          "description": "Inclusive crossing direction: >= or <=",
          "enum": [
            "above",
            "below"
          ],
          "title": "Direction",
          "type": "string"
        }
      },
      "required": [
        "criterion_id",
        "column",
        "threshold"
      ],
      "title": "ThresholdCriterion",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "UTF-8 CSV file path in the task container, at most 1 MiB and 10000 data rows.",
      "title": "Path",
      "type": "string"
    },
    "time_column": {
      "description": "Header of strictly increasing numeric physical time or independent coordinate.",
      "maxLength": 100,
      "minLength": 1,
      "title": "Time Column",
      "type": "string"
    },
    "criteria": {
      "description": "One to eight named criteria, each with measurement column, threshold, reference baseline and crossing direction. Supply governing limits from the applicable source.",
      "items": {
        "$ref": "#/$defs/ThresholdCriterion"
      },
      "maxItems": 8,
      "minItems": 1,
      "title": "Criteria",
      "type": "array"
    },
    "time_unit": {
      "description": "Unit label for the independent coordinate, e.g. min. No automatic conversion.",
      "maxLength": 100,
      "minLength": 1,
      "title": "Time Unit",
      "type": "string"
    },
    "value_unit": {
      "description": "Common measurement unit label, e.g. degC; raw values and differences use this same unit.",
      "maxLength": 100,
      "minLength": 1,
      "title": "Value Unit",
      "type": "string"
    },
    "report_columns": {
      "anyOf": [
        {
          "items": {
            "maxLength": 100,
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 8,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Additional raw measurement columns to interpolate at the governing event, for example a mean and a maximum. At most eight, with pairwise differences reported only for two columns, in second-minus-first order.",
      "title": "Report Columns"
    },
    "time_decimals": {
      "default": 0,
      "description": "Decimal places for separately reported rounded times, using nearest with half-up rounding. Event ordering and differences use unrounded values.",
      "maximum": 6,
      "minimum": 0,
      "title": "Time Decimals",
      "type": "integer"
    }
  },
  "required": [
    "path",
    "time_column",
    "criteria",
    "time_unit",
    "value_unit"
  ],
  "title": "analyze_threshold_crossings_input",
  "type": "object"
}
```

## `calculate_validation_error`

- 模块：`tools.engineering.validation`
- 描述：Compute signed model error S-D, percentage-of-reference acceptance band, and root-sum-square uncertainty for independent absolute components. Compare unrounded values; provide separately rounded reporting values and the inclusive allowable prediction interval. Does not authenticate a test, certify a rating, or establish model validity for other conditions.
- 返回：Ordered S, D, signed E, u_val, absolute and relative error, exact acceptance band, comparisons to both limits, RSS evidence status, permitted prediction interval and inward-rounded grid limits. The primary arithmetic result is not a certification or unqualified validation claim.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "UncertaintyComponent": {
      "additionalProperties": false,
      "properties": {
        "name": {
          "description": "Unique uncertainty component label",
          "maxLength": 100,
          "minLength": 1,
          "title": "Name",
          "type": "string"
        },
        "magnitude": {
          "description": "Nonnegative absolute uncertainty in the comparison unit",
          "maximum": 1000000000000000.0,
          "minimum": 0,
          "title": "Magnitude",
          "type": "number"
        }
      },
      "required": [
        "name",
        "magnitude"
      ],
      "title": "UncertaintyComponent",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "simulation": {
      "description": "Simulation prediction S, in the same units as D.",
      "maximum": 1000000000000000.0,
      "minimum": -1000000000000000.0,
      "title": "Simulation",
      "type": "number"
    },
    "experiment": {
      "description": "Experimental reference D; caller must establish that it is the authorized value of record.",
      "maximum": 1000000000000000.0,
      "minimum": -1000000000000000.0,
      "title": "Experiment",
      "type": "number"
    },
    "unit": {
      "description": "Common unit for S, D, error, uncertainty, and limits.",
      "maxLength": 100,
      "minLength": 1,
      "title": "Unit",
      "type": "string"
    },
    "acceptance_percent": {
      "description": "Inclusive absolute error limit as percent of abs(D), e.g. 10 for 10 percent; caller supplies applicable criterion.",
      "maximum": 100,
      "minimum": 0,
      "title": "Acceptance Percent",
      "type": "number"
    },
    "uncertainty_components": {
      "description": "Nonnegative absolute numerical, input, experimental or other uncertainty magnitudes in the same units, with unique names.",
      "items": {
        "$ref": "#/$defs/UncertaintyComponent"
      },
      "maxItems": 12,
      "minItems": 1,
      "title": "Uncertainty Components",
      "type": "array"
    },
    "independence": {
      "description": "Whether independence of components is confirmed, unknown, or contradicted. RSS is only valid if independent; unknown yields a conditional result, contradicted yields no RSS.",
      "enum": [
        "confirmed",
        "unknown",
        "not_independent"
      ],
      "title": "Independence",
      "type": "string"
    },
    "reporting_decimals": {
      "default": 0,
      "description": "Decimal places for nearest half-up display and largest/smallest representable prediction within the exact primary criterion.",
      "maximum": 6,
      "minimum": 0,
      "title": "Reporting Decimals",
      "type": "integer"
    }
  },
  "required": [
    "simulation",
    "experiment",
    "unit",
    "acceptance_percent",
    "uncertainty_components",
    "independence"
  ],
  "title": "calculate_validation_error_input",
  "type": "object"
}
```

## `calculate_primary_settlement`

- 模块：`tools.engineering.settlement`
- 描述：Calculate one-dimensional primary consolidation by layer using base-10 compression indices. Select the normally consolidated approximation only if justified by the governing record, or explicitly use the recompression/virgin stress-history model. Separately report immediate and primary settlement. No differential settlement, creep, bearing or approval conclusion is inferred.
- 返回：Layer stress ratios, OCR if available, recompression and virgin components, primary sum, total if immediate is supplied, and conditional numeric limit checks. Unknown total is not treated as passing.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "ClayLayer": {
      "additionalProperties": false,
      "properties": {
        "layer_id": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Layer Id",
          "type": "string"
        },
        "thickness": {
          "description": "Compressible thickness in selected length unit",
          "maximum": 1000000000000.0,
          "minimum": 1e-12,
          "title": "Thickness",
          "type": "number"
        },
        "initial_effective_stress": {
          "description": "Initial vertical effective stress at representative depth",
          "maximum": 1000000000000.0,
          "minimum": 1e-12,
          "title": "Initial Effective Stress",
          "type": "number"
        },
        "stress_increase": {
          "description": "Net long-term effective stress increment in same stress units",
          "maximum": 1000000000000.0,
          "minimum": 0,
          "title": "Stress Increase",
          "type": "number"
        },
        "compression_index": {
          "description": "Cc, base-10 virgin compression index",
          "maximum": 10,
          "minimum": 0,
          "title": "Compression Index",
          "type": "number"
        },
        "initial_void_ratio": {
          "description": "Initial void ratio e0",
          "maximum": 10,
          "minimum": 0,
          "title": "Initial Void Ratio",
          "type": "number"
        },
        "preconsolidation_stress": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 1e-12,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Prior maximum effective stress, required for stress-history method",
          "title": "Preconsolidation Stress"
        },
        "recompression_index": {
          "anyOf": [
            {
              "maximum": 10,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Cr, required for stress-history method",
          "title": "Recompression Index"
        }
      },
      "required": [
        "layer_id",
        "thickness",
        "initial_effective_stress",
        "stress_increase",
        "compression_index",
        "initial_void_ratio"
      ],
      "title": "ClayLayer",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "layers": {
      "description": "One to thirty nonoverlapping clay sublayers of a single settlement location; provide representative initial effective stress, stress increment, thickness, Cc and e0. Stress-history method additionally needs preconsolidation stress and Cr.",
      "items": {
        "$ref": "#/$defs/ClayLayer"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Layers",
      "type": "array"
    },
    "length_unit": {
      "description": "Layer thickness unit; results and immediate settlement and limit use inches for ft/in or millimetres for m/mm.",
      "enum": [
        "ft",
        "m",
        "in",
        "mm"
      ],
      "title": "Length Unit",
      "type": "string"
    },
    "stress_unit": {
      "description": "Common effective stress unit for every layer; no stress conversion is performed.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Stress Unit",
      "type": "string"
    },
    "method": {
      "description": "normally_consolidated applies Cc to full increment; stress_history splits the log stress ratio at preconsolidation pressure. Use only the specified design basis.",
      "enum": [
        "normally_consolidated",
        "stress_history"
      ],
      "title": "Method",
      "type": "string"
    },
    "immediate_settlement": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Independent immediate settlement at the same location, in inches (ft/in) or mm (m/mm); omit if unknown, never silently assume zero.",
      "title": "Immediate Settlement"
    },
    "total_settlement_limit": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 1e-12,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Applicable positive total settlement limit, in same output units as immediate settlement. Omit if not established.",
      "title": "Total Settlement Limit"
    }
  },
  "required": [
    "layers",
    "length_unit",
    "stress_unit",
    "method"
  ],
  "title": "calculate_primary_settlement_input",
  "type": "object"
}
```

## `calculate_strain_settlement`

- 模块：`tools.engineering.settlement`
- 描述：Reproduce a supplied Schmertmann-type strain-influence integration: S=C1*C2*q*sum(Iz*dz/Es). Influence factors, moduli and correction factors must come from a justified design basis; no automatic choice of soil model or influence depth.
- 返回：Layer contributions, total influence integral and computed settlement in input and output length units. This calculation alone does not establish long-term serviceability.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "StrainLayer": {
      "additionalProperties": false,
      "properties": {
        "thickness": {
          "description": "Sublayer thickness in length_unit",
          "maximum": 1000000000000.0,
          "minimum": 1e-12,
          "title": "Thickness",
          "type": "number"
        },
        "influence_factor": {
          "description": "Given strain influence factor Iz",
          "maximum": 10,
          "minimum": 0,
          "title": "Influence Factor",
          "type": "number"
        },
        "modulus": {
          "description": "Sublayer modulus in same stress units as net pressure",
          "maximum": 1000000000000.0,
          "minimum": 1e-12,
          "title": "Modulus",
          "type": "number"
        }
      },
      "required": [
        "thickness",
        "influence_factor",
        "modulus"
      ],
      "title": "StrainLayer",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "layers": {
      "description": "Ordered sublayers with thickness, influence factor Iz, and modulus Es, at most 60.",
      "items": {
        "$ref": "#/$defs/StrainLayer"
      },
      "maxItems": 60,
      "minItems": 1,
      "title": "Layers",
      "type": "array"
    },
    "net_pressure": {
      "description": "Net service pressure in same stress units as every modulus.",
      "maximum": 1000000000000.0,
      "minimum": 0,
      "title": "Net Pressure",
      "type": "number"
    },
    "stress_unit": {
      "description": "Common pressure and modulus unit; convert mixed units before calling.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Stress Unit",
      "type": "string"
    },
    "length_unit": {
      "description": "Sublayer thickness unit; output in inches for ft/in and millimetres for m/mm.",
      "enum": [
        "ft",
        "m",
        "in",
        "mm"
      ],
      "title": "Length Unit",
      "type": "string"
    },
    "correction_c1": {
      "description": "Supplied embedment correction factor.",
      "exclusiveMinimum": 0,
      "maximum": 10,
      "title": "Correction C1",
      "type": "number"
    },
    "correction_c2": {
      "description": "Supplied time correction factor.",
      "exclusiveMinimum": 0,
      "maximum": 10,
      "title": "Correction C2",
      "type": "number"
    }
  },
  "required": [
    "layers",
    "net_pressure",
    "stress_unit",
    "length_unit",
    "correction_c1",
    "correction_c2"
  ],
  "title": "calculate_strain_settlement_input",
  "type": "object"
}
```

## `estimate_consolidation_time`

- 模块：`tools.engineering.settlement`
- 描述：Estimate Terzaghi one-dimensional average degree-of-consolidation times for a homogeneous layer under instantaneous constant load. Convert cv explicitly, use Hdr=H or H/2, and standard approximate Tv(U) relations. Do not use elapsed time as proof of settlement completion under staged loading.
- 返回：Drainage path, cv in m²/day and ft²/day, time factor and days/years for each target, optional model-average degree at elapsed time. Assumptions and approximate method stated.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "thickness": {
      "description": "Full compressible layer thickness, not drainage path.",
      "maximum": 1000000000000.0,
      "minimum": 1e-12,
      "title": "Thickness",
      "type": "number"
    },
    "length_unit": {
      "description": "Unit of full layer thickness.",
      "enum": [
        "ft",
        "m",
        "in",
        "mm"
      ],
      "title": "Length Unit",
      "type": "string"
    },
    "cv": {
      "description": "Positive coefficient of consolidation.",
      "maximum": 1000000000000.0,
      "minimum": 1e-12,
      "title": "Cv",
      "type": "number"
    },
    "cv_unit": {
      "description": "Unit of cv; converted to m²/day before calculating time.",
      "enum": [
        "cm2/s",
        "m2/s",
        "ft2/day",
        "m2/day"
      ],
      "title": "Cv Unit",
      "type": "string"
    },
    "drainage": {
      "description": "single for one draining face, double for two draining faces.",
      "enum": [
        "single",
        "double"
      ],
      "title": "Drainage",
      "type": "string"
    },
    "target_percent": {
      "description": "Desired average primary consolidation percentages, 1 to 99.9 inclusive.",
      "items": {
        "maximum": 99.9,
        "minimum": 1,
        "type": "number"
      },
      "maxItems": 12,
      "minItems": 1,
      "title": "Target Percent",
      "type": "array"
    },
    "elapsed_days": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional elapsed days from instantaneous loading; returns model-average degree, not observed settlement.",
      "title": "Elapsed Days"
    }
  },
  "required": [
    "thickness",
    "length_unit",
    "cv",
    "cv_unit",
    "drainage",
    "target_percent"
  ],
  "title": "estimate_consolidation_time_input",
  "type": "object"
}
```

## `summarize_settlement_monitoring`

- 模块：`tools.engineering.settlement`
- 描述：Summarize observed cumulative settlement and interval rates using actual dates. Normalize downward motion to positive and compare equal-count, non-overlapping initial and recent windows for the latest worst downward point. No future projection, stabilization guarantee or adjacent-footing inference.
- 返回：Latest worst downward point(s), latest spread across all measured points (not adjacent differential), latest per-point displacement, initial/recent window rates and recent interval history for the governing point. Rate comparison describes observations only.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "SurveyRound": {
      "additionalProperties": false,
      "properties": {
        "reading_date": {
          "pattern": "^\\d{4}-\\d{2}-\\d{2}$",
          "title": "Reading Date",
          "type": "string"
        },
        "readings": {
          "additionalProperties": {
            "maximum": 1000000000.0,
            "minimum": -1000000000.0,
            "type": "number"
          },
          "maxProperties": 64,
          "minProperties": 1,
          "propertyNames": {
            "maxLength": 80,
            "minLength": 1
          },
          "title": "Readings",
          "type": "object"
        }
      },
      "required": [
        "reading_date",
        "readings"
      ],
      "title": "SurveyRound",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "rounds": {
      "description": "Chronological ISO dates with cumulative readings relative to a common baseline, same set of point IDs in every round (max 64 points and 200 rounds).",
      "items": {
        "$ref": "#/$defs/SurveyRound"
      },
      "maxItems": 200,
      "minItems": 3,
      "title": "Rounds",
      "type": "array"
    },
    "unit": {
      "description": "Common displacement unit, used also for reported rates per day.",
      "enum": [
        "in",
        "mm",
        "ft",
        "m"
      ],
      "title": "Unit",
      "type": "string"
    },
    "downward_sign": {
      "description": "Whether downward motion is negative or positive in the original survey records.",
      "enum": [
        "negative",
        "positive"
      ],
      "title": "Downward Sign",
      "type": "string"
    },
    "window_intervals": {
      "default": 3,
      "description": "Number of intervals in each of initial and recent comparison windows; require at least twice this many intervals.",
      "maximum": 20,
      "minimum": 1,
      "title": "Window Intervals",
      "type": "integer"
    },
    "rate_tolerance": {
      "default": 0,
      "description": "Absolute difference in downward rate per day below or equal to which the tool labels the comparison unchanged; caller supplies appropriate survey resolution criterion.",
      "maximum": 1000000000000.0,
      "minimum": 0,
      "title": "Rate Tolerance",
      "type": "number"
    }
  },
  "required": [
    "rounds",
    "unit",
    "downward_sign"
  ],
  "title": "summarize_settlement_monitoring_input",
  "type": "object"
}
```

## `calculate_footing_bearing`

- 模块：`tools.engineering.foundations`
- 描述：Evaluate drained general bearing-capacity equations using either supplied factors or three centered vertical-load methods (Terzaghi, Meyerhof, Brinch Hansen). Automatic methods use UFC 3-220-20 Tables 5-5, 5-6 and 5-8 with rectangular Terzaghi shape interpolation; use only for level ground and concentric vertical loading. Integrate effective surcharge to footing base and average effective unit weight over one width beneath it, including groundwater and layer boundaries. Select the least net allowable capacity. For level ground and effective footing dimensions; no automatic local shear or layered failure mechanism check.
- 返回：Effective surcharge, average effective unit weight, each method's gross and net ultimate and net allowable pressure, controlling allowable, net applied pressure, and numeric pass flag. Does not certify the selected factors or soil failure model.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "BearingFactors": {
      "additionalProperties": false,
      "properties": {
        "method": {
          "description": "Named independent method, such as Terzaghi, Meyerhof or Hansen",
          "maxLength": 64,
          "minLength": 1,
          "title": "Method",
          "type": "string"
        },
        "nc": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Nc",
          "type": "number"
        },
        "nq": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Nq",
          "type": "number"
        },
        "ngamma": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Ngamma",
          "type": "number"
        },
        "psi_c": {
          "default": 1,
          "description": "Product of applicable cohesion correction factors",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Psi C",
          "type": "number"
        },
        "psi_q": {
          "default": 1,
          "description": "Product of applicable surcharge correction factors",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Psi Q",
          "type": "number"
        },
        "psi_gamma": {
          "default": 1,
          "description": "Product of applicable unit-weight correction factors",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Psi Gamma",
          "type": "number"
        }
      },
      "required": [
        "method",
        "nc",
        "nq",
        "ngamma"
      ],
      "title": "BearingFactors",
      "type": "object"
    },
    "DrainedBearingBasis": {
      "additionalProperties": false,
      "properties": {
        "friction_angle_deg": {
          "exclusiveMinimum": 10,
          "maximum": 45,
          "title": "Friction Angle Deg",
          "type": "number"
        },
        "terzaghi_ngamma": {
          "description": "Terzaghi N_gamma from governing table or justified interpolation",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Terzaghi Ngamma",
          "type": "number"
        }
      },
      "required": [
        "friction_angle_deg",
        "terzaghi_ngamma"
      ],
      "title": "DrainedBearingBasis",
      "type": "object"
    },
    "SoilLayer": {
      "additionalProperties": false,
      "properties": {
        "bottom_depth_ft": {
          "description": "Bottom depth from grade; layers contiguous starting at grade",
          "exclusiveMinimum": 0,
          "maximum": 250,
          "title": "Bottom Depth Ft",
          "type": "number"
        },
        "unit_weight_pcf": {
          "description": "Total unit weight, pcf",
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Unit Weight Pcf",
          "type": "number"
        },
        "modulus_ksf": {
          "description": "Elastic modulus, ksf",
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Modulus Ksf",
          "type": "number"
        },
        "label": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Label",
          "type": "string"
        }
      },
      "required": [
        "bottom_depth_ft",
        "unit_weight_pcf",
        "modulus_ksf",
        "label"
      ],
      "title": "SoilLayer",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "width_ft": {
      "description": "Effective bearing width, ft, no greater than length.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Width Ft",
      "type": "number"
    },
    "length_ft": {
      "description": "Effective bearing length, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Length Ft",
      "type": "number"
    },
    "bearing_depth_ft": {
      "description": "Base depth below grade, ft.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Bearing Depth Ft",
      "type": "number"
    },
    "layers": {
      "description": "Contiguous soil profile covering depth plus width; supply measured unit weights and moduli.",
      "items": {
        "$ref": "#/$defs/SoilLayer"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Layers",
      "type": "array"
    },
    "groundwater_depth_ft": {
      "description": "Groundwater depth below grade, ft; use a sufficiently deep value for dry conditions.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Groundwater Depth Ft",
      "type": "number"
    },
    "cohesion_ksf": {
      "description": "Effective cohesion of the bearing stratum, ksf.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Cohesion Ksf",
      "type": "number"
    },
    "safety_factor": {
      "description": "Required safety factor applied to net ultimate capacity, not gross.",
      "exclusiveMinimum": 1,
      "maximum": 20,
      "title": "Safety Factor",
      "type": "number"
    },
    "net_service_force_kip": {
      "description": "Net vertical service force on the effective area, kip; caller accounts for weight and replaced soil consistently.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Net Service Force Kip",
      "type": "number"
    },
    "water_weight_pcf": {
      "default": 62.4,
      "description": "Water unit weight, pcf.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Water Weight Pcf",
      "type": "number"
    },
    "factors": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/BearingFactors"
          },
          "maxItems": 5,
          "minItems": 1,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional one to five distinct named sets of Nc, Nq, Ngamma and applicable correction products. Supply either factors or drained_basis, not both.",
      "title": "Factors"
    },
    "drained_basis": {
      "anyOf": [
        {
          "$ref": "#/$defs/DrainedBearingBasis"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional automatic three-method calculation for centered vertical loads, actual dimensions, level footing and ground, with supplied friction angle and Terzaghi N_gamma table value."
    }
  },
  "required": [
    "width_ft",
    "length_ft",
    "bearing_depth_ft",
    "layers",
    "groundwater_depth_ft",
    "cohesion_ksf",
    "safety_factor",
    "net_service_force_kip"
  ],
  "title": "calculate_footing_bearing_input",
  "type": "object"
}
```

## `calculate_footing_quantities`

- 模块：`tools.engineering.foundations`
- 描述：Calculate concrete, two-direction steel pay quantity and isolated rectangular excavation with working room and sloping sides. Uses exact prism integration; reports dewatering duration separately because it may be a shared site charge.
- 返回：Concrete and backfill and excavation CY, steel lb, individual item costs, subtotal excluding dewatering and improvement, and dewatering days. Does not account for overlapping excavation or ancillary works.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "width_ft": {
      "description": "Footing width, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Width Ft",
      "type": "number"
    },
    "length_ft": {
      "description": "Footing length, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Length Ft",
      "type": "number"
    },
    "thickness_ft": {
      "description": "Concrete thickness, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Thickness Ft",
      "type": "number"
    },
    "bearing_depth_ft": {
      "description": "Excavation depth to soffit, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Bearing Depth Ft",
      "type": "number"
    },
    "reinforcement_ratio": {
      "description": "Gross steel area ratio per direction, dimensionless.",
      "maximum": 0.1,
      "minimum": 0,
      "title": "Reinforcement Ratio",
      "type": "number"
    },
    "working_room_ft": {
      "description": "Horizontal working room on each side at base, ft.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Working Room Ft",
      "type": "number"
    },
    "slope_start_depth_ft": {
      "description": "Vertical cut depth from grade where sloping becomes required, ft. Above this elevation the excavation remains at the widened plan dimensions.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Slope Start Depth Ft",
      "type": "number"
    },
    "side_slope_hv": {
      "description": "Horizontal expansion per vertical foot of sloping cut; zero for vertical sides.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Side Slope Hv",
      "type": "number"
    },
    "groundwater_depth_ft": {
      "description": "Groundwater depth below grade, ft.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Groundwater Depth Ft",
      "type": "number"
    },
    "dewatering_days_per_ft": {
      "description": "Duration per foot below groundwater, rounded up once.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Dewatering Days Per Ft",
      "type": "number"
    },
    "concrete_rate_per_cy": {
      "description": "Concrete price per cubic yard for selected strength.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Concrete Rate Per Cy",
      "type": "number"
    },
    "steel_rate_per_lb": {
      "description": "Steel price per pound.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Steel Rate Per Lb",
      "type": "number"
    },
    "excavation_rate_per_cy": {
      "description": "Excavation price per cubic yard.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Excavation Rate Per Cy",
      "type": "number"
    },
    "backfill_rate_per_cy": {
      "description": "Backfill price per cubic yard.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Backfill Rate Per Cy",
      "type": "number"
    },
    "steel_unit_weight_pcf": {
      "default": 490,
      "description": "Steel unit weight, lb/ft3.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Steel Unit Weight Pcf",
      "type": "number"
    }
  },
  "required": [
    "width_ft",
    "length_ft",
    "thickness_ft",
    "bearing_depth_ft",
    "reinforcement_ratio",
    "working_room_ft",
    "slope_start_depth_ft",
    "side_slope_hv",
    "groundwater_depth_ft",
    "dewatering_days_per_ft",
    "concrete_rate_per_cy",
    "steel_rate_per_lb",
    "excavation_rate_per_cy",
    "backfill_rate_per_cy"
  ],
  "title": "calculate_footing_quantities_input",
  "type": "object"
}
```

## `calculate_layered_footing_settlement`

- 模块：`tools.engineering.foundations`
- 描述：Calculate layered elastic settlement by 2V:1H stress spreading and midpoint integration. Optional aggregate pier zone replaces upper-zone compression with FHWA GEC13 top-of-pier stress / stiffness and integrates only below it. No presumptive soil modulus or treatment design is inferred.
- 返回：Upper and lower zone settlements in inches, total, conditional limit checks, integration count, and for improved soil replacement ratio, top stress and ideal grid density check. Actual pier layout, bearing, bulging and global stability require separate checks.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "PierZone": {
      "additionalProperties": false,
      "properties": {
        "count": {
          "maximum": 10000,
          "minimum": 1,
          "title": "Count",
          "type": "integer"
        },
        "diameter_ft": {
          "exclusiveMinimum": 0,
          "maximum": 250,
          "title": "Diameter Ft",
          "type": "number"
        },
        "depth_ft": {
          "exclusiveMinimum": 0,
          "maximum": 250,
          "title": "Depth Ft",
          "type": "number"
        },
        "stress_ratio": {
          "maximum": 100,
          "minimum": 1,
          "title": "Stress Ratio",
          "type": "number"
        },
        "stiffness_pci": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Stiffness Pci",
          "type": "number"
        },
        "max_top_stress_psf": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Max Top Stress Psf",
          "type": "number"
        },
        "min_clear_spacing_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Min Clear Spacing Ft",
          "type": "number"
        },
        "grid": {
          "default": "square",
          "enum": [
            "square",
            "triangular"
          ],
          "title": "Grid",
          "type": "string"
        }
      },
      "required": [
        "count",
        "diameter_ft",
        "depth_ft",
        "stress_ratio",
        "stiffness_pci",
        "max_top_stress_psf",
        "min_clear_spacing_ft"
      ],
      "title": "PierZone",
      "type": "object"
    },
    "SoilLayer": {
      "additionalProperties": false,
      "properties": {
        "bottom_depth_ft": {
          "description": "Bottom depth from grade; layers contiguous starting at grade",
          "exclusiveMinimum": 0,
          "maximum": 250,
          "title": "Bottom Depth Ft",
          "type": "number"
        },
        "unit_weight_pcf": {
          "description": "Total unit weight, pcf",
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Unit Weight Pcf",
          "type": "number"
        },
        "modulus_ksf": {
          "description": "Elastic modulus, ksf",
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Modulus Ksf",
          "type": "number"
        },
        "label": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Label",
          "type": "string"
        }
      },
      "required": [
        "bottom_depth_ft",
        "unit_weight_pcf",
        "modulus_ksf",
        "label"
      ],
      "title": "SoilLayer",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "width_ft": {
      "description": "Loaded footing width, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Width Ft",
      "type": "number"
    },
    "length_ft": {
      "description": "Loaded footing length, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Length Ft",
      "type": "number"
    },
    "bearing_depth_ft": {
      "description": "Base depth below grade, ft.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Bearing Depth Ft",
      "type": "number"
    },
    "net_pressure_ksf": {
      "description": "Average applied net pressure, ksf.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Net Pressure Ksf",
      "type": "number"
    },
    "layers": {
      "description": "Soil profile from grade covering base plus full influence depth. Each layer's modulus in ksf.",
      "items": {
        "$ref": "#/$defs/SoilLayer"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Layers",
      "type": "array"
    },
    "influence_depth_ft": {
      "description": "Explicit integration depth below base, ft; use governing criterion (e.g. max(4B,40 ft)).",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Influence Depth Ft",
      "type": "number"
    },
    "step_ft": {
      "description": "Uniform midpoint integration interval in ft; final interval shortened if necessary. At most 10000 intervals.",
      "maximum": 2,
      "minimum": 0.01,
      "title": "Step Ft",
      "type": "number"
    },
    "settlement_limit_in": {
      "anyOf": [
        {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional total settlement limit, inches.",
      "title": "Settlement Limit In"
    },
    "pier_zone": {
      "anyOf": [
        {
          "$ref": "#/$defs/PierZone"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional installed pier count, diameter, depth, stress ratio, stiffness and stress limit. Packing check uses ideal infinite grid area fraction, not an actual edge layout."
    }
  },
  "required": [
    "width_ft",
    "length_ft",
    "bearing_depth_ft",
    "net_pressure_ksf",
    "layers",
    "influence_depth_ft",
    "step_ft"
  ],
  "title": "calculate_layered_footing_settlement_input",
  "type": "object"
}
```

## `check_footing_rc_section`

- 模块：`tools.engineering.foundations`
- 描述：Screen a centered rectangular reinforced concrete footing under uniform upward factored net pressure. Checks cantilever strips, interior column punching at d/2, and singly reinforced rectangular flexure. Shear stress coefficients and reduction factors must be selected by the engineer under the governing criteria; no automatic code compliance, eccentricity, development length or edge-column check.
- 返回：One-way shear and flexure demands per foot in each applicable direction, required gross reinforcement ratio, punching demand/capacity when applicable, and section screening status. A truncated punching perimeter is marked not evaluated, not passed.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "width_ft": {
      "description": "Plan dimension across the supported member, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Width Ft",
      "type": "number"
    },
    "length_ft": {
      "description": "Other plan dimension, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Length Ft",
      "type": "number"
    },
    "loaded_width_ft": {
      "description": "Centered column or wall width, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Loaded Width Ft",
      "type": "number"
    },
    "loaded_length_ft": {
      "description": "Centered column length, ft; for continuous wall use the full footing length.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Loaded Length Ft",
      "type": "number"
    },
    "thickness_in": {
      "description": "Gross section thickness, inches.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Thickness In",
      "type": "number"
    },
    "effective_depth_in": {
      "description": "Effective steel depth, inches; account for actual cover and bars.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Effective Depth In",
      "type": "number"
    },
    "pressure_ksf": {
      "description": "Factored uniform upward net structural pressure, ksf; use applicable strength load combination.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Pressure Ksf",
      "type": "number"
    },
    "concrete_psi": {
      "description": "Specified concrete compressive strength, psi.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Concrete Psi",
      "type": "number"
    },
    "steel_yield_psi": {
      "description": "Reinforcement yield strength, psi.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Steel Yield Psi",
      "type": "number"
    },
    "phi_shear": {
      "description": "Applicable shear resistance factor.",
      "exclusiveMinimum": 0,
      "maximum": 1,
      "title": "Phi Shear",
      "type": "number"
    },
    "phi_flexure": {
      "description": "Applicable flexural resistance factor; verify strain compatibility independently.",
      "exclusiveMinimum": 0,
      "maximum": 1,
      "title": "Phi Flexure",
      "type": "number"
    },
    "one_way_coefficient": {
      "description": "Nominal shear stress coefficient multiplying sqrt(fc in psi), selected for size and reinforcement effects where applicable.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "One Way Coefficient",
      "type": "number"
    },
    "punching_coefficient": {
      "description": "Governing nominal punching shear stress coefficient multiplying sqrt(fc in psi), including aspect ratio and size effects where applicable; unused for walls.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Punching Coefficient",
      "type": "number"
    },
    "min_gross_steel_ratio": {
      "description": "Required minimum gross steel area ratio per direction.",
      "maximum": 0.1,
      "minimum": 0,
      "title": "Min Gross Steel Ratio",
      "type": "number"
    },
    "max_gross_steel_ratio": {
      "description": "Maximum permitted gross steel ratio per direction for this screening model.",
      "exclusiveMinimum": 0,
      "maximum": 0.1,
      "title": "Max Gross Steel Ratio",
      "type": "number"
    },
    "foundation_kind": {
      "description": "interior_column for centered isolated columns or continuous_wall for centered uniform wall strips.",
      "enum": [
        "interior_column",
        "continuous_wall"
      ],
      "title": "Foundation Kind",
      "type": "string"
    }
  },
  "required": [
    "width_ft",
    "length_ft",
    "loaded_width_ft",
    "loaded_length_ft",
    "thickness_in",
    "effective_depth_in",
    "pressure_ksf",
    "concrete_psi",
    "steel_yield_psi",
    "phi_shear",
    "phi_flexure",
    "one_way_coefficient",
    "punching_coefficient",
    "min_gross_steel_ratio",
    "max_gross_steel_ratio",
    "foundation_kind"
  ],
  "title": "check_footing_rc_section_input",
  "type": "object"
}
```

## `check_wall_footing_stability`

- 模块：`tools.engineering.foundations`
- 描述：Check sliding, resultant eccentricity and uplift for separately supplied governing load combinations. Width is in the overturning direction. Forces must include the appropriate effective weights and water effects; passive resistance must be justified independently.
- 返回：Sliding resistance and factor, eccentricity and full-contact edge pressures if applicable, uplift resistance and factor, and individual numeric pass flags. Zero demand gives null factor rather than infinity.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "width_ft": {
      "description": "Footing dimension along overturning axis, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Width Ft",
      "type": "number"
    },
    "length_ft": {
      "description": "Perpendicular dimension, ft.",
      "exclusiveMinimum": 0,
      "maximum": 250,
      "title": "Length Ft",
      "type": "number"
    },
    "sliding_vertical_kip": {
      "description": "Effective compressive reaction in sliding combination, kip.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Sliding Vertical Kip",
      "type": "number"
    },
    "sliding_horizontal_kip": {
      "description": "Magnitude of horizontal demand, kip.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Sliding Horizontal Kip",
      "type": "number"
    },
    "base_friction_angle_deg": {
      "description": "Adopted soil-footing interface friction angle, degrees.",
      "exclusiveMaximum": 60,
      "minimum": 0,
      "title": "Base Friction Angle Deg",
      "type": "number"
    },
    "available_passive_kip": {
      "description": "Available passive resistance before credit reduction, kip.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Available Passive Kip",
      "type": "number"
    },
    "passive_credit_fraction": {
      "description": "Allowed fraction of passive resistance.",
      "maximum": 1,
      "minimum": 0,
      "title": "Passive Credit Fraction",
      "type": "number"
    },
    "overturn_vertical_kip": {
      "description": "Effective vertical force for service resultant, kip.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Overturn Vertical Kip",
      "type": "number"
    },
    "overturn_moment_kipft": {
      "description": "Absolute total moment at bearing surface including lever arms, kip-ft.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Overturn Moment Kipft",
      "type": "number"
    },
    "uplift_demand_kip": {
      "description": "Positive uplift demand, kip.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Uplift Demand Kip",
      "type": "number"
    },
    "resisting_dead_weight_kip": {
      "description": "Sum of resisting unfactored weights and dead reaction, kip; exclude unjustified soil shear.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Resisting Dead Weight Kip",
      "type": "number"
    },
    "uplift_dead_factor": {
      "description": "Applicable multiplier on resisting dead weight.",
      "maximum": 1,
      "minimum": 0,
      "title": "Uplift Dead Factor",
      "type": "number"
    },
    "min_sliding_fs": {
      "description": "Required sliding factor of safety.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Min Sliding Fs",
      "type": "number"
    },
    "min_uplift_fs": {
      "description": "Required uplift factor of safety.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Min Uplift Fs",
      "type": "number"
    },
    "max_eccentricity_fraction": {
      "default": 0.16666666666666666,
      "description": "Allowable e/B, e.g. 1/6 for middle third.",
      "exclusiveMinimum": 0,
      "maximum": 0.5,
      "title": "Max Eccentricity Fraction",
      "type": "number"
    }
  },
  "required": [
    "width_ft",
    "length_ft",
    "sliding_vertical_kip",
    "sliding_horizontal_kip",
    "base_friction_angle_deg",
    "available_passive_kip",
    "passive_credit_fraction",
    "overturn_vertical_kip",
    "overturn_moment_kipft",
    "uplift_demand_kip",
    "resisting_dead_weight_kip",
    "uplift_dead_factor",
    "min_sliding_fs",
    "min_uplift_fs"
  ],
  "title": "check_wall_footing_stability_input",
  "type": "object"
}
```

## `optimize_foundation_program`

- 模块：`tools.optimization.foundation_program`
- 描述：Choose minimum-cost supplied discrete footing candidates with common pad scenarios, adjacent differential settlement constraints, and shared rig mobilization. Dynamic programming on the ordered foundation line, followed by campus DP on improved-pad count. This is not geometry generation, and optimality is limited to explicitly supplied feasible candidates and assumptions.
- 返回：Best supplied alternative per pad and improvement status, selected candidate IDs, individual and shared costs, adjacent distortion, rig assignments, total programme cost and optimality scope. Infeasible or exhausted search is explicitly reported.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Candidate": {
      "additionalProperties": false,
      "properties": {
        "candidate_id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Candidate Id",
          "type": "string"
        },
        "settlement_in": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Settlement In",
          "type": "number"
        },
        "cost": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,14}|(?=[\\d.]{1,19}0*$)\\d{0,14}\\.\\d{0,4}0*$)",
              "type": "string"
            }
          ],
          "description": "Individual fully priced candidate, excluding shared charges",
          "title": "Cost"
        },
        "feasible": {
          "description": "Caller-confirmed satisfaction of all individual hard constraints",
          "title": "Feasible",
          "type": "boolean"
        }
      },
      "required": [
        "candidate_id",
        "settlement_in",
        "cost",
        "feasible"
      ],
      "title": "Candidate",
      "type": "object"
    },
    "Pad": {
      "additionalProperties": false,
      "properties": {
        "pad_id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Pad Id",
          "type": "string"
        },
        "scenarios": {
          "items": {
            "$ref": "#/$defs/Scenario"
          },
          "maxItems": 30,
          "minItems": 1,
          "title": "Scenarios",
          "type": "array"
        }
      },
      "required": [
        "pad_id",
        "scenarios"
      ],
      "title": "Pad",
      "type": "object"
    },
    "Scenario": {
      "additionalProperties": false,
      "properties": {
        "scenario_id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Scenario Id",
          "type": "string"
        },
        "bearing_depth_in": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Bearing Depth In",
          "type": "number"
        },
        "improved": {
          "description": "Whether this scenario consumes one improved-pad slot",
          "title": "Improved",
          "type": "boolean"
        },
        "fixed_cost": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,14}|(?=[\\d.]{1,19}0*$)\\d{0,14}\\.\\d{0,4}0*$)",
              "type": "string"
            }
          ],
          "description": "Shared costs for this pad, excluding rig mobilization; e.g. testing and dewatering",
          "title": "Fixed Cost"
        },
        "units": {
          "items": {
            "$ref": "#/$defs/Unit"
          },
          "maxItems": 20,
          "minItems": 1,
          "title": "Units",
          "type": "array"
        }
      },
      "required": [
        "scenario_id",
        "bearing_depth_in",
        "improved",
        "fixed_cost",
        "units"
      ],
      "title": "Scenario",
      "type": "object"
    },
    "Unit": {
      "additionalProperties": false,
      "properties": {
        "unit_id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Unit Id",
          "type": "string"
        },
        "station_ft": {
          "description": "Along-line coordinate; strictly increasing within scenario",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Station Ft",
          "type": "number"
        },
        "candidates": {
          "items": {
            "$ref": "#/$defs/Candidate"
          },
          "maxItems": 100,
          "minItems": 1,
          "title": "Candidates",
          "type": "array"
        }
      },
      "required": [
        "unit_id",
        "station_ft",
        "candidates"
      ],
      "title": "Unit",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "pads": {
      "description": "Each pad has alternatives representing one common bearing depth and improvement status, shared pad charges and the same ordered foundation IDs and stations. Each candidate needs an ID, computed settlement, cost and verified local feasibility. Up to 4000 candidates overall.",
      "items": {
        "$ref": "#/$defs/Pad"
      },
      "maxItems": 12,
      "minItems": 1,
      "title": "Pads",
      "type": "array"
    },
    "max_angular_distortion": {
      "description": "Allowable adjacent difference in settlement divided by station spacing, same units (e.g. 1/500).",
      "exclusiveMinimum": 0,
      "maximum": 0.1,
      "title": "Max Angular Distortion",
      "type": "number"
    },
    "max_total_settlement_in": {
      "description": "Maximum individual total settlement, inches.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Max Total Settlement In",
      "type": "number"
    },
    "pads_per_rig": {
      "description": "Maximum improved pads served per rig; assumes rigs interchangeable and no other scheduling constraints.",
      "maximum": 12,
      "minimum": 1,
      "title": "Pads Per Rig",
      "type": "integer"
    },
    "mobilisation_cost_per_rig": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,14}|(?=[\\d.]{1,19}0*$)\\d{0,14}\\.\\d{0,4}0*$)",
          "type": "string"
        }
      ],
      "description": "Fixed charge for each whole mobilized rig, in same currency as candidate costs.",
      "title": "Mobilisation Cost Per Rig"
    },
    "transition_budget": {
      "default": 100000,
      "description": "Maximum adjacent candidate pair checks. Exhaustion returns explicit status, never a false optimality or feasibility claim.",
      "maximum": 300000,
      "minimum": 1,
      "title": "Transition Budget",
      "type": "integer"
    }
  },
  "required": [
    "pads",
    "max_angular_distortion",
    "max_total_settlement_in",
    "pads_per_rig",
    "mobilisation_cost_per_rig"
  ],
  "title": "optimize_foundation_program_input",
  "type": "object"
}
```

## `audit_resource_packages`

- 模块：`tools.optimization.resource_programme`
- 描述：Replay a complete fixed-offset work-package programme independently of the scheduling heuristic, checking precedence, release dates, daily resource caps and reservations during idle periods. Missing packages are rejected.
- 返回：Validity for supplied constraints, counts, first 30 violations, resource peaks, activity and reservation finish days. Does not establish engineering compliance beyond supplied constraints.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "programme_path": {
      "description": "Same JSON problem definition as schedule_resource_packages (horizon, capacities, packages with relative activities and reservations, edges).",
      "title": "Programme Path",
      "type": "string"
    },
    "starts_path": {
      "description": "Task JSON file containing package_starts mapping each package ID to an integer start day; may be the planner's full JSON output. All other fields are ignored and recomputed.",
      "title": "Starts Path",
      "type": "string"
    },
    "output_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional distinct task JSON file for complete recomputed activities, daily resources, reservations and violation summary; written even if constraints fail.",
      "title": "Output Path"
    }
  },
  "required": [
    "programme_path",
    "starts_path"
  ],
  "title": "audit_resource_packages_input",
  "type": "object"
}
```

## `schedule_resource_packages`

- 模块：`tools.optimization.resource_programme`
- 描述：Build a complete feasible fixed-offset work-package programme by bounded multi-priority serial scheduling. Daily renewable resources include crane hours, crews, stock, protected zones, and space reserved during idle/cure intervals. Not a global optimizer. All constraints are explicit; no engineering rules are inferred.
- 返回：Status, resource peaks, counts, completion day, budget usage and output reference. Feasible means verified against supplied fixed offsets, edges and resource caps only. No schedule found does not prove infeasibility; no optimality claim.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "programme_path": {
      "description": "Task JSON file: {horizon: integer days, capacities: {resource: daily_limit}, packages: [{id, release?: day, activities: [{id, offset, duration, daily?: {resource: amount_per_day}}], reservations?: [{resource, start, end, amount}]}], edges?: [{before: activity_id, after: activity_id, lag?: nonnegative days}]}. Offsets and reservations are relative to each package start; half-open intervals [start,end). Set daily crane hours to issued total divided by duration. Model curing as explicit offsets and stock during idle periods as reservations; use capacity 1 for exclusive spaces. All IDs unique, package-level dependency graph acyclic. Max 500 activities, 100 packages, 32 resources, 1000 days. Reservations must finish within horizon.",
      "title": "Programme Path",
      "type": "string"
    },
    "output_path": {
      "description": "Distinct task JSON output; complete feasible programme only, with package_starts, activities, reservations, daily_resources and audit summary. No write on failure.",
      "title": "Output Path",
      "type": "string"
    },
    "check_budget": {
      "default": 2000000,
      "description": "Maximum candidate and resource-cell checks, shared across deterministic priority passes.",
      "maximum": 5000000,
      "minimum": 1,
      "title": "Check Budget",
      "type": "integer"
    }
  },
  "required": [
    "programme_path",
    "output_path"
  ],
  "title": "schedule_resource_packages_input",
  "type": "object"
}
```

## `screen_crane_positions`

- 模块：`tools.engineering.temporary_works`
- 描述：Screen crane standing positions against a user-supplied radius/capacity chart and radial exclusion limit for an overhead line. No capacity extrapolation beyond chart maximum; conservative first chart capacity inside minimum radius. Does not replace lift planning or electrical safety controls.
- 返回：Radius, interpolated rated capacity, allowable demarcated radius and feasibility screening for each position, sorted by feasibility then capacity margin. Does not certify actual crane operation.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "ChartPoint": {
      "additionalProperties": false,
      "properties": {
        "radius_ft": {
          "maximum": 1000,
          "minimum": 0.01,
          "title": "Radius Ft",
          "type": "number"
        },
        "capacity_lb": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Capacity Lb",
          "type": "number"
        }
      },
      "required": [
        "radius_ft",
        "capacity_lb"
      ],
      "title": "ChartPoint",
      "type": "object"
    },
    "CranePosition": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "x_ft": {
          "maximum": 10000000.0,
          "minimum": -10000000.0,
          "title": "X Ft",
          "type": "number"
        },
        "y_ft": {
          "maximum": 10000000.0,
          "minimum": -10000000.0,
          "title": "Y Ft",
          "type": "number"
        },
        "max_radius_ft": {
          "maximum": 1000,
          "minimum": 0.01,
          "title": "Max Radius Ft",
          "type": "number"
        },
        "line_distance_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Line Distance Ft",
          "type": "number"
        }
      },
      "required": [
        "id",
        "x_ft",
        "y_ft",
        "max_radius_ft",
        "line_distance_ft"
      ],
      "title": "CranePosition",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "target_x_ft": {
      "description": "Load target x coordinate, feet.",
      "maximum": 10000000.0,
      "minimum": -10000000.0,
      "title": "Target X Ft",
      "type": "number"
    },
    "target_y_ft": {
      "description": "Load target y coordinate, feet.",
      "maximum": 10000000.0,
      "minimum": -10000000.0,
      "title": "Target Y Ft",
      "type": "number"
    },
    "pick_weight_lb": {
      "description": "Complete suspended pick weight including rigging as applicable, lb.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Pick Weight Lb",
      "type": "number"
    },
    "chart": {
      "description": "Capacity versus working radius for the actual crane configuration; unique radii, nonincreasing capacities.",
      "items": {
        "$ref": "#/$defs/ChartPoint"
      },
      "maxItems": 100,
      "minItems": 2,
      "title": "Chart",
      "type": "array"
    },
    "positions": {
      "description": "Candidate crane locations, coordinates, maximum working radius and nearest distance to overhead line, feet.",
      "items": {
        "$ref": "#/$defs/CranePosition"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Positions",
      "type": "array"
    },
    "minimum_approach_ft": {
      "description": "Governing minimum approach clearance, supplied from applicable rules and voltage.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Minimum Approach Ft",
      "type": "number"
    },
    "extra_clearance_ft": {
      "default": 0,
      "description": "Additional margin for hook/load envelope, swing or other uncertainty. Caller must verify the entire working envelope.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Extra Clearance Ft",
      "type": "number"
    }
  },
  "required": [
    "target_x_ft",
    "target_y_ft",
    "pick_weight_lb",
    "chart",
    "positions",
    "minimum_approach_ft"
  ],
  "title": "screen_crane_positions_input",
  "type": "object"
}
```

## `screen_scaffold_options`

- 模块：`tools.engineering.temporary_works`
- 描述：Screen supported scaffold catalogue systems for simplified platform load, leg load, bearing, tie spacing, end overhang and component quantities. Assumes a straight two-leg frame run, uniformly distributed loads, working platforms at caller-selected levels, and guardrails on outer side and ends. Not a qualified scaffold design or complete safety compliance check.
- 返回：Candidate quantities, simplified load and geometry checks, cost and rejected reasons. Does not verify manufacturer-specific assembly, access/fall arrest, tie anchor resistance, full decking, uneven loading, sway or actual site bearing.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "ScaffoldSystem": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "base_width_ft": {
          "maximum": 1000,
          "minimum": 0.01,
          "title": "Base Width Ft",
          "type": "number"
        },
        "bay_length_ft": {
          "maximum": 1000,
          "minimum": 0.01,
          "title": "Bay Length Ft",
          "type": "number"
        },
        "lift_height_ft": {
          "maximum": 1000,
          "minimum": 0.01,
          "title": "Lift Height Ft",
          "type": "number"
        },
        "leg_ultimate_lb": {
          "maximum": 1000000000.0,
          "minimum": 1e-06,
          "title": "Leg Ultimate Lb",
          "type": "number"
        },
        "frame_weight_lb": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Frame Weight Lb",
          "type": "number"
        },
        "frame_cost": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Frame Cost",
          "type": "number"
        }
      },
      "required": [
        "id",
        "base_width_ft",
        "bay_length_ft",
        "lift_height_ft",
        "leg_ultimate_lb",
        "frame_weight_lb",
        "frame_cost"
      ],
      "title": "ScaffoldSystem",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "face_length_ft": {
      "description": "Length of face served, ft.",
      "maximum": 1000,
      "minimum": 0.01,
      "title": "Face Length Ft",
      "type": "number"
    },
    "height_ft": {
      "description": "Required working height above grade, ft.",
      "maximum": 1000,
      "minimum": 0.01,
      "title": "Height Ft",
      "type": "number"
    },
    "systems": {
      "description": "Candidate frames with base width, bay length, lift height, per-leg ultimate resistance, frame weight and cost.",
      "items": {
        "$ref": "#/$defs/ScaffoldSystem"
      },
      "maxItems": 20,
      "minItems": 1,
      "title": "Systems",
      "type": "array"
    },
    "intended_load_per_bay_lb": {
      "description": "Maximum intended live load per bay per loaded platform, lb.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Intended Load Per Bay Lb",
      "type": "number"
    },
    "capacity_factor": {
      "description": "Applicable ultimate/live-load factor (own weight accounted separately).",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Capacity Factor",
      "type": "number"
    },
    "plank_width_in": {
      "description": "Individual plank width, inches.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Plank Width In",
      "type": "number"
    },
    "plank_length_ft": {
      "description": "Individual plank length, ft.",
      "maximum": 1000,
      "minimum": 0.01,
      "title": "Plank Length Ft",
      "type": "number"
    },
    "plank_ultimate_lb": {
      "description": "Applicable ultimate load per plank for candidate spans, lb; caller verifies span rating.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Plank Ultimate Lb",
      "type": "number"
    },
    "plank_weight_lb": {
      "description": "Dead weight per plank, lb.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Plank Weight Lb",
      "type": "number"
    },
    "plank_cost": {
      "description": "Unit plank cost.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Plank Cost",
      "type": "number"
    },
    "min_platform_width_in": {
      "description": "Minimum required platform width, inches.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Min Platform Width In",
      "type": "number"
    },
    "ratio_limit": {
      "description": "Height/base ratio triggering ties.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Ratio Limit",
      "type": "number"
    },
    "narrow_width_ft": {
      "description": "Width boundary for narrow versus wide tie intervals, ft.",
      "maximum": 1000,
      "minimum": 0.01,
      "title": "Narrow Width Ft",
      "type": "number"
    },
    "narrow_tie_interval_ft": {
      "description": "Maximum vertical tie interval for narrow frames, ft.",
      "maximum": 1000,
      "minimum": 0.01,
      "title": "Narrow Tie Interval Ft",
      "type": "number"
    },
    "wide_tie_interval_ft": {
      "description": "Maximum vertical tie interval for wider frames, ft.",
      "maximum": 1000,
      "minimum": 0.01,
      "title": "Wide Tie Interval Ft",
      "type": "number"
    },
    "horizontal_tie_interval_ft": {
      "description": "Maximum horizontal tie interval, ft.",
      "maximum": 1000,
      "minimum": 0.01,
      "title": "Horizontal Tie Interval Ft",
      "type": "number"
    },
    "tie_cost": {
      "description": "Cost per tie.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Tie Cost",
      "type": "number"
    },
    "guardrail_cost": {
      "description": "Cost per guardrail bay/end.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Guardrail Cost",
      "type": "number"
    },
    "platform_levels": {
      "description": "Number of planked levels (working and rest platforms), caller selects required levels.",
      "maximum": 50,
      "minimum": 1,
      "title": "Platform Levels",
      "type": "integer"
    },
    "loaded_platform_levels": {
      "description": "Maximum number of simultaneously loaded platform levels.",
      "maximum": 50,
      "minimum": 1,
      "title": "Loaded Platform Levels",
      "type": "integer"
    },
    "bearing_area_per_leg_sf": {
      "description": "Effective firm bearing/mudsill area per leg, sf.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Bearing Area Per Leg Sf",
      "type": "number"
    },
    "allowable_bearing_psf": {
      "description": "Allowable service ground bearing pressure, psf.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Allowable Bearing Psf",
      "type": "number"
    },
    "front_edge_gap_in": {
      "description": "Actual platform-to-work gap, inches; front guardrails added if exceeding specified limit.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Front Edge Gap In",
      "type": "number"
    },
    "max_front_gap_in": {
      "description": "Gap above which front guardrails are required for this model.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Max Front Gap In",
      "type": "number"
    },
    "guardrail_height_in": {
      "description": "Selected toprail height, inches.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Guardrail Height In",
      "type": "number"
    },
    "min_guardrail_height_in": {
      "description": "Governing minimum toprail height, inches.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Min Guardrail Height In",
      "type": "number"
    },
    "max_guardrail_height_in": {
      "description": "Governing maximum toprail height, inches.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Max Guardrail Height In",
      "type": "number"
    },
    "min_end_overhang_in": {
      "description": "Minimum plank end extension where not restrained, inches.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Min End Overhang In",
      "type": "number"
    },
    "max_end_overhang_in": {
      "description": "Maximum plank end extension where not separately protected, inches.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Max End Overhang In",
      "type": "number"
    },
    "min_overlap_in": {
      "description": "Minimum adjacent plank overlap on bearers, inches.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Min Overlap In",
      "type": "number"
    },
    "end_restraint_confirmed": {
      "default": false,
      "description": "Caller confirms engineered restraint/protection at ends if nominal centered overhang is outside limits.",
      "title": "End Restraint Confirmed",
      "type": "boolean"
    },
    "plank_abutment_support_confirmed": {
      "default": false,
      "description": "Caller confirms adequate separate bearing or approved equivalent when planks abut without overlap.",
      "title": "Plank Abutment Support Confirmed",
      "type": "boolean"
    }
  },
  "required": [
    "face_length_ft",
    "height_ft",
    "systems",
    "intended_load_per_bay_lb",
    "capacity_factor",
    "plank_width_in",
    "plank_length_ft",
    "plank_ultimate_lb",
    "plank_weight_lb",
    "plank_cost",
    "min_platform_width_in",
    "ratio_limit",
    "narrow_width_ft",
    "narrow_tie_interval_ft",
    "wide_tie_interval_ft",
    "horizontal_tie_interval_ft",
    "tie_cost",
    "guardrail_cost",
    "platform_levels",
    "loaded_platform_levels",
    "bearing_area_per_leg_sf",
    "allowable_bearing_psf",
    "front_edge_gap_in",
    "max_front_gap_in",
    "guardrail_height_in",
    "min_guardrail_height_in",
    "max_guardrail_height_in",
    "min_end_overhang_in",
    "max_end_overhang_in",
    "min_overlap_in"
  ],
  "title": "screen_scaffold_options_input",
  "type": "object"
}
```

## `screen_shoring_options`

- 模块：`tools.engineering.temporary_works`
- 描述：Screen square-grid shoring catalogue options by tributary design load, extension and component cost; calculate construction lateral demand and temporary brace count. Area-based post counts are minimum takeoff estimates, not an engineered layout.
- 返回：Load, extension, lateral demand, temporary bracing quantity, reshoring takeoff and cheapest screened candidate; counts and costs are conditional on the supplied load model and catalogue ratings. No final structural certification.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Shore": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "extension_ft": {
          "maximum": 1000,
          "minimum": 0.01,
          "title": "Extension Ft",
          "type": "number"
        },
        "capacity_lb": {
          "maximum": 1000000000.0,
          "minimum": 1e-06,
          "title": "Capacity Lb",
          "type": "number"
        },
        "cost": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Cost",
          "type": "number"
        }
      },
      "required": [
        "id",
        "extension_ft",
        "capacity_lb",
        "cost"
      ],
      "title": "Shore",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "area_sf": {
      "description": "Supported plan area in square feet.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Area Sf",
      "type": "number"
    },
    "clear_height_ft": {
      "description": "Lift base to slab soffit, ft.",
      "maximum": 1000,
      "minimum": 0.01,
      "title": "Clear Height Ft",
      "type": "number"
    },
    "assembly_depth_ft": {
      "description": "Form assembly thickness deducted from clear height, ft.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Assembly Depth Ft",
      "type": "number"
    },
    "slab_weight_psf": {
      "description": "Slab self-weight, lb/sf.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Slab Weight Psf",
      "type": "number"
    },
    "formwork_psf": {
      "description": "Formwork allowance, lb/sf.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Formwork Psf",
      "type": "number"
    },
    "live_load_psf": {
      "description": "Construction live load, lb/sf.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Live Load Psf",
      "type": "number"
    },
    "protective_deck_psf": {
      "description": "Additional protective deck load, lb/sf; zero if not applicable.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Protective Deck Psf",
      "type": "number"
    },
    "wind_exposed_sf": {
      "description": "Exposed area for construction wind, sf.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Wind Exposed Sf",
      "type": "number"
    },
    "wind_psf": {
      "description": "Construction wind pressure, lb/sf.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Wind Psf",
      "type": "number"
    },
    "notional_fraction": {
      "description": "Fraction of total supported vertical load used as lateral demand.",
      "maximum": 1,
      "minimum": 0,
      "title": "Notional Fraction",
      "type": "number"
    },
    "posts": {
      "description": "Candidate shoring posts, IDs, maximum extensions, rated service capacities and unit costs; use only appropriate catalogue components.",
      "items": {
        "$ref": "#/$defs/Shore"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Posts",
      "type": "array"
    },
    "spacings_ft": {
      "description": "Allowed square-grid spacings in ft.",
      "items": {
        "maximum": 1000,
        "minimum": 0.01,
        "type": "number"
      },
      "maxItems": 20,
      "minItems": 1,
      "title": "Spacings Ft",
      "type": "array"
    },
    "brace_capacity_lb": {
      "description": "Applicable design lateral resistance per brace bay in lb (caller must verify load path and resistance basis).",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Brace Capacity Lb",
      "type": "number"
    },
    "brace_cost": {
      "description": "Cost per brace bay.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Brace Cost",
      "type": "number"
    },
    "reshore_spacing_ft": {
      "anyOf": [
        {
          "maximum": 1000,
          "minimum": 0.01,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional separate reshoring grid spacing; does not verify reshore load or removal age.",
      "title": "Reshore Spacing Ft"
    },
    "reshore_unit_cost": {
      "anyOf": [
        {
          "maximum": 1000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional unit price, required if reshoring spacing provided.",
      "title": "Reshore Unit Cost"
    },
    "rectangle_width_ft": {
      "anyOf": [
        {
          "maximum": 1000,
          "minimum": 0.01,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional rectangular slab width for explicit grid count, must be supplied with length and match area within 2%.",
      "title": "Rectangle Width Ft"
    },
    "rectangle_length_ft": {
      "anyOf": [
        {
          "maximum": 1000,
          "minimum": 0.01,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional rectangular slab length. Grid uses ceil(width/spacing)*ceil(length/spacing) tributary cells; actual edge and post layout needs design.",
      "title": "Rectangle Length Ft"
    }
  },
  "required": [
    "area_sf",
    "clear_height_ft",
    "assembly_depth_ft",
    "slab_weight_psf",
    "formwork_psf",
    "live_load_psf",
    "protective_deck_psf",
    "wind_exposed_sf",
    "wind_psf",
    "notional_fraction",
    "posts",
    "spacings_ft",
    "brace_capacity_lb",
    "brace_cost"
  ],
  "title": "screen_shoring_options_input",
  "type": "object"
}
```

## `build_weather_scenarios`

- 模块：`tools.engineering.weather_bins`
- 描述：Build annual dry/wet-bulb bins from NOAA LCD station observations, filtering report types FM-15/FM-16 and selecting one station. Use numeric complete dry/wet pairs, no gap filling; percentile convention is linear interpolation of order statistics. Pressure mean uses numeric station pressure for complete pairs with pressure available.
- 返回：Counts of accepted and rejected observations, wet bulb 1% and 0.4% exceedance, dry bulb 99.6% exceedance, mean station pressure in Pa, output JSON path and bin count. Bin dry midpoint is raised to wet midpoint if needed. No station or weather-design adder is inferred.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "paths": {
      "description": "Distinct UTF-8 LCD CSV paths in the task container, each at most 9.5 MB.",
      "items": {
        "type": "string"
      },
      "maxItems": 5,
      "minItems": 1,
      "title": "Paths",
      "type": "array"
    },
    "station": {
      "description": "Exact station identifier in the STATION field, including leading zeros if present.",
      "title": "Station",
      "type": "string"
    },
    "output_path": {
      "description": "New JSON path in the task container for all scenario bins; must differ from input paths.",
      "title": "Output Path",
      "type": "string"
    },
    "dry_width_f": {
      "default": 5,
      "description": "Dry bulb bin width in degrees F, edges anchored at zero.",
      "exclusiveMinimum": 0,
      "maximum": 30,
      "title": "Dry Width F",
      "type": "number"
    },
    "wet_width_f": {
      "default": 2,
      "description": "Wet bulb bin width in degrees F, edges anchored at zero.",
      "exclusiveMinimum": 0,
      "maximum": 30,
      "title": "Wet Width F",
      "type": "number"
    },
    "annual_hours": {
      "default": 8760,
      "description": "Total representative annual hours after count scaling.",
      "exclusiveMinimum": 0,
      "maximum": 10000,
      "title": "Annual Hours",
      "type": "number"
    },
    "accept_s_flag": {
      "default": false,
      "description": "If true, accept a numeric value followed by the LCD 's' flag; otherwise exclude it. Document this decision.",
      "title": "Accept S Flag",
      "type": "boolean"
    }
  },
  "required": [
    "paths",
    "station",
    "output_path"
  ],
  "title": "build_weather_scenarios_input",
  "type": "object"
}
```

## `read_idf_objects`

- 模块：`tools.engineering.idf_data`
- 描述：Extract named EnergyPlus IDF objects and optionally the three EIR chiller curve references. Preserve ordered fields (including blanks), not a complete IDD validator. Supports literal IDF records, quoted fields and comments; never executes macros or includes.
- 返回：Matched object types, names and ordered fields after the name, missing names, and field count. Duplicate matching object names are rejected rather than arbitrarily selected.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "IDF dataset path in the task container, at most 8 MiB.",
      "title": "Path",
      "type": "string"
    },
    "names": {
      "description": "Exact case-insensitive object names, not object types.",
      "items": {
        "type": "string"
      },
      "maxItems": 12,
      "minItems": 1,
      "title": "Names",
      "type": "array"
    },
    "include_chiller_curves": {
      "default": true,
      "description": "Also retrieve CAPFT, EIRFT and EIRFPLR objects referenced by Chiller:Electric:EIR records.",
      "title": "Include Chiller Curves",
      "type": "boolean"
    }
  },
  "required": [
    "path",
    "names"
  ],
  "title": "read_idf_objects_input",
  "type": "object"
}
```

## `calculate_life_cycle_cost`

- 模块：`tools.engineering.life_cycle`
- 描述：Calculate constant-dollar life-cycle cost using end-of-year recurring costs, delayed occupancy, replacement and straight-line salvage. For published cumulative UPV factors, subtract the construction-period factor from the study-period factor; never shift the published base year.
- 返回：Factors and present values by recurring cost, replacement years and present values, terminal salvage present value, LCC and optional net savings. No discount rates or study periods are inferred.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "RecurringCost": {
      "additionalProperties": false,
      "properties": {
        "name": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Name",
          "type": "string"
        },
        "annual_cost": {
          "maximum": 1000000000000.0,
          "minimum": 0,
          "title": "Annual Cost",
          "type": "number"
        },
        "upv_start": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Upv Start"
        },
        "upv_end": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Upv End"
        },
        "real_escalation": {
          "anyOf": [
            {
              "exclusiveMinimum": -0.95,
              "maximum": 1,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Real Escalation"
        }
      },
      "required": [
        "name",
        "annual_cost"
      ],
      "title": "RecurringCost",
      "type": "object"
    },
    "ReplacementItem": {
      "additionalProperties": false,
      "properties": {
        "name": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Name",
          "type": "string"
        },
        "installed_cost": {
          "maximum": 1000000000000.0,
          "minimum": 0,
          "title": "Installed Cost",
          "type": "number"
        },
        "life_years": {
          "maximum": 100,
          "minimum": 1,
          "title": "Life Years",
          "type": "integer"
        },
        "quantity": {
          "default": 1,
          "maximum": 10000,
          "minimum": 1,
          "title": "Quantity",
          "type": "integer"
        }
      },
      "required": [
        "name",
        "installed_cost",
        "life_years"
      ],
      "title": "ReplacementItem",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "investment": {
      "description": "Initial total installed investment at base date, including all initial equipment and controls.",
      "maximum": 1000000000000.0,
      "minimum": 0,
      "title": "Investment",
      "type": "number"
    },
    "discount_rate": {
      "description": "Real annual discount rate as fraction, not percent.",
      "exclusiveMinimum": -0.95,
      "maximum": 1,
      "title": "Discount Rate",
      "type": "number"
    },
    "construction_years": {
      "description": "Years until beneficial occupancy; first recurring payment is the following year.",
      "maximum": 100,
      "minimum": 0,
      "title": "Construction Years",
      "type": "integer"
    },
    "study_years": {
      "description": "Total study years from base date including construction.",
      "maximum": 100,
      "minimum": 0,
      "title": "Study Years",
      "type": "integer"
    },
    "recurring_costs": {
      "description": "Named base-date annual costs. Supply either both cumulative published factors (upv_start, upv_end) or real_escalation as a fraction (0 for constant real costs), not both. Escalation applies from base date to each end-of-year payment.",
      "items": {
        "$ref": "#/$defs/RecurringCost"
      },
      "maxItems": 20,
      "title": "Recurring Costs",
      "type": "array"
    },
    "replacement_items": {
      "description": "Named equipment groups, constant-dollar installed replacement cost per unit, service life and quantity. Include only equipment whose replacement/salvage is governed by the study rules.",
      "items": {
        "$ref": "#/$defs/ReplacementItem"
      },
      "maxItems": 20,
      "title": "Replacement Items",
      "type": "array"
    },
    "basic_design_lcc": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional independently calculated baseline LCC in the same units and study period.",
      "title": "Basic Design Lcc"
    }
  },
  "required": [
    "investment",
    "discount_rate",
    "construction_years",
    "study_years",
    "recurring_costs",
    "replacement_items"
  ],
  "title": "calculate_life_cycle_cost_input",
  "type": "object"
}
```

## `describe_heat_rejection_model`

- 模块：`tools.engineering.cooling_plant`
- 描述：Return the JSON schema of the bounded steady-state cooling-plant model for simulate_heat_rejection.
- 返回：Model schema including chiller EIR curves, pump, tower candidates, load curve, scenario and sizing point fields. All equipment data and validity limits must be provided by the caller.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {},
  "title": "describe_heat_rejection_model_input",
  "type": "object"
}
```

## `simulate_heat_rejection`

- 模块：`tools.engineering.cooling_plant`
- 描述：Evaluate supplied cooling tower/chiller/pump candidates over annual bins and separate sizing points. Bounded steady-state EIR/YorkCalc screening with a saturated-exit water balance and optional explicit loss factor. This is not a full EnergyPlus simulation or proof of design feasibility. It uses actual WB for outlet temperature and clamps WB and water ratio for correlation evaluation, reporting envelope violations. Complete scenario results are written to JSON, not returned in the model context.
- 返回：Candidate counts, annual energy/water/peak demand summaries, counts of numeric and validity violations, and full JSON output path. Sizing points are excluded from annual rollups. Candidate ordering is not a global optimization. Peak 24h values are worst-bin rates times 1440, not reconstructed calendar days. Missing optional loss-factor outputs are null; zero-load temperature is undefined.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "model_path": {
      "description": "Task JSON file (max 2 MiB). Use describe_heat_rejection_model for full JSON schema: chiller, pump, designs, load_curve, optional scenarios, sizing_points, pressure_pa, loss_factor_per_f. Curve coefficients must come from approved equipment data, in EnergyPlus order and Celsius for temperature curves. York coefficients are 27 terms ordered by liquid/gas exponent, range exponent, then WB exponent. Annual bins use normal staging, sizing points may force chiller/cell counts and full_speed. Loss factor is fraction of circulating flow per degree F, not percent.",
      "title": "Model Path",
      "type": "string"
    },
    "output_path": {
      "description": "New task JSON file for each candidate summary and complete annual rows, distinct from model and weather inputs.",
      "title": "Output Path",
      "type": "string"
    },
    "weather_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional JSON from build_weather_scenarios; supplies scenarios and station pressure if absent in model. Load curve must cover bin dry-bulb midpoints unless hold_load_curve_endpoints is explicitly true, or specify explicit scenario load_tons in model instead. Do not supply both sources of annual scenarios.",
      "title": "Weather Path"
    }
  },
  "required": [
    "model_path",
    "output_path"
  ],
  "title": "simulate_heat_rejection_input",
  "type": "object"
}
```

## `check_cooling_water_cycles`

- 模块：`tools.engineering.cooling_chemistry`
- 描述：Check cycles of concentration using the Practical (Puckorius) Scaling Index, constant circulating alkalinity, and a non-inhibited silica limit. Compute the maximum COC supported by those two limits only; other salts and site constraints must be evaluated separately. Formula pHs=9.3+A+B-C-D, pHeq=1.465 log10(alkalinity)+4.54, PSI=2 pHs-pHeq. B is linearly interpolated, never extrapolated.
- 返回：Interpolated B, calcium hardness, circulating TDS and silica, pHs, pHeq, PSI, limiting cycles for silica and PSI and proposed-cycle checks. No treatment effectiveness or acceptance is inferred outside the stated model.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "makeup_calcium_mg_l": {
      "description": "Dissolved calcium as Ca in makeup water, not total hardness.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Makeup Calcium Mg L",
      "type": "number"
    },
    "makeup_tds_mg_l": {
      "description": "Measured makeup total dissolved solids in mg/L.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Makeup Tds Mg L",
      "type": "number"
    },
    "circulating_alkalinity_mg_l_caco3": {
      "description": "Controlled circulating M-alkalinity as CaCO3, assumed constant at all cycles.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Circulating Alkalinity Mg L Caco3",
      "type": "number"
    },
    "makeup_silica_mg_l": {
      "description": "Dissolved silica concentration using the same basis as silica_limit_mg_l.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Makeup Silica Mg L",
      "type": "number"
    },
    "silica_limit_mg_l": {
      "description": "Applicable maximum circulating silica concentration.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Silica Limit Mg L",
      "type": "number"
    },
    "return_temp_f": {
      "description": "Achieved hot return-water temperature in degrees F.",
      "maximum": 1000000.0,
      "minimum": -1000000.0,
      "title": "Return Temp F",
      "type": "number"
    },
    "temperature_factors": {
      "description": "Applicable table pairs (temperature F, factor B); use governing treatment criteria.",
      "items": {
        "maxItems": 2,
        "minItems": 2,
        "prefixItems": [
          {
            "maximum": 1000000.0,
            "minimum": -1000000.0,
            "type": "number"
          },
          {
            "maximum": 1000000.0,
            "minimum": -1000000.0,
            "type": "number"
          }
        ],
        "type": "array"
      },
      "maxItems": 100,
      "minItems": 2,
      "title": "Temperature Factors",
      "type": "array"
    },
    "minimum_psi": {
      "description": "Lowest warranted PSI for the selected treatment program.",
      "maximum": 1000000.0,
      "minimum": -1000000.0,
      "title": "Minimum Psi",
      "type": "number"
    },
    "cycles": {
      "description": "Proposed cycles of concentration, unrounded.",
      "exclusiveMinimum": 1,
      "maximum": 100,
      "title": "Cycles",
      "type": "number"
    },
    "calcium_conversion": {
      "default": 2.497,
      "description": "Conversion from calcium as Ca to calcium hardness as CaCO3.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Calcium Conversion",
      "type": "number"
    }
  },
  "required": [
    "makeup_calcium_mg_l",
    "makeup_tds_mg_l",
    "circulating_alkalinity_mg_l_caco3",
    "makeup_silica_mg_l",
    "silica_limit_mg_l",
    "return_temp_f",
    "temperature_factors",
    "minimum_psi",
    "cycles"
  ],
  "title": "check_cooling_water_cycles_input",
  "type": "object"
}
```

## `read_eml_message`

- 模块：`tools.document.email_reader`
- 描述：Read a local EML correspondence file, including decoded MIME headers and paginated body. Prefer plain text, fall back to raw HTML without executing or retrieving remote content. Keep quoted correspondence in original order; do not infer authenticity, approval or authority from headers.
- 返回：From, To, Cc, Date, Subject and thread headers, bounded decoded body and continuation, attachment metadata (first 20 or fewer), MIME part and defect counts. No attachments are opened or saved.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "EML path inside the task container; at most 2 MiB.",
      "title": "Path",
      "type": "string"
    },
    "body_offset": {
      "default": 0,
      "description": "Zero-based character offset in the decoded preferred body; use next_body_offset for continuation.",
      "maximum": 2097152,
      "minimum": 0,
      "title": "Body Offset",
      "type": "integer"
    },
    "max_body_chars": {
      "default": 7000,
      "description": "Maximum body characters requested; fewer may fit the total output budget.",
      "maximum": 10000,
      "minimum": 100,
      "title": "Max Body Chars",
      "type": "integer"
    }
  },
  "required": [
    "path"
  ],
  "title": "read_eml_message_input",
  "type": "object"
}
```

## `check_frontage_canopy`

- 模块：`tools.engineering.landscape`
- 描述：Check street tree counts per independently measured frontage, rounding each requirement up before summing. Separately check a shade-area target using caller-provided canopy diameters or externally measured canopy area. Numeric counts alone do not prove feasible planting locations or regulatory approval.
- 返回：Per-frontage requirement, count, deficit and surplus; summed required counts, total local deficit, and independent shade calculation/status. Missing shade evidence is not reported as a pass.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "CanopyGroup": {
      "additionalProperties": false,
      "properties": {
        "group_id": {
          "description": "Unique tree species or diameter group",
          "maxLength": 64,
          "minLength": 1,
          "title": "Group Id",
          "type": "string"
        },
        "count": {
          "description": "Number of trees counted in this shade calculation",
          "maximum": 1000000,
          "minimum": 0,
          "title": "Count",
          "type": "integer"
        },
        "diameter": {
          "description": "Projected canopy diameter at the specified design age, in same length units as streetscape area",
          "maximum": 1000000000.0,
          "minimum": 1e-06,
          "title": "Diameter",
          "type": "number"
        }
      },
      "required": [
        "group_id",
        "count",
        "diameter"
      ],
      "title": "CanopyGroup",
      "type": "object"
    },
    "Frontage": {
      "additionalProperties": false,
      "properties": {
        "frontage_id": {
          "description": "Unique independently measured frontage ID",
          "maxLength": 64,
          "minLength": 1,
          "title": "Frontage Id",
          "type": "string"
        },
        "length": {
          "description": "Actual frontage length, same length unit as spacing",
          "maximum": 1000000000.0,
          "minimum": 1e-06,
          "title": "Length",
          "type": "number"
        },
        "spacing": {
          "description": "Maximum length per required tree under caller-selected canopy tier",
          "maximum": 1000000000.0,
          "minimum": 1e-06,
          "title": "Spacing",
          "type": "number"
        },
        "eligible_tree_count": {
          "description": "Only trees eligible for this frontage requirement, not park or accent trees unless expressly eligible",
          "maximum": 1000000,
          "minimum": 0,
          "title": "Eligible Tree Count",
          "type": "integer"
        }
      },
      "required": [
        "frontage_id",
        "length",
        "spacing",
        "eligible_tree_count"
      ],
      "title": "Frontage",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "frontages": {
      "description": "Actual frontage lengths, applicable length per tree, and eligible tree counts. Use consistent length units and separate independently rounded frontages.",
      "items": {
        "$ref": "#/$defs/Frontage"
      },
      "maxItems": 40,
      "minItems": 1,
      "title": "Frontages",
      "type": "array"
    },
    "streetscape_area": {
      "anyOf": [
        {
          "maximum": 1000000000.0,
          "minimum": 1e-06,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Denominator area in squared length units; null if not established.",
      "title": "Streetscape Area"
    },
    "canopy_groups": {
      "default": [],
      "description": "Optional eligible canopy diameter/count groups, at the same design age. Circular areas are summed without overlap correction or clipping.",
      "items": {
        "$ref": "#/$defs/CanopyGroup"
      },
      "maxItems": 40,
      "title": "Canopy Groups",
      "type": "array"
    },
    "shade_target_percent": {
      "anyOf": [
        {
          "maximum": 100,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Independent percentage shade target; null if no target provided.",
      "title": "Shade Target Percent"
    },
    "canopy_age_years": {
      "anyOf": [
        {
          "maximum": 100,
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Design age of canopy diameters or measured canopy area; required for shade comparison.",
      "title": "Canopy Age Years"
    },
    "measured_canopy_area": {
      "anyOf": [
        {
          "maximum": 1000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional externally measured canopy area in squared length units, instead of circular sum; caller must establish accepted measurement method.",
      "title": "Measured Canopy Area"
    }
  },
  "required": [
    "frontages"
  ],
  "title": "check_frontage_canopy_input",
  "type": "object"
}
```

## `compare_landscape_water_demand`

- 模块：`tools.engineering.landscape`
- 描述：Compare annual irrigation demand for two explicit landscape scenarios. Separate area-based gross application from per-tree allowances; preserve all other lines explicitly in each scenario. Use unrounded Decimal totals and do not silently change turf to drip irrigation or assume a tree count revision covers other landscape changes.
- 返回：Both scenario component and total annual demands in acre-feet, annual gallons, signed change and percentage change, and optional allocation check. No conclusion on legal turf classification or utility approval.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "AreaWaterUse": {
      "additionalProperties": false,
      "properties": {
        "item_id": {
          "description": "Unique area-based irrigation line item",
          "maxLength": 64,
          "minLength": 1,
          "title": "Item Id",
          "type": "string"
        },
        "area_sf": {
          "description": "Actual irrigated footprint in square feet",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Area Sf",
          "type": "number"
        },
        "depth_ft_per_year": {
          "description": "Gross annual applied irrigation depth in feet, including any required efficiency adjustment",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Depth Ft Per Year",
          "type": "number"
        }
      },
      "required": [
        "item_id",
        "area_sf",
        "depth_ft_per_year"
      ],
      "title": "AreaWaterUse",
      "type": "object"
    },
    "CountWaterUse": {
      "additionalProperties": false,
      "properties": {
        "item_id": {
          "description": "Unique count-based irrigation line item",
          "maxLength": 64,
          "minLength": 1,
          "title": "Item Id",
          "type": "string"
        },
        "count": {
          "description": "Number of trees or other individually rated plants",
          "maximum": 1000000,
          "minimum": 0,
          "title": "Count",
          "type": "integer"
        },
        "gallons_per_item_year": {
          "description": "Gross US gallons per item per year",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Gallons Per Item Year",
          "type": "number"
        }
      },
      "required": [
        "item_id",
        "count",
        "gallons_per_item_year"
      ],
      "title": "CountWaterUse",
      "type": "object"
    },
    "IrrigationScenario": {
      "additionalProperties": false,
      "properties": {
        "scenario_id": {
          "description": "Scenario identifier",
          "maxLength": 64,
          "minLength": 1,
          "title": "Scenario Id",
          "type": "string"
        },
        "area_items": {
          "description": "Nonoverlapping area-based gross application lines",
          "items": {
            "$ref": "#/$defs/AreaWaterUse"
          },
          "maxItems": 20,
          "title": "Area Items",
          "type": "array"
        },
        "count_items": {
          "description": "Separately rated tree or plant count lines",
          "items": {
            "$ref": "#/$defs/CountWaterUse"
          },
          "maxItems": 20,
          "title": "Count Items",
          "type": "array"
        }
      },
      "required": [
        "scenario_id"
      ],
      "title": "IrrigationScenario",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "baseline": {
      "$ref": "#/$defs/IrrigationScenario",
      "description": "Existing irrigated areas with gross depth and separate per-item water allowances."
    },
    "revised": {
      "$ref": "#/$defs/IrrigationScenario",
      "description": "Revised areas and counts, including unchanged items; do not double count irrigated footprints or tree allowances."
    },
    "gallons_per_acre_foot": {
      "default": 325851,
      "description": "US gallons per acre-foot conversion used by the project calculation basis; default 325851.",
      "maximum": 1000000000.0,
      "minimum": 1e-06,
      "title": "Gallons Per Acre Foot",
      "type": "number"
    },
    "annual_limit_acre_feet": {
      "anyOf": [
        {
          "maximum": 1000000000.0,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional documented annual water allocation, in acre-feet/year. Null if unknown.",
      "title": "Annual Limit Acre Feet"
    }
  },
  "required": [
    "baseline",
    "revised"
  ],
  "title": "compare_landscape_water_demand_input",
  "type": "object"
}
```

## `compare_les_ambient_basis`

- 模块：`tools.engineering.les_ambient`
- 描述：Compare D-star and D-star/dx for explicit reference and alternative ambient states at unchanged heat release, gravity and cell size. Use measured/specified density or derive density from absolute pressure and temperature with an ideal-gas approximation. At constant dry-air pressure and cp, rho*T is constant, so a temperature change alone does not change D-star when density is updated consistently. Never infer site pressure, humidity or actual CFD boundary conditions from a location name.
- 返回：Reference and alternative density, rho*cp*T product, D-star, resolution index, numeric band results, signed percentage changes and optional archived-value discrepancy. All scenarios are sensitivity calculations, not evidence of the actual solver inputs or approval.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "AmbientState": {
      "additionalProperties": false,
      "properties": {
        "state_id": {
          "maxLength": 80,
          "minLength": 1,
          "title": "State Id",
          "type": "string"
        },
        "temperature_k": {
          "maximum": 450,
          "minimum": 150,
          "title": "Temperature K",
          "type": "number"
        },
        "specific_heat_j_kg_k": {
          "maximum": 10000,
          "minimum": 100,
          "title": "Specific Heat J Kg K",
          "type": "number"
        },
        "density_kg_m3": {
          "anyOf": [
            {
              "maximum": 20,
              "minimum": 1e-09,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Density Kg M3"
        },
        "pressure_pa": {
          "anyOf": [
            {
              "maximum": 300000,
              "minimum": 1e-09,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Pressure Pa"
        },
        "vapor_partial_pressure_pa": {
          "anyOf": [
            {
              "maximum": 100000,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Vapor Partial Pressure Pa"
        }
      },
      "required": [
        "state_id",
        "temperature_k",
        "specific_heat_j_kg_k"
      ],
      "title": "AmbientState",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "heat_release_w": {
      "description": "Total heat release in watts, not fireline intensity per metre.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Heat Release W",
      "type": "number"
    },
    "gravity_m_s2": {
      "description": "Gravity in m/s2.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Gravity M S2",
      "type": "number"
    },
    "cell_size_m": {
      "description": "Same representative cell edge length in metres for all cases; caller must justify ROI representativeness separately.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Cell Size M",
      "type": "number"
    },
    "reference": {
      "$ref": "#/$defs/AmbientState",
      "description": "Reference state ID, absolute temperature in K, specific heat in J/(kg K), and exactly one of density in kg/m3 or absolute pressure in Pa. Optional water-vapor partial pressure in Pa with pressure mode; omitted means dry-air approximation."
    },
    "scenarios": {
      "description": "Alternative states with the same explicit fields as reference. Use labeled conditional cases when site density or pressure is not known; no automatic site-state inference or cp correction.",
      "items": {
        "$ref": "#/$defs/AmbientState"
      },
      "maxItems": 20,
      "minItems": 1,
      "title": "Scenarios",
      "type": "array"
    },
    "resolution_min": {
      "description": "Inclusive lower numeric resolution band limit from governing procedure.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Resolution Min",
      "type": "number"
    },
    "resolution_max": {
      "description": "Inclusive upper numeric resolution band limit from governing procedure.",
      "maximum": 1000000000000.0,
      "minimum": 1e-09,
      "title": "Resolution Max",
      "type": "number"
    },
    "reported_reference_diameter_m": {
      "anyOf": [
        {
          "maximum": 1000000000000.0,
          "minimum": 1e-09,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional archived D-star for arithmetic cross-check, not used in recomputation.",
      "title": "Reported Reference Diameter M"
    }
  },
  "required": [
    "heat_release_w",
    "gravity_m_s2",
    "cell_size_m",
    "reference",
    "scenarios",
    "resolution_min",
    "resolution_max"
  ],
  "title": "compare_les_ambient_basis_input",
  "type": "object"
}
```

## `calculate_cable_heat_balance`

- 模块：`tools.engineering.cable_thermal`
- 描述：Calculate per-conductor ampacity under explicit raceway, buried duct or solar-exposed tray heat models; cap by supplied termination rating. Duct mutual rise and tray total current-carrying conductor count must describe the complete proposed installation, not the individual circuit alone. No regulatory tables or automatic material eligibility.
- 返回：Uncapped and termination-capped ampacity, adjusted resistance, external temperature rise and thermal components. Nonpositive thermal headroom yields zero ampacity, not a feasible design. Caller checks permitted model and all other constraints.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "CableHeatCase": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "installation": {
          "enum": [
            "raceway",
            "duct",
            "tray"
          ],
          "title": "Installation",
          "type": "string"
        },
        "ambient_c": {
          "maximum": 250,
          "minimum": -100,
          "title": "Ambient C",
          "type": "number"
        },
        "conductor_temp_c": {
          "maximum": 250,
          "minimum": -100,
          "title": "Conductor Temp C",
          "type": "number"
        },
        "terminal_ampacity_a": {
          "description": "Uncorrected applicable catalog ampacity at governing termination temperature",
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Terminal Ampacity A",
          "type": "number"
        },
        "ccc": {
          "maximum": 200,
          "minimum": 1,
          "title": "Ccc",
          "type": "integer"
        },
        "resistance_75_ohm_per_kft": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Resistance 75 Ohm Per Kft",
          "type": "number"
        },
        "resistance_temp_coefficient": {
          "maximum": 0.02,
          "minimum": 0,
          "title": "Resistance Temp Coefficient",
          "type": "number"
        },
        "raceway_reference_ampacity_a": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 1e-08,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Raceway Reference Ampacity A"
        },
        "reference_ambient_c": {
          "default": 30,
          "maximum": 250,
          "minimum": -100,
          "title": "Reference Ambient C",
          "type": "number"
        },
        "reference_ccc": {
          "default": 3,
          "maximum": 200,
          "minimum": 1,
          "title": "Reference Ccc",
          "type": "integer"
        },
        "geometry": {
          "anyOf": [
            {
              "$ref": "#/$defs/ThermalGeometry"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "mutual_rise_k": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Mutual Rise K",
          "type": "number"
        },
        "tray_diameter_m": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 1e-08,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Tray Diameter M"
        },
        "tray_total_ccc": {
          "anyOf": [
            {
              "maximum": 200,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Tray Total Ccc"
        },
        "film_coefficient_w_m2_k": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 1e-08,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Film Coefficient W M2 K"
        },
        "solar_w_m2": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Solar W M2",
          "type": "number"
        },
        "solar_absorptivity": {
          "default": 0,
          "maximum": 1,
          "minimum": 0,
          "title": "Solar Absorptivity",
          "type": "number"
        },
        "tray_group_coefficient": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Tray Group Coefficient",
          "type": "number"
        }
      },
      "required": [
        "id",
        "installation",
        "ambient_c",
        "conductor_temp_c",
        "terminal_ampacity_a",
        "ccc",
        "resistance_75_ohm_per_kft",
        "resistance_temp_coefficient"
      ],
      "title": "CableHeatCase",
      "type": "object"
    },
    "ThermalGeometry": {
      "additionalProperties": false,
      "properties": {
        "conductor_diameter_m": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Conductor Diameter M",
          "type": "number"
        },
        "insulated_diameter_m": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Insulated Diameter M",
          "type": "number"
        },
        "duct_inside_m": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Duct Inside M",
          "type": "number"
        },
        "duct_outside_m": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Duct Outside M",
          "type": "number"
        },
        "bank_centre_depth_m": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Bank Centre Depth M",
          "type": "number"
        },
        "envelope_width_m": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Envelope Width M",
          "type": "number"
        },
        "envelope_height_m": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Envelope Height M",
          "type": "number"
        },
        "insulation_resistivity": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Insulation Resistivity",
          "type": "number"
        },
        "duct_resistivity": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Duct Resistivity",
          "type": "number"
        },
        "earth_resistivity": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Earth Resistivity",
          "type": "number"
        },
        "encasement_resistivity": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Encasement Resistivity",
          "type": "number"
        },
        "air_resistance_k_m_w": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Air Resistance K M W",
          "type": "number"
        }
      },
      "required": [
        "conductor_diameter_m",
        "insulated_diameter_m",
        "duct_inside_m",
        "duct_outside_m",
        "bank_centre_depth_m",
        "envelope_width_m",
        "envelope_height_m",
        "insulation_resistivity",
        "duct_resistivity",
        "earth_resistivity",
        "encasement_resistivity",
        "air_resistance_k_m_w"
      ],
      "title": "ThermalGeometry",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "cases": {
      "description": "Up to 40 cases with AC resistance at 75 C, temperature coefficient, actual ambient, conductor temperature, CCC and uncorrected termination ampacity. Raceway uses supplied reference ampacity and ambient/CCC; duct uses metre geometry, thermal resistivities and mutual temperature rise from actual load; tray uses insulated diameter, film coefficient, shared total CCC, solar irradiance and absorptivity, and grouping coefficient. All constants supplied from design basis.",
      "items": {
        "$ref": "#/$defs/CableHeatCase"
      },
      "maxItems": 40,
      "minItems": 1,
      "title": "Cases",
      "type": "array"
    }
  },
  "required": [
    "cases"
  ],
  "title": "calculate_cable_heat_balance_input",
  "type": "object"
}
```

## `calculate_duct_mutual_heating`

- 模块：`tools.engineering.cable_thermal`
- 描述：Compute mutual temperature rise of ducts using the half-space image-distance logarithmic model, excluding self-heating. Each occupied duct carries its actual operating current per set, not rated ampacity. Reserved ducts cannot be assigned new loads; their existing heat, if known, may be included explicitly.
- 返回：Per-duct watts per metre and mutual temperature rise in K, including reserved positions for diagnostics. Geometry, source currents and reservation assumptions remain caller responsibilities.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Duct": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "x_m": {
          "maximum": 100,
          "minimum": -100,
          "title": "X M",
          "type": "number"
        },
        "depth_m": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Depth M",
          "type": "number"
        },
        "reserved": {
          "default": false,
          "title": "Reserved",
          "type": "boolean"
        },
        "operating_current_a": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Operating Current A",
          "type": "number"
        },
        "ccc": {
          "default": 3,
          "maximum": 50,
          "minimum": 1,
          "title": "Ccc",
          "type": "integer"
        },
        "resistance_ohm_per_kft_at_tc": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Resistance Ohm Per Kft At Tc",
          "type": "number"
        }
      },
      "required": [
        "id",
        "x_m",
        "depth_m"
      ],
      "title": "Duct",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "ducts": {
      "description": "Unique duct IDs, horizontal centres and positive depths in metres, reservation status, actual per-set operating current, current-carrying conductor count, and AC resistance at calculation conductor temperature in ohm/kft. Set current zero only for truly unloaded ducts or an explicit unloaded-reserve assumption.",
      "items": {
        "$ref": "#/$defs/Duct"
      },
      "maxItems": 64,
      "minItems": 1,
      "title": "Ducts",
      "type": "array"
    },
    "earth_resistivity_k_m_w": {
      "description": "Thermal resistivity of surrounding medium in K m/W.",
      "maximum": 1000000000.0,
      "minimum": 1e-08,
      "title": "Earth Resistivity K M W",
      "type": "number"
    },
    "load_factor": {
      "default": 1.0,
      "description": "Multiplier of mutual heat in the supplied formulation, not a current multiplier. Use 1 for full load factor.",
      "maximum": 1,
      "minimum": 0,
      "title": "Load Factor",
      "type": "number"
    }
  },
  "required": [
    "ducts",
    "earth_resistivity_k_m_w"
  ],
  "title": "calculate_duct_mutual_heating_input",
  "type": "object"
}
```

## `screen_cable_candidates`

- 模块：`tools.engineering.cable_options`
- 描述：Screen explicit conductor/parallel-set candidates using supplied corrected ampacity, voltage-drop load, impedance, material/termination limits, proportional copper EGC upsizing, fill/jam ratio and installed prices. Raceway selects the smallest permitted size at or above reference, duct uses exactly one supplied existing duct size, tray reports total outside diameters. Does not calculate thermal coupling or upstream voltage budget; caller must verify each complete assignment. No built-in code table.
- 返回：Feasible candidate count, rejection counts, cost-sorted paginated rows with ampacity, VD, EGC, conduit, fill, tray diameter sum, wire length and material/labor cost components before any campus discount. No cumulative VD, coupled thermal or code approval claim.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Candidate": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "wire": {
          "$ref": "#/$defs/Wire"
        },
        "material": {
          "enum": [
            "CU",
            "AL"
          ],
          "title": "Material",
          "type": "string"
        },
        "sets": {
          "maximum": 32,
          "minimum": 1,
          "title": "Sets",
          "type": "integer"
        },
        "corrected_ampacity_a": {
          "description": "Per set after actual heat balance and termination cap, not total",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Corrected Ampacity A",
          "type": "number"
        },
        "resistance_ohm_per_kft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Resistance Ohm Per Kft",
          "type": "number"
        },
        "reactance_ohm_per_kft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Reactance Ohm Per Kft",
          "type": "number"
        },
        "reference_raceway_in": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Reference Raceway In",
          "type": "number"
        },
        "termination_per_set_end": {
          "$ref": "#/$defs/Price"
        },
        "ampacity_baseline_cmil": {
          "description": "Smallest admissible ampacity-only phase size for this comparison, established separately",
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Ampacity Baseline Cmil",
          "type": "number"
        }
      },
      "required": [
        "id",
        "wire",
        "material",
        "sets",
        "corrected_ampacity_a",
        "resistance_ohm_per_kft",
        "reactance_ohm_per_kft",
        "termination_per_set_end",
        "ampacity_baseline_cmil"
      ],
      "title": "Candidate",
      "type": "object"
    },
    "Circuit": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "installation": {
          "enum": [
            "raceway",
            "duct",
            "tray"
          ],
          "title": "Installation",
          "type": "string"
        },
        "length_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Length Ft",
          "type": "number"
        },
        "voltage_v": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Voltage V",
          "type": "number"
        },
        "phases": {
          "enum": [
            1,
            3
          ],
          "title": "Phases",
          "type": "integer"
        },
        "power_factor": {
          "exclusiveMinimum": 0,
          "maximum": 1,
          "title": "Power Factor",
          "type": "number"
        },
        "design_current_a": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Design Current A",
          "type": "number"
        },
        "vd_current_a": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Vd Current A",
          "type": "number"
        },
        "max_vd_pct": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Max Vd Pct",
          "type": "number"
        },
        "full_size_wires_per_set": {
          "maximum": 20,
          "minimum": 1,
          "title": "Full Size Wires Per Set",
          "type": "integer"
        },
        "egc_baseline_cmil": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Egc Baseline Cmil",
          "type": "number"
        },
        "max_sets": {
          "maximum": 32,
          "minimum": 1,
          "title": "Max Sets",
          "type": "integer"
        },
        "min_phase_cmil": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Min Phase Cmil",
          "type": "number"
        },
        "max_phase_cmil": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Max Phase Cmil",
          "type": "number"
        },
        "min_parallel_cmil": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Min Parallel Cmil",
          "type": "number"
        },
        "allowed_materials": {
          "items": {
            "enum": [
              "CU",
              "AL"
            ],
            "type": "string"
          },
          "maxItems": 2,
          "minItems": 1,
          "title": "Allowed Materials",
          "type": "array"
        },
        "max_fill_pct": {
          "default": 40,
          "exclusiveMinimum": 0,
          "maximum": 100,
          "title": "Max Fill Pct",
          "type": "number"
        },
        "jam_ratio_exclusion": {
          "anyOf": [
            {
              "maxItems": 2,
              "minItems": 2,
              "prefixItems": [
                {
                  "maximum": 1000000000.0,
                  "minimum": 1e-08,
                  "type": "number"
                },
                {
                  "maximum": 1000000000.0,
                  "minimum": 1e-08,
                  "type": "number"
                }
              ],
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Jam Ratio Exclusion"
        }
      },
      "required": [
        "id",
        "installation",
        "length_ft",
        "voltage_v",
        "phases",
        "power_factor",
        "design_current_a",
        "vd_current_a",
        "max_vd_pct",
        "full_size_wires_per_set",
        "egc_baseline_cmil",
        "max_sets",
        "min_phase_cmil",
        "max_phase_cmil",
        "min_parallel_cmil",
        "allowed_materials"
      ],
      "title": "Circuit",
      "type": "object"
    },
    "Price": {
      "additionalProperties": false,
      "properties": {
        "material": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Material",
          "type": "number"
        },
        "labor": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Labor",
          "type": "number"
        }
      },
      "required": [
        "material",
        "labor"
      ],
      "title": "Price",
      "type": "object"
    },
    "Raceway": {
      "additionalProperties": false,
      "properties": {
        "trade_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Trade In",
          "type": "number"
        },
        "inside_diameter_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Inside Diameter In",
          "type": "number"
        },
        "area_in2": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Area In2",
          "type": "number"
        },
        "per_ft": {
          "$ref": "#/$defs/Price"
        }
      },
      "required": [
        "trade_in",
        "inside_diameter_in",
        "area_in2",
        "per_ft"
      ],
      "title": "Raceway",
      "type": "object"
    },
    "Wire": {
      "additionalProperties": false,
      "properties": {
        "size": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Size",
          "type": "string"
        },
        "cmil": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Cmil",
          "type": "number"
        },
        "od_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-08,
          "title": "Od In",
          "type": "number"
        },
        "per_ft": {
          "$ref": "#/$defs/Price"
        }
      },
      "required": [
        "size",
        "cmil",
        "od_in",
        "per_ft"
      ],
      "title": "Wire",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "circuit": {
      "$ref": "#/$defs/Circuit",
      "description": "Circuit design current and separate VD current, voltage and phase count, length including allowances, full-size wire count (including neutral if installed), allowed sizes/materials/sets, base copper EGC circular mils from applicable code, fill and optional jam exclusion interval. Set max_sets to physical terminal limit or smaller."
    },
    "candidates": {
      "description": "Each candidate has actual per-set corrected ampacity, number of sets, phase-wire geometry and per-foot material/labor price, impedance, reference raceway, per-set per-end termination price covering that set, and the independently established ampacity-only baseline phase circular mils. For proportional EGC use the baseline required by the adopted rule, not a guessed value.",
      "items": {
        "$ref": "#/$defs/Candidate"
      },
      "maxItems": 250,
      "minItems": 1,
      "title": "Candidates",
      "type": "array"
    },
    "grounding_catalog": {
      "description": "Copper grounding conductor size, circular mils, insulated outside diameter and unit material/labor price. Exactly one EGC per set is assumed.",
      "items": {
        "$ref": "#/$defs/Wire"
      },
      "maxItems": 40,
      "minItems": 1,
      "title": "Grounding Catalog",
      "type": "array"
    },
    "raceways": {
      "description": "Permitted raceway catalog with internal area/diameter and material/labor per-foot price. For duct supply one existing duct geometry with zero price; tray requires an empty list. Raceway uses reference size or larger. Jam check applies when total wire count is three, using phase-wire OD as the supplied model.",
      "items": {
        "$ref": "#/$defs/Raceway"
      },
      "maxItems": 40,
      "title": "Raceways",
      "type": "array"
    },
    "offset": {
      "default": 0,
      "description": "Offset into feasible candidates sorted by undiscounted installed cost.",
      "maximum": 250,
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 10,
      "description": "Maximum candidate rows returned, capped at 20 to bound context.",
      "maximum": 20,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "circuit",
    "candidates",
    "grounding_catalog",
    "raceways"
  ],
  "title": "screen_cable_candidates_input",
  "type": "object"
}
```

## `optimize_cable_program`

- 模块：`tools.optimization.cable_program`
- 描述：Minimize installed cost of discrete candidate groups under shared additive limits, distinct-size standardization and an all-conductor quantity discount. Exactly one choice per group; combine thermally coupled circuits and duct assignments into a single composite group with verified internal feasibility. Model each cumulative voltage-drop path as a separate additive limit, adding upstream contribution to every dependent path (omit upstream contributions where reset is required). Model tray total OD, duct exclusivity and other additive limits explicitly. No automatic electrical constraint inference or nonlinear thermal search. Bounded branch-and-bound with an optimistic discounted lower bound; never reports optimality when budget exhausted.
- 返回：Status, selected IDs, total resource usage, distinct sizes, conductor and other costs, length, discount and final cost as decimal strings, lower bound, and search count. Optimality only within supplied choices; exhausted without an incumbent is not infeasibility.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "Choice": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "feasible": {
          "description": "Verified local feasibility, including any thermal coupling within a composite choice",
          "title": "Feasible",
          "type": "boolean"
        },
        "conductor_cost": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,12}|(?=[\\d.]{1,25}0*$)\\d{0,12}\\.\\d{0,12}0*$)",
              "type": "string"
            }
          ],
          "title": "Conductor Cost"
        },
        "other_cost": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,12}|(?=[\\d.]{1,25}0*$)\\d{0,12}\\.\\d{0,12}0*$)",
              "type": "string"
            }
          ],
          "title": "Other Cost"
        },
        "conductor_length": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,12}|(?=[\\d.]{1,25}0*$)\\d{0,12}\\.\\d{0,12}0*$)",
              "type": "string"
            }
          ],
          "title": "Conductor Length"
        },
        "resources": {
          "additionalProperties": {
            "anyOf": [
              {
                "maximum": 1000000000000.0,
                "minimum": 0.0,
                "type": "number"
              },
              {
                "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,12}|(?=[\\d.]{1,25}0*$)\\d{0,12}\\.\\d{0,12}0*$)",
                "type": "string"
              }
            ]
          },
          "description": "Additive usage under named limits; e.g. VD contributions to each affected load path, tray width, duct occupancy",
          "maxProperties": 100,
          "propertyNames": {
            "maxLength": 64,
            "minLength": 1
          },
          "title": "Resources",
          "type": "object"
        },
        "size_keys": {
          "description": "Distinct standardized sizes counted by the governing rule; exclude sizes exempt from limit",
          "items": {
            "maxLength": 64,
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 30,
          "title": "Size Keys",
          "type": "array"
        }
      },
      "required": [
        "id",
        "feasible",
        "conductor_cost",
        "other_cost",
        "conductor_length"
      ],
      "title": "Choice",
      "type": "object"
    },
    "Group": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "choices": {
          "items": {
            "$ref": "#/$defs/Choice"
          },
          "maxItems": 300,
          "minItems": 1,
          "title": "Choices",
          "type": "array"
        }
      },
      "required": [
        "id",
        "choices"
      ],
      "title": "Group",
      "type": "object"
    },
    "Programme": {
      "additionalProperties": false,
      "properties": {
        "groups": {
          "items": {
            "$ref": "#/$defs/Group"
          },
          "maxItems": 64,
          "minItems": 1,
          "title": "Groups",
          "type": "array"
        },
        "resource_limits": {
          "additionalProperties": {
            "anyOf": [
              {
                "maximum": 1000000000000.0,
                "minimum": 0.0,
                "type": "number"
              },
              {
                "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,12}|(?=[\\d.]{1,25}0*$)\\d{0,12}\\.\\d{0,12}0*$)",
                "type": "string"
              }
            ]
          },
          "maxProperties": 100,
          "propertyNames": {
            "maxLength": 64,
            "minLength": 1
          },
          "title": "Resource Limits",
          "type": "object"
        },
        "max_distinct_sizes": {
          "maximum": 100,
          "minimum": 0,
          "title": "Max Distinct Sizes",
          "type": "integer"
        },
        "discount_length_threshold": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,12}|(?=[\\d.]{1,25}0*$)\\d{0,12}\\.\\d{0,12}0*$)",
              "type": "string"
            }
          ],
          "title": "Discount Length Threshold"
        },
        "conductor_discount_fraction": {
          "anyOf": [
            {
              "exclusiveMaximum": 1.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,2}|(?=[\\d.]{1,13}0*$)\\d{0,2}\\.\\d{0,10}0*$)",
              "type": "string"
            }
          ],
          "title": "Conductor Discount Fraction"
        }
      },
      "required": [
        "groups",
        "max_distinct_sizes",
        "discount_length_threshold",
        "conductor_discount_fraction"
      ],
      "title": "Programme",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "programme": {
      "anyOf": [
        {
          "$ref": "#/$defs/Programme"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Inline model with groups of locally verified choices, each containing conductor cost, other cost, total conductor length, named resource usage, and counted size keys; resource_limits, max_distinct_sizes, discount_length_threshold and conductor_discount_fraction at programme level. Include composite choices for coupled systems. Decimal quantities can be supplied as JSON numbers or strings; nonnegative only, at most 12 decimal places. Use exactly one input source."
    },
    "programme_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Alternative task JSON file with the same schema, max 2 MiB. Up to 5000 choices across 64 groups and 100 shared limits. Round resource contributions conservatively if needed; no implicit tolerance.",
      "title": "Programme Path"
    },
    "search_budget": {
      "default": 100000,
      "description": "Maximum candidate transitions, 1 to 300000; bounded search returns best verified incumbent if any, even without proof of optimality.",
      "maximum": 300000,
      "minimum": 1,
      "title": "Search Budget",
      "type": "integer"
    }
  },
  "title": "optimize_cable_program_input",
  "type": "object"
}
```

## `write_dxf_schedule`

- 模块：`tools.cad_bim.dxf_table`
- 描述：Generate a simple DXF model-space contract schedule from a CSV, preserving column order and one TEXT entity per row. Includes title/project/sheet identification, horizontal row rules and optional abbreviation notes. No drawing template, paper-space viewport or plotting certification; caller reviews fit and applicable drawing standards.
- 返回：Destination, data row and column count, bytes written. Uses existing ezdxf dependency; inspect generated sheet before issue.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "csv_path": {
      "description": "Task CSV path, UTF-8, header and 1–500 data rows, 60 columns maximum, 1 MiB input. Cells must be single-line and <=250 characters.",
      "title": "Csv Path",
      "type": "string"
    },
    "output_path": {
      "description": "Distinct destination task DXF path, overwrites only after validation and generation.",
      "title": "Output Path",
      "type": "string"
    },
    "title": {
      "description": "Drawing title.",
      "maxLength": 160,
      "minLength": 1,
      "title": "Title",
      "type": "string"
    },
    "project": {
      "description": "Project identifier.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Project",
      "type": "string"
    },
    "sheet": {
      "description": "Sheet identifier.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Sheet",
      "type": "string"
    },
    "notes": {
      "default": [],
      "description": "Optional abbreviation legend or notes below schedule, up to 30 single lines.",
      "items": {
        "maxLength": 250,
        "type": "string"
      },
      "maxItems": 30,
      "title": "Notes",
      "type": "array"
    },
    "text_height_mm": {
      "default": 2.5,
      "description": "Model-space text height in millimetres; drawing units mm. Table width follows contents.",
      "maximum": 20,
      "minimum": 0.5,
      "title": "Text Height Mm",
      "type": "number"
    }
  },
  "required": [
    "csv_path",
    "output_path",
    "title",
    "project",
    "sheet"
  ],
  "title": "write_dxf_schedule_input",
  "type": "object"
}
```

## `calculate_cable_pull`

- 模块：`tools.engineering.mv_conveyance`
- 描述：Evaluate a three-single-conductor cable pull in both directions with a straight friction and bend capstan model. Conduit configuration and weight correction depend on local inside diameter. Non-conduit roller sections use unit weight correction and T/R at bends. Only the supplied horizontal-equivalent model is calculated; vertical gravity, dynamic loads, intermediate pulling equipment and different cable arrangements require separate evaluation.
- 返回：Forward and reverse peak tension and sidewall pressure, preferred lower-tension direction, geometry and reel checks, feasible directions and per-section details for preferred direction. No approval of actual pulling operations.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "PullSection": {
      "additionalProperties": false,
      "properties": {
        "kind": {
          "enum": [
            "straight",
            "bend"
          ],
          "title": "Kind",
          "type": "string"
        },
        "friction": {
          "maximum": 1,
          "minimum": 0,
          "title": "Friction",
          "type": "number"
        },
        "conduit_id_in": {
          "anyOf": [
            {
              "exclusiveMinimum": 0,
              "maximum": 1000000000.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Conduit Id In"
        },
        "length_ft": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Length Ft",
          "type": "number"
        },
        "angle_deg": {
          "default": 0,
          "maximum": 180,
          "minimum": 0,
          "title": "Angle Deg",
          "type": "number"
        },
        "radius_ft": {
          "anyOf": [
            {
              "exclusiveMinimum": 0,
              "maximum": 1000000000.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Radius Ft"
        }
      },
      "required": [
        "kind",
        "friction"
      ],
      "title": "PullSection",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "sections": {
      "description": "Ordered sections from source to destination, with friction and local conduit inside diameter (null for rollers). Straight length or bend angle and inside bend radius, not both. Straight lengths must exclude bend arcs. Include terminal elbows explicitly if applicable.",
      "items": {
        "$ref": "#/$defs/PullSection"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Sections",
      "type": "array"
    },
    "cable_od_in": {
      "description": "Outside diameter of one cable, inches.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Cable Od In",
      "type": "number"
    },
    "single_cable_weight_lb_ft": {
      "description": "Weight of one cable in lb/ft.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Single Cable Weight Lb Ft",
      "type": "number"
    },
    "conductor_cmil": {
      "description": "Cross section of one conductor in circular mils.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Conductor Cmil",
      "type": "number"
    },
    "tension_per_cmil": {
      "description": "Manufacturer pulling eye coefficient in lb/cmil.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Tension Per Cmil",
      "type": "number"
    },
    "effective_conductors": {
      "description": "Effective number of conductors sharing tension per manufacturer.",
      "maximum": 3,
      "minimum": 1,
      "title": "Effective Conductors",
      "type": "integer"
    },
    "tension_cap_lb": {
      "description": "Absolute manufacturer tension cap in lb.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Tension Cap Lb",
      "type": "number"
    },
    "sidewall_limit_lb_ft": {
      "description": "Approved sidewall pressure limit in lb/ft, not superseded catalogue limit.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Sidewall Limit Lb Ft",
      "type": "number"
    },
    "feed_tension_lb": {
      "description": "Reel feed-in tension at start of either direction.",
      "maximum": 1000000000.0,
      "minimum": 0,
      "title": "Feed Tension Lb",
      "type": "number"
    },
    "min_bend_radius_in": {
      "description": "Manufacturer minimum bend radius in inches.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Min Bend Radius In",
      "type": "number"
    },
    "reel_length_ft": {
      "description": "Maximum continuous shipping length of one set in ft; include additional cable allowance separately.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Reel Length Ft",
      "type": "number"
    },
    "max_fill_pct": {
      "default": 40,
      "description": "Allowed aggregate cable cross-sectional fill percent.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Max Fill Pct",
      "type": "number"
    },
    "jam_band": {
      "default": [
        2.8,
        3.2
      ],
      "description": "Inclusive forbidden conduit-to-cable diameter ratio interval; caller sets applicable rule.",
      "maxItems": 2,
      "minItems": 2,
      "prefixItems": [
        {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "type": "number"
        },
        {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "type": "number"
        }
      ],
      "title": "Jam Band",
      "type": "array"
    },
    "configuration_cutoff": {
      "default": 2.8,
      "description": "Ratio below which triangular rather than cradled weight correction applies.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Configuration Cutoff",
      "type": "number"
    }
  },
  "required": [
    "sections",
    "cable_od_in",
    "single_cable_weight_lb_ft",
    "conductor_cmil",
    "tension_per_cmil",
    "effective_conductors",
    "tension_cap_lb",
    "sidewall_limit_lb_ft",
    "feed_tension_lb",
    "min_bend_radius_in",
    "reel_length_ft"
  ],
  "title": "calculate_cable_pull_input",
  "type": "object"
}
```

## `calculate_trench_takeoff`

- 模块：`tools.engineering.mv_conveyance`
- 描述：Calculate uniform trench cross-section quantities, including concrete net of ducts, sand, excavation, backfill, reinforcement, spacers, pavement, dewatering and shield lengths. Shared physical quantities are allocated equally to each participating circuit. Caller must split routes wherever geometry, pavement, protection, groundwater or sharing changes. Does not select regulatory requirements or model manholes and bores.
- 返回：Allocated physical quantities per segment and totals, unallocated cross-section dimensions, protection and unknown-groundwater flags. Volumes in cubic yards, pavement in square yards, reinforcement in pounds, lengths in feet. Does not certify soil type, stability or compliance.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "Trench": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "method": {
          "enum": [
            "encased",
            "unencased",
            "direct_burial"
          ],
          "title": "Method",
          "type": "string"
        },
        "length_ft": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Length Ft",
          "type": "number"
        },
        "cover_in": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Cover In",
          "type": "number"
        },
        "duct_rows": {
          "default": 1,
          "maximum": 20,
          "minimum": 1,
          "title": "Duct Rows",
          "type": "integer"
        },
        "duct_cols": {
          "default": 1,
          "maximum": 20,
          "minimum": 1,
          "title": "Duct Cols",
          "type": "integer"
        },
        "duct_od_in": {
          "anyOf": [
            {
              "exclusiveMinimum": 0,
              "maximum": 1000000000.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Duct Od In"
        },
        "cable_od_in": {
          "anyOf": [
            {
              "exclusiveMinimum": 0,
              "maximum": 1000000000.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Cable Od In"
        },
        "shares": {
          "default": 1,
          "maximum": 100,
          "minimum": 1,
          "title": "Shares",
          "type": "integer"
        },
        "pavement_length_ft": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Pavement Length Ft",
          "type": "number"
        },
        "protection": {
          "default": "none",
          "enum": [
            "none",
            "slope",
            "box"
          ],
          "title": "Protection",
          "type": "string"
        },
        "slope_h_per_v": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Slope H Per V",
          "type": "number"
        },
        "groundwater_depth_ft": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Groundwater Depth Ft"
        },
        "reinforced": {
          "default": false,
          "title": "Reinforced",
          "type": "boolean"
        }
      },
      "required": [
        "id",
        "method",
        "length_ft",
        "cover_in"
      ],
      "title": "Trench",
      "type": "object"
    },
    "TrenchBasis": {
      "additionalProperties": false,
      "properties": {
        "duct_gap_in": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Duct Gap In",
          "type": "number"
        },
        "encasement_margin_in": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Encasement Margin In",
          "type": "number"
        },
        "working_margin_in": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Working Margin In",
          "type": "number"
        },
        "bedding_in": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Bedding In",
          "type": "number"
        },
        "sand_cover_in": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Sand Cover In",
          "type": "number"
        },
        "db_width_in": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Db Width In",
          "type": "number"
        },
        "db_height_factor": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Db Height Factor",
          "type": "number"
        },
        "protection_depth_ft": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Protection Depth Ft",
          "type": "number"
        },
        "pavement_extra_width_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Pavement Extra Width Ft",
          "type": "number"
        },
        "spacer_interval_ft": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Spacer Interval Ft",
          "type": "number"
        },
        "tie_interval_ft": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Tie Interval Ft",
          "type": "number"
        },
        "tie_inset_in": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Tie Inset In",
          "type": "number"
        },
        "narrow_bars": {
          "maximum": 50,
          "minimum": 0,
          "title": "Narrow Bars",
          "type": "integer"
        },
        "wide_bars": {
          "maximum": 50,
          "minimum": 0,
          "title": "Wide Bars",
          "type": "integer"
        },
        "wide_threshold_in": {
          "exclusiveMinimum": 0,
          "maximum": 1000000000.0,
          "title": "Wide Threshold In",
          "type": "number"
        },
        "bar_weight_lb_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Bar Weight Lb Ft",
          "type": "number"
        },
        "tie_weight_lb_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Tie Weight Lb Ft",
          "type": "number"
        }
      },
      "required": [
        "duct_gap_in",
        "encasement_margin_in",
        "working_margin_in",
        "bedding_in",
        "sand_cover_in",
        "db_width_in",
        "db_height_factor",
        "protection_depth_ft",
        "pavement_extra_width_ft",
        "spacer_interval_ft",
        "tie_interval_ft",
        "tie_inset_in",
        "narrow_bars",
        "wide_bars",
        "wide_threshold_in",
        "bar_weight_lb_ft",
        "tie_weight_lb_ft"
      ],
      "title": "TrenchBasis",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "segments": {
      "description": "Unique uniform trench segments with length, cover, duct array or direct-buried cable diameter, shared item count, pavement length, protection, groundwater depth (null unknown), reinforcement flag. Slope is horizontal per vertical. For direct burial, trench excavation volume is diagnostic; separate linear trenching length is returned.",
      "items": {
        "$ref": "#/$defs/Trench"
      },
      "maxItems": 20,
      "minItems": 1,
      "title": "Segments",
      "type": "array"
    },
    "basis": {
      "$ref": "#/$defs/TrenchBasis",
      "description": "Explicit geometric, protection and estimating constants; dimensions in inches or feet as named, weights in lb/ft. Sand cover is above and below cable/duct envelope; unencased duct sand also includes bedding. No embedded project standards."
    }
  },
  "required": [
    "segments",
    "basis"
  ],
  "title": "calculate_trench_takeoff_input",
  "type": "object"
}
```

## `lookup_discrete_xlsx`

- 模块：`tools.document.table_lookup`
- 描述：Read a bounded worksheet table and select exact categorical matches plus independent next-higher or next-lower numeric axes. Suitable for manufacturer tables forbidding interpolation. No extrapolation above the maximum for next-higher or below minimum for next-lower; missing combinations and duplicate matching records are reported rather than guessed.
- 返回：Per-query selected axes, source row and values or missing, ambiguous or out-of-range status. No implicit correction multipliers, interpolation or engineering decisions.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "Lookup": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 100,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "exact": {
          "additionalProperties": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "integer"
              },
              {
                "type": "number"
              }
            ]
          },
          "maxProperties": 10,
          "propertyNames": {
            "maxLength": 100,
            "minLength": 1
          },
          "title": "Exact",
          "type": "object"
        },
        "next_higher": {
          "additionalProperties": {
            "type": "number"
          },
          "maxProperties": 10,
          "propertyNames": {
            "maxLength": 100,
            "minLength": 1
          },
          "title": "Next Higher",
          "type": "object"
        },
        "next_lower": {
          "additionalProperties": {
            "type": "number"
          },
          "maxProperties": 10,
          "propertyNames": {
            "maxLength": 100,
            "minLength": 1
          },
          "title": "Next Lower",
          "type": "object"
        }
      },
      "required": [
        "id"
      ],
      "title": "Lookup",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task-container XLSX path; formulas are read from cached values only.",
      "title": "Path",
      "type": "string"
    },
    "sheet": {
      "description": "Exact sheet name.",
      "maxLength": 100,
      "minLength": 1,
      "title": "Sheet",
      "type": "string"
    },
    "header_row": {
      "description": "One-based row containing unique column labels.",
      "maximum": 10000,
      "minimum": 1,
      "title": "Header Row",
      "type": "integer"
    },
    "queries": {
      "description": "Up to 40 queries, each with an ID, exact selectors and numeric axes with the required rounding direction. Use explicit manufacturer selection policy; text categories match exactly, including case.",
      "items": {
        "$ref": "#/$defs/Lookup"
      },
      "maxItems": 40,
      "minItems": 1,
      "title": "Queries",
      "type": "array"
    },
    "value_columns": {
      "description": "Columns to return from the matched record.",
      "items": {
        "maxLength": 100,
        "minLength": 1,
        "type": "string"
      },
      "maxItems": 12,
      "minItems": 1,
      "title": "Value Columns",
      "type": "array"
    },
    "end_row": {
      "anyOf": [
        {
          "maximum": 20000,
          "minimum": 2,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Inclusive last data row; defaults to worksheet-reported last row. Exclude footer notes.",
      "title": "End Row"
    }
  },
  "required": [
    "path",
    "sheet",
    "header_row",
    "queries",
    "value_columns"
  ],
  "title": "lookup_discrete_xlsx_input",
  "type": "object"
}
```

## `calculate_construction_rollup`

- 模块：`tools.engineering.construction_cost`
- 描述：Compute sequential construction estimate markups, weighted profit and graduated surety premium. Bond is calculated on the selected programme's total before bond, then the same effective bond rate applies to every alternative. SIOH is calculated on contract cost plus contingency. All rates and selection flags are explicit; no price or standards database. Use the stated order only where supported by the governing estimate basis.
- 返回：Weighted profit percentage, selected pre-bond cost, premium, effective rate and sequential cost lines for every alternative, without intermediate rounding (decimal strings). Caller ensures selected alternatives are mutually consistent.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "BondTier": {
      "additionalProperties": false,
      "properties": {
        "width_usd": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "title": "Width Usd"
        },
        "rate_pct": {
          "anyOf": [
            {
              "maximum": 100.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ],
          "title": "Rate Pct"
        }
      },
      "required": [
        "width_usd",
        "rate_pct"
      ],
      "title": "BondTier",
      "type": "object"
    },
    "CostAlternative": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "length_ft": {
          "anyOf": [
            {
              "exclusiveMinimum": 0.0,
              "maximum": 1000000000.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ],
          "title": "Length Ft"
        },
        "labor_usd": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ],
          "title": "Labor Usd"
        },
        "equipment_usd": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ],
          "title": "Equipment Usd"
        },
        "material_usd": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ],
          "title": "Material Usd"
        },
        "subcontract_usd": {
          "anyOf": [
            {
              "maximum": 1000000000000.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ],
          "title": "Subcontract Usd"
        },
        "selected": {
          "default": false,
          "title": "Selected",
          "type": "boolean"
        }
      },
      "required": [
        "id",
        "length_ft",
        "labor_usd",
        "equipment_usd",
        "material_usd",
        "subcontract_usd"
      ],
      "title": "CostAlternative",
      "type": "object"
    },
    "ProfitFactor": {
      "additionalProperties": false,
      "properties": {
        "name": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Name",
          "type": "string"
        },
        "weight": {
          "anyOf": [
            {
              "maximum": 1.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ],
          "title": "Weight"
        },
        "rate_pct": {
          "anyOf": [
            {
              "maximum": 100.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ],
          "title": "Rate Pct"
        }
      },
      "required": [
        "name",
        "weight",
        "rate_pct"
      ],
      "title": "ProfitFactor",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "alternatives": {
      "description": "Distinct alternative IDs, route length and direct cost components; selected flags identify one complete programme for bond calculation, not an optimization objective.",
      "items": {
        "$ref": "#/$defs/CostAlternative"
      },
      "maxItems": 60,
      "minItems": 1,
      "title": "Alternatives",
      "type": "array"
    },
    "jooh_pct": {
      "anyOf": [
        {
          "maximum": 100.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
          "type": "string"
        }
      ],
      "description": "Job office overhead percent of direct cost.",
      "title": "Jooh Pct"
    },
    "hooh_pct": {
      "anyOf": [
        {
          "maximum": 100.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
          "type": "string"
        }
      ],
      "description": "Home office overhead percent of direct plus job office overhead.",
      "title": "Hooh Pct"
    },
    "profit_factors": {
      "description": "Factor names, fractional weights summing to one and percentage rates.",
      "items": {
        "$ref": "#/$defs/ProfitFactor"
      },
      "maxItems": 20,
      "minItems": 1,
      "title": "Profit Factors",
      "type": "array"
    },
    "bond_tiers": {
      "description": "Ordered marginal premium brackets with width in dollars, not cumulative ceilings; last width must be null for unlimited bracket. Rates are percentages, not dollars per thousand.",
      "items": {
        "$ref": "#/$defs/BondTier"
      },
      "maxItems": 20,
      "minItems": 1,
      "title": "Bond Tiers",
      "type": "array"
    },
    "bond_surcharge_pct": {
      "anyOf": [
        {
          "maximum": 100.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
          "type": "string"
        }
      ],
      "description": "Percentage increase applied to graduated premium after base computation.",
      "title": "Bond Surcharge Pct"
    },
    "escalation_factor": {
      "anyOf": [
        {
          "exclusiveMinimum": 0.0,
          "maximum": 10.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
          "type": "string"
        }
      ],
      "description": "Multiplicative factor on subtotal including bond; may be below one for deflation.",
      "title": "Escalation Factor"
    },
    "contingency_pct": {
      "anyOf": [
        {
          "maximum": 100.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
          "type": "string"
        }
      ],
      "description": "Design contingency percent of contract cost.",
      "title": "Contingency Pct"
    },
    "sioh_pct": {
      "anyOf": [
        {
          "maximum": 100.0,
          "minimum": 0.0,
          "type": "number"
        },
        {
          "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
          "type": "string"
        }
      ],
      "description": "Supervision, inspection and overhead percent of contract cost plus contingency.",
      "title": "Sioh Pct"
    }
  },
  "required": [
    "alternatives",
    "jooh_pct",
    "hooh_pct",
    "profit_factors",
    "bond_tiers",
    "bond_surcharge_pct",
    "escalation_factor",
    "contingency_pct",
    "sioh_pct"
  ],
  "title": "calculate_construction_rollup_input",
  "type": "object"
}
```

## `write_xlsx_formulas`

- 模块：`tools.document.formula_editor`
- 描述：Write explicit ordinary Excel formulas into an existing workbook, optionally filling each formula down with translated relative references. Supports a small allowlist of arithmetic and common lookup/aggregate functions with internal A1 references only. No external workbook links, volatile functions, macros, or evaluation. Existing workbook formatting is retained where openpyxl supports it. This is an explicit opt-in separate from literal table writing.
- 返回：Destination, sheet, formula count and bytes written; formulas remain live but are not evaluated or checked for circularity or semantic correctness. Validation failures do not write destination.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "FormulaFill": {
      "additionalProperties": false,
      "properties": {
        "start": {
          "pattern": "^[A-Z]{1,3}[1-9][0-9]{0,6}$",
          "title": "Start",
          "type": "string"
        },
        "formula": {
          "maxLength": 1000,
          "minLength": 2,
          "title": "Formula",
          "type": "string"
        },
        "end_row": {
          "anyOf": [
            {
              "maximum": 50000,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "End Row"
        }
      },
      "required": [
        "start",
        "formula"
      ],
      "title": "FormulaFill",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "base_path": {
      "description": "Source XLSX in task container; may equal destination.",
      "title": "Base Path",
      "type": "string"
    },
    "path": {
      "description": "Destination XLSX in task container.",
      "title": "Path",
      "type": "string"
    },
    "sheet": {
      "description": "Existing worksheet name.",
      "maxLength": 31,
      "minLength": 1,
      "title": "Sheet",
      "type": "string"
    },
    "fills": {
      "description": "Formula start cell (uppercase A1), expression beginning with =, and optional inclusive end row. Absolute references remain fixed while relative references translate. Maximum 10000 written cells.",
      "items": {
        "$ref": "#/$defs/FormulaFill"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Fills",
      "type": "array"
    },
    "overwrite": {
      "default": false,
      "description": "Explicit permission to replace populated target cells; otherwise occupied cells cause rejection.",
      "title": "Overwrite",
      "type": "boolean"
    }
  },
  "required": [
    "base_path",
    "path",
    "sheet",
    "fills"
  ],
  "title": "write_xlsx_formulas_input",
  "type": "object"
}
```

## `search_xlsx_cells`

- 模块：`tools.document.workbook_search`
- 描述：Locate literal equipment IDs, model numbers, project names or other evidence across workbook cells, including hidden worksheets if selected. Search never treats a substring as a verified equipment match; use exact mode for exact text. Source workbook is not modified.
- 返回：Full match counts by term, scanned worksheets and cell count, paginated source sheet and cell addresses with text previews, and next matching offset. One cell is counted once even if several terms match.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task-container XLSX or XLSM path, at most 8 MiB compressed and 64 MiB expanded.",
      "title": "Path",
      "type": "string"
    },
    "terms": {
      "description": "One to twelve literal text terms; any matching term selects a cell.",
      "items": {
        "maxLength": 160,
        "minLength": 1,
        "type": "string"
      },
      "maxItems": 12,
      "minItems": 1,
      "title": "Terms",
      "type": "array"
    },
    "sheets": {
      "anyOf": [
        {
          "items": {
            "maxLength": 160,
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 100,
          "minItems": 1,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Exact worksheet names to search, or all worksheets if omitted. Selected reported rectangular dimensions must total at most 250000 cells.",
      "title": "Sheets"
    },
    "mode": {
      "default": "cached",
      "description": "Search cached cell values or stored formulas. No recalculation.",
      "enum": [
        "cached",
        "formula"
      ],
      "title": "Mode",
      "type": "string"
    },
    "match": {
      "default": "contains",
      "description": "Contains for substring search, exact for whole-cell text equality (no whitespace trimming).",
      "enum": [
        "contains",
        "exact"
      ],
      "title": "Match",
      "type": "string"
    },
    "case_sensitive": {
      "default": false,
      "description": "Whether to compare case exactly; otherwise Unicode casefolding.",
      "title": "Case Sensitive",
      "type": "boolean"
    },
    "offset": {
      "default": 0,
      "description": "Zero-based matching cell offset for identical input, not worksheet row number.",
      "maximum": 250000,
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 20,
      "description": "Maximum detailed cells per page; character budget may return fewer.",
      "maximum": 40,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "path",
    "terms"
  ],
  "title": "search_xlsx_cells_input",
  "type": "object"
}
```

## `check_pv_string_design`

- 模块：`tools.engineering.pv_strings`
- 描述：Recalculate identical PV strings connected to one inverter across one or more inputs. Distinguish STC operating current, raw short-circuit current and multiplied design current. Compare aggregate and optional input-specific equipment ratings; do not assume design current and manufacturer short-circuit rating have the same basis. Linear temperature correction uses caller-supplied module coefficients and cell temperatures, not ambient temperatures unless justified.
- 返回：Cold and maximum endpoint Voc, reference and optional temperature-range Vmp, individual and total operating/raw short-circuit/design currents, separate comparison flags, DC nameplate and optional DC/AC ratio. Missing temperature or input ratings remain unassessed. Not an equipment listing, protection or permission-to-operate determination.
- 执行上下文：Agent Python

```json
{
  "additionalProperties": false,
  "properties": {
    "module_voc_v": {
      "description": "Module open-circuit voltage at reference conditions, volts.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Module Voc V",
      "type": "number"
    },
    "module_vmp_v": {
      "description": "Module maximum-power voltage at reference conditions, volts.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Module Vmp V",
      "type": "number"
    },
    "module_isc_a": {
      "description": "Module short-circuit current at reference conditions, amps.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Module Isc A",
      "type": "number"
    },
    "module_imp_a": {
      "description": "Module operating current at maximum power at reference conditions, amps.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Module Imp A",
      "type": "number"
    },
    "module_power_w": {
      "description": "Module nameplate DC power, watts.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Module Power W",
      "type": "number"
    },
    "modules_per_string": {
      "description": "Series-connected modules in each identical string.",
      "maximum": 10000,
      "minimum": 1,
      "title": "Modules Per String",
      "type": "integer"
    },
    "strings_per_input": {
      "description": "Number of parallel strings on each inverter DC input; each entry must be positive.",
      "items": {
        "maximum": 10000,
        "minimum": 1,
        "type": "integer"
      },
      "maxItems": 64,
      "minItems": 1,
      "title": "Strings Per Input",
      "type": "array"
    },
    "voc_coefficient_pct_c": {
      "description": "Signed voltage temperature coefficient in percent per degree C (e.g. -0.27, not -0.0027).",
      "maximum": 5,
      "minimum": -5,
      "title": "Voc Coefficient Pct C",
      "type": "number"
    },
    "minimum_cell_temp_c": {
      "description": "Minimum design module cell temperature in degrees C.",
      "maximum": 150,
      "minimum": -100,
      "title": "Minimum Cell Temp C",
      "type": "number"
    },
    "max_dc_voltage_v": {
      "description": "Governing maximum DC equipment voltage, volts; use the lowest applicable series equipment rating.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Max Dc Voltage V",
      "type": "number"
    },
    "max_operating_current_a": {
      "description": "Total inverter operating current rating, amps.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Max Operating Current A",
      "type": "number"
    },
    "max_short_circuit_current_a": {
      "description": "Total inverter short-circuit current rating, amps; raw and multiplied comparisons reported separately.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Max Short Circuit Current A",
      "type": "number"
    },
    "mppt_min_v": {
      "description": "Lower MPPT voltage limit, volts.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Mppt Min V",
      "type": "number"
    },
    "mppt_max_v": {
      "description": "Upper MPPT voltage limit, volts.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Mppt Max V",
      "type": "number"
    },
    "reference_temp_c": {
      "default": 25,
      "description": "Reference module temperature for the supplied Voc and Vmp.",
      "maximum": 150,
      "minimum": -100,
      "title": "Reference Temp C",
      "type": "number"
    },
    "design_isc_multiplier": {
      "default": 1.25,
      "description": "Caller-selected multiplier for design short-circuit current, not an automatic code conclusion.",
      "exclusiveMinimum": 0,
      "maximum": 10000000.0,
      "title": "Design Isc Multiplier",
      "type": "number"
    },
    "per_input_max_operating_a": {
      "anyOf": [
        {
          "exclusiveMinimum": 0,
          "maximum": 10000000.0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional individual input operating-current rating, amps; not inferred from total rating.",
      "title": "Per Input Max Operating A"
    },
    "per_input_max_short_circuit_a": {
      "anyOf": [
        {
          "exclusiveMinimum": 0,
          "maximum": 10000000.0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional individual input short-circuit current rating, amps.",
      "title": "Per Input Max Short Circuit A"
    },
    "vmp_coefficient_pct_c": {
      "anyOf": [
        {
          "maximum": 5,
          "minimum": -5,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional signed Vmp temperature coefficient in percent per degree C; required with maximum cell temperature to assess the full MPPT range.",
      "title": "Vmp Coefficient Pct C"
    },
    "maximum_cell_temp_c": {
      "anyOf": [
        {
          "maximum": 150,
          "minimum": -100,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional maximum design module cell temperature in degrees C.",
      "title": "Maximum Cell Temp C"
    },
    "inverter_ac_kw": {
      "anyOf": [
        {
          "exclusiveMinimum": 0,
          "maximum": 10000000.0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional rated AC output power in kW for DC/AC ratio.",
      "title": "Inverter Ac Kw"
    }
  },
  "required": [
    "module_voc_v",
    "module_vmp_v",
    "module_isc_a",
    "module_imp_a",
    "module_power_w",
    "modules_per_string",
    "strings_per_input",
    "voc_coefficient_pct_c",
    "minimum_cell_temp_c",
    "max_dc_voltage_v",
    "max_operating_current_a",
    "max_short_circuit_current_a",
    "mppt_min_v",
    "mppt_max_v"
  ],
  "title": "check_pv_string_design_input",
  "type": "object"
}
```

## `audit_test_matrix`

- 模块：`tools.verification.test_matrix`
- 描述：Compare required asset/test pairs against explicitly transcribed test records as of a stated date. Check reported disposition and numerical limits independently. Do not infer approval from a passing test, silently choose among retests, or count undated/future evidence as current. All requirements, limits, sources and asset identities must be established by the caller.
- 返回：Counts and paginated records identifying missing, ambiguous, undated, future-only, failed, unverified or supported-pass tests, including numeric comparison and evidence references. Unrequested observations are counted but not treated as required. No final engineering acceptance decision.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "RequiredTest": {
      "additionalProperties": false,
      "properties": {
        "asset": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Asset",
          "type": "string"
        },
        "test": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Test",
          "type": "string"
        },
        "basis": {
          "maxLength": 240,
          "minLength": 1,
          "title": "Basis",
          "type": "string"
        },
        "minimum": {
          "anyOf": [
            {
              "maximum": 1000000000000000.0,
              "minimum": -1000000000000000.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Minimum"
        },
        "maximum": {
          "anyOf": [
            {
              "maximum": 1000000000000000.0,
              "minimum": -1000000000000000.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Maximum"
        },
        "unit": {
          "anyOf": [
            {
              "maxLength": 80,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Unit"
        }
      },
      "required": [
        "asset",
        "test",
        "basis"
      ],
      "title": "RequiredTest",
      "type": "object"
    },
    "TestObservation": {
      "additionalProperties": false,
      "properties": {
        "asset": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Asset",
          "type": "string"
        },
        "test": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Test",
          "type": "string"
        },
        "source": {
          "maxLength": 240,
          "minLength": 1,
          "title": "Source",
          "type": "string"
        },
        "record_date": {
          "anyOf": [
            {
              "format": "date",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Record Date"
        },
        "disposition": {
          "enum": [
            "pass",
            "fail",
            "unknown",
            "not_performed"
          ],
          "title": "Disposition",
          "type": "string"
        },
        "value": {
          "anyOf": [
            {
              "maximum": 1000000000000000.0,
              "minimum": -1000000000000000.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Value"
        },
        "unit": {
          "anyOf": [
            {
              "maxLength": 80,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Unit"
        }
      },
      "required": [
        "asset",
        "test",
        "source",
        "disposition"
      ],
      "title": "TestObservation",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "required": {
      "description": "Unique required asset/test pairs with governing source, optional inclusive numeric minimum/maximum and required unit. No wildcard expansion.",
      "items": {
        "$ref": "#/$defs/RequiredTest"
      },
      "maxItems": 400,
      "minItems": 1,
      "title": "Required",
      "type": "array"
    },
    "observations": {
      "description": "Reported records with exact asset/test IDs, source citation, record date, disposition, optional measured value and unit. Use only one governing record per test after independently resolving superseded/retest records; unresolved multiple current records are ambiguous.",
      "items": {
        "$ref": "#/$defs/TestObservation"
      },
      "maxItems": 800,
      "title": "Observations",
      "type": "array"
    },
    "as_of": {
      "description": "Evidence cutoff in ISO YYYY-MM-DD; records after it and undated records do not establish a current pass.",
      "format": "date",
      "title": "As Of",
      "type": "string"
    },
    "offset": {
      "default": 0,
      "description": "Zero-based required-test detail offset for identical inputs.",
      "maximum": 400,
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 20,
      "description": "Maximum detailed tests per page; full summary is independent of paging.",
      "maximum": 30,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "required",
    "observations",
    "as_of"
  ],
  "title": "audit_test_matrix_input",
  "type": "object"
}
```

## `reconcile_feeder_capacity`

- 模块：`tools.engineering.hosting_capacity`
- 描述：Reconcile a published feeder headroom figure with surviving active queue additions using a caller-confirmed publication-date netting rule. This is straight-line nameplate accounting, not a power-flow, thermal, voltage or protection study. Use one deduplicated current snapshot, not a concatenation of historical exports. Entries before publication are not deducted again; same-day, undated or unresolved entries require evidence. Never infer withdrawals, reassignment, changed nameplate, eligibility or physical headroom from a missing row or status label. Apply only where the published methodology explicitly permits this approximation.
- 返回：Published headroom, post-publication deductions, signed interim arithmetic headroom (not clipped), request gap, age, dated reference comparison if supplied, counts, source-linked row dispositions and completeness flags. Even complete arithmetic is provisional and cannot confirm capacity, reservation, upgrade requirements or interconnection approval. Missing evidence is not silently treated as zero capacity.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "CapacityReference": {
      "additionalProperties": false,
      "properties": {
        "as_of": {
          "format": "date",
          "title": "As Of",
          "type": "string"
        },
        "capacity": {
          "maxLength": 40,
          "minLength": 1,
          "title": "Capacity",
          "type": "string"
        },
        "source": {
          "maxLength": 240,
          "minLength": 1,
          "title": "Source",
          "type": "string"
        }
      },
      "required": [
        "as_of",
        "capacity",
        "source"
      ],
      "title": "CapacityReference",
      "type": "object"
    },
    "QueueCapacityRecord": {
      "additionalProperties": false,
      "properties": {
        "project_id": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Project Id",
          "type": "string"
        },
        "feeder": {
          "maxLength": 80,
          "minLength": 1,
          "title": "Feeder",
          "type": "string"
        },
        "queue_date": {
          "anyOf": [
            {
              "format": "date",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Queue Date"
        },
        "capacity": {
          "anyOf": [
            {
              "maxLength": 40,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Capacity"
        },
        "source": {
          "maxLength": 240,
          "minLength": 1,
          "title": "Source",
          "type": "string"
        },
        "status": {
          "anyOf": [
            {
              "maxLength": 80,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Status"
        },
        "accounting": {
          "default": "by_queue_date",
          "enum": [
            "by_queue_date",
            "exclude",
            "unresolved"
          ],
          "title": "Accounting",
          "type": "string"
        },
        "reason": {
          "anyOf": [
            {
              "maxLength": 240,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Reason"
        }
      },
      "required": [
        "project_id",
        "feeder",
        "source"
      ],
      "title": "QueueCapacityRecord",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "feeder": {
      "description": "Exact feeder identifier; no fuzzy matching or other-feeder substitution.",
      "maxLength": 80,
      "minLength": 1,
      "title": "Feeder",
      "type": "string"
    },
    "published_capacity": {
      "description": "Published available capacity with explicit kW or MW unit, e.g. '2.5 MW'.",
      "maxLength": 40,
      "minLength": 1,
      "title": "Published Capacity",
      "type": "string"
    },
    "publication_date": {
      "description": "Effective publication cutoff of the chosen baseline in ISO YYYY-MM-DD.",
      "format": "date",
      "title": "Publication Date",
      "type": "string"
    },
    "publication_source": {
      "description": "Source citation for baseline and the post-publication accounting rule.",
      "maxLength": 240,
      "minLength": 1,
      "title": "Publication Source",
      "type": "string"
    },
    "requested_capacity": {
      "description": "Requested nameplate capacity in kW or MW; not included in queue deductions unless already queued and separately resolved by caller.",
      "maxLength": 40,
      "minLength": 1,
      "title": "Requested Capacity",
      "type": "string"
    },
    "queue_snapshot_date": {
      "description": "Effective date of the supplied active queue snapshot; must not exceed review date.",
      "format": "date",
      "title": "Queue Snapshot Date",
      "type": "string"
    },
    "review_date": {
      "description": "Review evidence cutoff in ISO YYYY-MM-DD.",
      "format": "date",
      "title": "Review Date",
      "type": "string"
    },
    "records": {
      "description": "Up to 1000 unique project records from one snapshot. For matching feeder, by_queue_date counts surviving entries strictly after publication, excludes earlier entries under the stated rule and flags same-day/undated/missing-capacity/future-dated entries. Exclude or unresolved requires an explicit reason supported by source. Resolve changes of feeder, capacity or status independently before transcribing. Do not supply the pre-application request as another active queued project.",
      "items": {
        "$ref": "#/$defs/QueueCapacityRecord"
      },
      "maxItems": 1000,
      "title": "Records",
      "type": "array"
    },
    "snapshot_complete": {
      "default": false,
      "description": "Caller confirms all relevant current rows have been checked and the accounting basis applies; defaults to false. Does not prove electrical capacity.",
      "title": "Snapshot Complete",
      "type": "boolean"
    },
    "reference": {
      "anyOf": [
        {
          "$ref": "#/$defs/CapacityReference"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional historical interim figure and its date and source. Compare with surviving current queue entries dated through that reference; this is not reconstruction of the historical queue and cannot prove historical completeness."
    },
    "offset": {
      "default": 0,
      "description": "Zero-based detail offset among matching feeder records, for unchanged inputs.",
      "maximum": 1000,
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 20,
      "description": "Maximum matching feeder detail records to return per page; summary uses all input records.",
      "maximum": 30,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "feeder",
    "published_capacity",
    "publication_date",
    "publication_source",
    "requested_capacity",
    "queue_snapshot_date",
    "review_date",
    "records"
  ],
  "title": "reconcile_feeder_capacity_input",
  "type": "object"
}
```

## `map_roof_load_cells`

- 模块：`tools.engineering.roof_deck`
- 描述：Map rectangular roof cells to balanced snow, triangular obstruction drifts and C&C uplift; compute snow, velocity pressure and bounded diaphragm force basis. Uses the supplied project-specific US customary drift rule (0.43 fetch^(1/3)(pg+10)^1/4 - 1.5, windward factor 0.75, triangular truncation); not a general ASCE code implementation. Treats all four winds independently, groups obstructions by scenario, and excludes cells intersecting framed openings. No averaging across a cell. No load on the bare opening; obstructions are not automatically openings.
- 返回：Basis, active and omitted cell counts, drift count, maximum cell snow by group and gross uplift, and output file path. Gross uplift does not deduct resisting dead load. Drift bands extend from face before clipping to roof; cell peaks are clipped by actual overlap.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "Obstruction": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "rect_ft": {
          "description": "Actual obstruction plan rectangle x0,y0,x1,y1 in project coordinates, including thin screen thickness",
          "maxItems": 4,
          "minItems": 4,
          "prefixItems": [
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            }
          ],
          "title": "Rect Ft",
          "type": "array"
        },
        "height_ft": {
          "description": "Height above roof surface, not above balanced snow",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Height Ft",
          "type": "number"
        },
        "group": {
          "description": "Load scenario group, e.g. enclosure or equipment",
          "maxLength": 64,
          "minLength": 1,
          "title": "Group",
          "type": "string"
        }
      },
      "required": [
        "id",
        "rect_ft",
        "height_ft",
        "group"
      ],
      "title": "Obstruction",
      "type": "object"
    },
    "RoofLoads": {
      "additionalProperties": false,
      "properties": {
        "width_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Width Ft",
          "type": "number"
        },
        "length_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Length Ft",
          "type": "number"
        },
        "cell_x_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Cell X Ft",
          "type": "number"
        },
        "cell_y_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Cell Y Ft",
          "type": "number"
        },
        "ground_snow_psf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Ground Snow Psf",
          "type": "number"
        },
        "exposure_factor": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Exposure Factor",
          "type": "number"
        },
        "thermal_factor": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Thermal Factor",
          "type": "number"
        },
        "snow_importance": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Snow Importance",
          "type": "number"
        },
        "snow_density_slope": {
          "default": 0.13,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Snow Density Slope",
          "type": "number"
        },
        "snow_density_intercept_pcf": {
          "default": 14,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Snow Density Intercept Pcf",
          "type": "number"
        },
        "snow_density_cap_pcf": {
          "default": 30,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Snow Density Cap Pcf",
          "type": "number"
        },
        "min_fetch_ft": {
          "default": 20,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Min Fetch Ft",
          "type": "number"
        },
        "obstruction_clear_threshold_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Obstruction Clear Threshold Ft",
          "type": "number"
        },
        "parapet_height_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Parapet Height Ft",
          "type": "number"
        },
        "parapet_group": {
          "default": "parapet",
          "maxLength": 64,
          "minLength": 1,
          "title": "Parapet Group",
          "type": "string"
        },
        "parapet_insets_ft": {
          "default": [
            0,
            0,
            0,
            0
          ],
          "description": "Inside face distances inward from W,E,S,N roof grid boundaries respectively",
          "maxItems": 4,
          "minItems": 4,
          "prefixItems": [
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            }
          ],
          "title": "Parapet Insets Ft",
          "type": "array"
        },
        "obstructions": {
          "default": [],
          "items": {
            "$ref": "#/$defs/Obstruction"
          },
          "maxItems": 100,
          "title": "Obstructions",
          "type": "array"
        },
        "openings_ft": {
          "default": [],
          "items": {
            "maxItems": 4,
            "minItems": 4,
            "prefixItems": [
              {
                "maximum": 1000000000.0,
                "minimum": -1000000000.0,
                "type": "number"
              },
              {
                "maximum": 1000000000.0,
                "minimum": -1000000000.0,
                "type": "number"
              },
              {
                "maximum": 1000000000.0,
                "minimum": -1000000000.0,
                "type": "number"
              },
              {
                "maximum": 1000000000.0,
                "minimum": -1000000000.0,
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 100,
          "title": "Openings Ft",
          "type": "array"
        },
        "roof_live_psf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Roof Live Psf",
          "type": "number"
        },
        "wind_speed_mph": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Wind Speed Mph",
          "type": "number"
        },
        "roof_height_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Roof Height Ft",
          "type": "number"
        },
        "kz": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Kz",
          "type": "number"
        },
        "kzt": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Kzt",
          "type": "number"
        },
        "kd": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Kd",
          "type": "number"
        },
        "ke": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Ke",
          "type": "number"
        },
        "gcpi_positive": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Gcpi Positive",
          "type": "number"
        },
        "uplift_external_magnitudes": {
          "description": "Absolute negative GCp for corner, edge, inner band, interior, in descending severity",
          "maxItems": 4,
          "minItems": 4,
          "prefixItems": [
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            }
          ],
          "title": "Uplift External Magnitudes",
          "type": "array"
        },
        "seismic_dead_psf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Seismic Dead Psf",
          "type": "number"
        },
        "seismic_snow_threshold_psf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Seismic Snow Threshold Psf",
          "type": "number"
        },
        "seismic_snow_fraction": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Seismic Snow Fraction",
          "type": "number"
        },
        "sds": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Sds",
          "type": "number"
        },
        "seismic_importance": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Seismic Importance",
          "type": "number"
        },
        "response_factor": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Response Factor",
          "type": "number"
        },
        "fpx_lower_coefficient": {
          "default": 0.2,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Fpx Lower Coefficient",
          "type": "number"
        },
        "fpx_upper_coefficient": {
          "default": 0.4,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Fpx Upper Coefficient",
          "type": "number"
        },
        "overlap_rule": {
          "description": "Max individual drift, or conservative sum of cellwise peaks within same wind direction and group; never sums different winds",
          "enum": [
            "max",
            "sum_upper_bound"
          ],
          "title": "Overlap Rule",
          "type": "string"
        }
      },
      "required": [
        "width_ft",
        "length_ft",
        "cell_x_ft",
        "cell_y_ft",
        "ground_snow_psf",
        "exposure_factor",
        "thermal_factor",
        "snow_importance",
        "obstruction_clear_threshold_ft",
        "parapet_height_ft",
        "roof_live_psf",
        "wind_speed_mph",
        "roof_height_ft",
        "kz",
        "kzt",
        "kd",
        "ke",
        "gcpi_positive",
        "uplift_external_magnitudes",
        "seismic_dead_psf",
        "seismic_snow_threshold_psf",
        "seismic_snow_fraction",
        "sds",
        "seismic_importance",
        "response_factor",
        "overlap_rule"
      ],
      "title": "RoofLoads",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "model": {
      "$ref": "#/$defs/RoofLoads",
      "description": "Roof dimensions, grid, governing snow/wind/seismic factors, rectangular obstructions and openings. Origin (0,0), x east and y north. W/E/S/N faces are geometric faces; wind_from is wind origin. Provide actual applicable factors and choose same-direction overlap rule explicitly. Sum upper bound is conservative, not exact coincident peak. Does not implement other snow load cases or building-specific special coefficients."
    },
    "output_path": {
      "description": "New JSON path in task container for basis, all drift bands and all active cells (zero-based i,j indices).",
      "title": "Output Path",
      "type": "string"
    }
  },
  "required": [
    "model",
    "output_path"
  ],
  "title": "map_roof_load_cells_input",
  "type": "object"
}
```

## `screen_roof_deck_options`

- 模块：`tools.engineering.roof_deck`
- 描述：Screen locally loaded continuous steel deck candidates using catalogue section properties, allowable bending and end reaction, live/snow deflection, factored nominal diaphragm shear and sheet pull-over. Assumes uniform worst-cell loads and caller-specified moment/reaction/deflection coefficients for the actual span condition. The nominal diaphragm strength and G' must come from the applicable catalogue; no interpolation of attachment tables. Does not check global load redistribution, support pull-out, connection interaction, stock or final detailing. Cost is area-proportional screening, not exact boundary fastener takeoff.
- 返回：Local numerical check values, utilization ratios, failed criteria, conditional feasible flag, approximate unit area cost and G' for each candidate; summary counts are unpaginated. Erection check is null if unspecified. No global feasibility or optimality claim.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "DeckDemand": {
      "additionalProperties": false,
      "properties": {
        "span_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Span Ft",
          "type": "number"
        },
        "cover_width_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Cover Width Ft",
          "type": "number"
        },
        "collateral_dead_psf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Collateral Dead Psf",
          "type": "number"
        },
        "roofing_dead_psf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Roofing Dead Psf",
          "type": "number"
        },
        "roof_live_psf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Roof Live Psf",
          "type": "number"
        },
        "snow_psf": {
          "description": "Total snow including surcharge, not surcharge alone",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Snow Psf",
          "type": "number"
        },
        "gross_uplift_psf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Gross Uplift Psf",
          "type": "number"
        },
        "shear_plf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Shear Plf",
          "type": "number"
        },
        "fy_ksi": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Fy Ksi",
          "type": "number"
        },
        "fu_ksi": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Fu Ksi",
          "type": "number"
        },
        "e_ksi": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "E Ksi",
          "type": "number"
        },
        "bending_safety_factor": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Bending Safety Factor",
          "type": "number"
        },
        "moment_coefficient": {
          "default": 0.1,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Moment Coefficient",
          "type": "number"
        },
        "deflection_coefficient": {
          "default": 0.0069,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Deflection Coefficient",
          "type": "number"
        },
        "end_reaction_coefficient": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "End Reaction Coefficient",
          "type": "number"
        },
        "deflection_span_ratio": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Deflection Span Ratio",
          "type": "number"
        },
        "fastener_head_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Fastener Head In",
          "type": "number"
        },
        "pull_over_coefficient": {
          "default": 0.85,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Pull Over Coefficient",
          "type": "number"
        },
        "tension_phi": {
          "exclusiveMinimum": 0,
          "maximum": 1,
          "title": "Tension Phi",
          "type": "number"
        },
        "shear_phi": {
          "exclusiveMinimum": 0,
          "maximum": 1,
          "title": "Shear Phi",
          "type": "number"
        },
        "resisting_dead_factor": {
          "maximum": 1,
          "minimum": 0,
          "title": "Resisting Dead Factor",
          "type": "number"
        },
        "min_support_count": {
          "maximum": 30,
          "minimum": 1,
          "title": "Min Support Count",
          "type": "integer"
        },
        "min_sidelap_count": {
          "maximum": 30,
          "minimum": 0,
          "title": "Min Sidelap Count",
          "type": "integer"
        },
        "erection_load_psf": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Erection Load Psf"
        },
        "erection_deflection_limit_in": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 1e-09,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Erection Deflection Limit In"
        }
      },
      "required": [
        "span_ft",
        "cover_width_ft",
        "collateral_dead_psf",
        "roofing_dead_psf",
        "roof_live_psf",
        "snow_psf",
        "gross_uplift_psf",
        "shear_plf",
        "fy_ksi",
        "fu_ksi",
        "e_ksi",
        "bending_safety_factor",
        "end_reaction_coefficient",
        "deflection_span_ratio",
        "fastener_head_in",
        "tension_phi",
        "shear_phi",
        "resisting_dead_factor",
        "min_support_count",
        "min_sidelap_count"
      ],
      "title": "DeckDemand",
      "type": "object"
    },
    "DeckOption": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "gage": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Gage",
          "type": "string"
        },
        "weight_psf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Weight Psf",
          "type": "number"
        },
        "thickness_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Thickness In",
          "type": "number"
        },
        "inertia_in4_per_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Inertia In4 Per Ft",
          "type": "number"
        },
        "negative_section_in3_per_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Negative Section In3 Per Ft",
          "type": "number"
        },
        "end_reaction_allow_lb_per_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "End Reaction Allow Lb Per Ft",
          "type": "number"
        },
        "support_count": {
          "maximum": 30,
          "minimum": 1,
          "title": "Support Count",
          "type": "integer"
        },
        "sidelap_type": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Sidelap Type",
          "type": "string"
        },
        "sidelap_count": {
          "maximum": 30,
          "minimum": 0,
          "title": "Sidelap Count",
          "type": "integer"
        },
        "nominal_shear_plf": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Nominal Shear Plf",
          "type": "number"
        },
        "shear_stiffness_kip_per_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Shear Stiffness Kip Per In",
          "type": "number"
        },
        "connector_permitted": {
          "title": "Connector Permitted",
          "type": "boolean"
        },
        "material_cost_per_sf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Material Cost Per Sf",
          "type": "number"
        },
        "support_cost_each": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Support Cost Each",
          "type": "number"
        },
        "sidelap_cost_each": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Sidelap Cost Each",
          "type": "number"
        }
      },
      "required": [
        "id",
        "gage",
        "weight_psf",
        "thickness_in",
        "inertia_in4_per_ft",
        "negative_section_in3_per_ft",
        "end_reaction_allow_lb_per_ft",
        "support_count",
        "sidelap_type",
        "sidelap_count",
        "nominal_shear_plf",
        "shear_stiffness_kip_per_in",
        "connector_permitted",
        "material_cost_per_sf",
        "support_cost_each",
        "sidelap_cost_each"
      ],
      "title": "DeckOption",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "demand": {
      "$ref": "#/$defs/DeckDemand",
      "description": "US customary demand and design basis including actual span condition coefficients, gravity loads, gross uplift, shear and minimum attachment. Provide erection load AND its limit when applicable (load excludes deck weight; check total bare deck plus erection load)."
    },
    "options": {
      "description": "Up to 100 candidate catalogue records with actual properties, connector compatibility, cost and nominal shear strength/stiffness.",
      "items": {
        "$ref": "#/$defs/DeckOption"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Options",
      "type": "array"
    },
    "offset": {
      "default": 0,
      "description": "Offset in results sorted by local pass then estimated cost and ID.",
      "maximum": 100,
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 15,
      "description": "Number of detailed results to return, at most 20.",
      "maximum": 20,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "demand",
    "options"
  ],
  "title": "screen_roof_deck_options_input",
  "type": "object"
}
```

## `analyze_shear_diaphragm`

- 模块：`tools.engineering.diaphragm`
- 描述：Solve a bounded linear elastic in-plane rectangular-grid diaphragm, with pure constant shear panels, axial joist/girder bars, added perimeter EA and discrete braced-frame springs. Supports area or edge force entry and signed plan couples. Not a general finite-element model. Re-run for each changed stiffness zoning; local strength must be checked independently. Panel values may be effective G prime or equal-depth series strips; a missing strip conservatively removes whole panel, so explicitly derive effective values for other hole models. Does not automatically model local opening-frame members or stress concentrations.
- 返回：Case summaries and full JSON path. Summary list is shortened if needed to fit a 16500-character budget; all cases remain in the output file. Reports maximum loaded-direction and vector deflections separately. Classification uses loaded-direction absolute displacement and mean same-axis frame-end absolute drift. A failed artificial-reaction or equilibrium check invalidates acceptance flags and classification; numeric values remain diagnostic. Does not claim complete structural compliance.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "Case": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "axis": {
          "enum": [
            "X",
            "Y"
          ],
          "title": "Axis",
          "type": "string"
        },
        "force_kip": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Force Kip",
          "type": "number"
        },
        "entry": {
          "description": "Half total on each wall normal to force, or tributary area over plan",
          "enum": [
            "walls",
            "area"
          ],
          "title": "Entry",
          "type": "string"
        },
        "eccentricity_ft": {
          "default": 0,
          "description": "Signed eccentricity; positive produces positive global z moment. Supply both signs as separate cases.",
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Eccentricity Ft",
          "type": "number"
        },
        "chord_axis": {
          "description": "Axis of perimeter chord lines to report, set from governing structural model",
          "enum": [
            "X",
            "Y"
          ],
          "title": "Chord Axis",
          "type": "string"
        },
        "collector_amplification": {
          "default": 1,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Collector Amplification",
          "type": "number"
        },
        "collector_reach_ft": {
          "description": "Distance along perimeter past ends of braced bay included in collector report",
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Collector Reach Ft",
          "type": "number"
        }
      },
      "required": [
        "id",
        "axis",
        "force_kip",
        "entry",
        "chord_axis",
        "collector_reach_ft"
      ],
      "title": "Case",
      "type": "object"
    },
    "DiaphragmModel": {
      "additionalProperties": false,
      "properties": {
        "x_ft": {
          "items": {
            "maximum": 1000000000.0,
            "minimum": -1000000000.0,
            "type": "number"
          },
          "maxItems": 101,
          "minItems": 2,
          "title": "X Ft",
          "type": "array"
        },
        "y_ft": {
          "items": {
            "maximum": 1000000000.0,
            "minimum": -1000000000.0,
            "type": "number"
          },
          "maxItems": 101,
          "minItems": 2,
          "title": "Y Ft",
          "type": "array"
        },
        "panels": {
          "description": "Rows by y panel, columns by x panel; effective G prime kip/in or equal-depth strips in series; zero disables panel; any zero strip disables panel conservatively",
          "items": {
            "items": {
              "anyOf": [
                {
                  "maximum": 1000000000.0,
                  "minimum": 0,
                  "type": "number"
                },
                {
                  "items": {
                    "maximum": 1000000000.0,
                    "minimum": 0,
                    "type": "number"
                  },
                  "maxItems": 30,
                  "minItems": 1,
                  "type": "array"
                }
              ]
            },
            "maxItems": 100,
            "minItems": 1,
            "type": "array"
          },
          "maxItems": 100,
          "minItems": 1,
          "title": "Panels",
          "type": "array"
        },
        "axial_ea_x_kip": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Axial Ea X Kip",
          "type": "number"
        },
        "axial_ea_y_kip": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Axial Ea Y Kip",
          "type": "number"
        },
        "perimeter_ea_kip": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Perimeter Ea Kip",
          "type": "number"
        },
        "frames": {
          "items": {
            "$ref": "#/$defs/Frame"
          },
          "maxItems": 80,
          "minItems": 1,
          "title": "Frames",
          "type": "array"
        },
        "cases": {
          "items": {
            "$ref": "#/$defs/Case"
          },
          "maxItems": 24,
          "minItems": 1,
          "title": "Cases",
          "type": "array"
        },
        "regularization_kip_per_in": {
          "description": "Small artificial spring at every DOF, never counted as actual load path",
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Regularization Kip Per In",
          "type": "number"
        },
        "max_artificial_fraction": {
          "exclusiveMaximum": 1,
          "exclusiveMinimum": 0,
          "title": "Max Artificial Fraction",
          "type": "number"
        },
        "deflection_limit_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Deflection Limit In",
          "type": "number"
        },
        "chord_capacity_kip": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Chord Capacity Kip",
          "type": "number"
        },
        "collector_capacity_kip": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Collector Capacity Kip",
          "type": "number"
        },
        "flexible_ratio": {
          "default": 2,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Flexible Ratio",
          "type": "number"
        },
        "storey_drift_limit_in": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 1e-09,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Storey Drift Limit In"
        }
      },
      "required": [
        "x_ft",
        "y_ft",
        "panels",
        "axial_ea_x_kip",
        "axial_ea_y_kip",
        "perimeter_ea_kip",
        "frames",
        "cases",
        "regularization_kip_per_in",
        "max_artificial_fraction",
        "deflection_limit_in",
        "chord_capacity_kip",
        "collector_capacity_kip"
      ],
      "title": "DiaphragmModel",
      "type": "object"
    },
    "Frame": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "axis": {
          "enum": [
            "X",
            "Y"
          ],
          "title": "Axis",
          "type": "string"
        },
        "start": {
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            },
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            }
          ],
          "title": "Start",
          "type": "array"
        },
        "end": {
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            },
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            }
          ],
          "title": "End",
          "type": "array"
        },
        "stiffness_kip_per_in": {
          "description": "Complete frame stiffness, split equally at its two nodes",
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Stiffness Kip Per In",
          "type": "number"
        }
      },
      "required": [
        "id",
        "axis",
        "start",
        "end",
        "stiffness_kip_per_in"
      ],
      "title": "Frame",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "model": {
      "$ref": "#/$defs/DiaphragmModel",
      "description": "Full geometry in ft, axial EA in kip, panel and spring stiffness in kip/in, force cases in kip. Panel rows by y and columns by x; frames use zero-based grid node indices [i,j]. Supply actual collector reach, chord axis, amplification and acceptance limits. Signed eccentricity positive creates positive z torque; the tool applies opposing wall line forces. Provide both torsion signs as separate cases and compare envelopes externally. Total DOFs <=800, max 24 cases. Artificial spring fraction threshold and classification ratio are caller-specified."
    },
    "output_path": {
      "description": "Task JSON file for all case results, signed panel and bar forces, frame reactions, displacements and modeling assumptions. Writes only on successful numerical solve.",
      "title": "Output Path",
      "type": "string"
    }
  },
  "required": [
    "model",
    "output_path"
  ],
  "title": "analyze_shear_diaphragm_input",
  "type": "object"
}
```

## `audit_roof_deck_zones`

- 模块：`tools.engineering.deck_zones`
- 描述：Audit rectangular modular roof deck zones against a map_roof_load_cells JSON file. Checks exact active-cell coverage, overlapping rectangles, hole exclusion, consistent repeated zone IDs, whole-zone boundary attachment minima, permitted patterns, lead time and optional stock area. Computes area-based fastener BOM and cost with separate zone/rectangle/gage/pattern setup costs. Optionally produces simple model-space DXF of valid geometry. Not a local capacity or global diaphragm analysis; run those separately. No optimization claim.
- 返回：Coverage counts, boundary zones, distinct design counts, rule violations, stock flags, BOM and installed cost when geometry is valid, plus optional DXF path. BOM counts follow specified area-based estimating convention, may be fractional; no rounding is imposed.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "Framing": {
      "additionalProperties": false,
      "properties": {
        "x_ft": {
          "items": {
            "maximum": 1000000000.0,
            "minimum": -1000000000.0,
            "type": "number"
          },
          "maxItems": 151,
          "minItems": 2,
          "title": "X Ft",
          "type": "array"
        },
        "y_ft": {
          "items": {
            "maximum": 1000000000.0,
            "minimum": -1000000000.0,
            "type": "number"
          },
          "maxItems": 151,
          "minItems": 2,
          "title": "Y Ft",
          "type": "array"
        },
        "text_height_ft": {
          "default": 1.0,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Text Height Ft",
          "type": "number"
        }
      },
      "required": [
        "x_ft",
        "y_ft"
      ],
      "title": "Framing",
      "type": "object"
    },
    "Gage": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "cost_per_sf": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Cost Per Sf",
          "type": "number"
        },
        "lead_weeks": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Lead Weeks",
          "type": "number"
        },
        "allowed_sidelap_types": {
          "items": {
            "maxLength": 64,
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 10,
          "minItems": 1,
          "title": "Allowed Sidelap Types",
          "type": "array"
        },
        "available_area_sf": {
          "anyOf": [
            {
              "maximum": 1000000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Available Area Sf"
        }
      },
      "required": [
        "id",
        "cost_per_sf",
        "lead_weeks",
        "allowed_sidelap_types"
      ],
      "title": "Gage",
      "type": "object"
    },
    "Zone": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "rect_ft": {
          "maxItems": 4,
          "minItems": 4,
          "prefixItems": [
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            }
          ],
          "title": "Rect Ft",
          "type": "array"
        },
        "gage": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Gage",
          "type": "string"
        },
        "support_count": {
          "maximum": 30,
          "minimum": 1,
          "title": "Support Count",
          "type": "integer"
        },
        "sidelap_type": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Sidelap Type",
          "type": "string"
        },
        "sidelap_count": {
          "maximum": 30,
          "minimum": 0,
          "title": "Sidelap Count",
          "type": "integer"
        }
      },
      "required": [
        "id",
        "rect_ft",
        "gage",
        "support_count",
        "sidelap_type",
        "sidelap_count"
      ],
      "title": "Zone",
      "type": "object"
    },
    "ZoneRules": {
      "additionalProperties": false,
      "properties": {
        "max_zones": {
          "maximum": 100,
          "minimum": 1,
          "title": "Max Zones",
          "type": "integer"
        },
        "max_rectangles": {
          "maximum": 100,
          "minimum": 1,
          "title": "Max Rectangles",
          "type": "integer"
        },
        "max_gages": {
          "maximum": 30,
          "minimum": 1,
          "title": "Max Gages",
          "type": "integer"
        },
        "max_patterns": {
          "maximum": 100,
          "minimum": 1,
          "title": "Max Patterns",
          "type": "integer"
        },
        "allowed_support_counts": {
          "items": {
            "maximum": 30,
            "minimum": 1,
            "type": "integer"
          },
          "maxItems": 30,
          "minItems": 1,
          "title": "Allowed Support Counts",
          "type": "array"
        },
        "allowed_sidelap_counts": {
          "items": {
            "maximum": 30,
            "minimum": 0,
            "type": "integer"
          },
          "maxItems": 30,
          "minItems": 1,
          "title": "Allowed Sidelap Counts",
          "type": "array"
        },
        "boundary_support_min": {
          "maximum": 30,
          "minimum": 1,
          "title": "Boundary Support Min",
          "type": "integer"
        },
        "boundary_sidelap_min": {
          "maximum": 30,
          "minimum": 0,
          "title": "Boundary Sidelap Min",
          "type": "integer"
        },
        "cover_width_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Cover Width Ft",
          "type": "number"
        },
        "span_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Span Ft",
          "type": "number"
        },
        "lead_time_limit_weeks": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Lead Time Limit Weeks",
          "type": "number"
        },
        "gages": {
          "items": {
            "$ref": "#/$defs/Gage"
          },
          "maxItems": 30,
          "minItems": 1,
          "title": "Gages",
          "type": "array"
        },
        "support_cost_each": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Support Cost Each",
          "type": "number"
        },
        "sidelap_cost_each": {
          "additionalProperties": {
            "maximum": 1000000000.0,
            "minimum": 0,
            "type": "number"
          },
          "maxProperties": 20,
          "minProperties": 1,
          "propertyNames": {
            "maxLength": 64,
            "minLength": 1
          },
          "title": "Sidelap Cost Each",
          "type": "object"
        },
        "zone_setup_cost": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Zone Setup Cost",
          "type": "number"
        },
        "rectangle_setup_cost": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Rectangle Setup Cost",
          "type": "number"
        },
        "gage_setup_cost": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Gage Setup Cost",
          "type": "number"
        },
        "pattern_setup_cost": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Pattern Setup Cost",
          "type": "number"
        }
      },
      "required": [
        "max_zones",
        "max_rectangles",
        "max_gages",
        "max_patterns",
        "allowed_support_counts",
        "allowed_sidelap_counts",
        "boundary_support_min",
        "boundary_sidelap_min",
        "cover_width_ft",
        "span_ft",
        "lead_time_limit_weeks",
        "gages",
        "support_cost_each",
        "sidelap_cost_each",
        "zone_setup_cost",
        "rectangle_setup_cost",
        "gage_setup_cost",
        "pattern_setup_cost"
      ],
      "title": "ZoneRules",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "load_map_path": {
      "description": "Roof cell JSON created by map_roof_load_cells (max 5 MB). Active cells define roof requiring deck; excluded cells have no deck. Do not edit the active cell list to force geometry to pass.",
      "title": "Load Map Path",
      "type": "string"
    },
    "zones": {
      "description": "Up to 100 axis-aligned grid rectangles with zone ID, gage and complete attachment pattern. All rectangles of one ID must share the same specification. Coordinates in ft.",
      "items": {
        "$ref": "#/$defs/Zone"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Zones",
      "type": "array"
    },
    "rules": {
      "$ref": "#/$defs/ZoneRules",
      "description": "All governing buildability, compatibility, procurement and unit cost parameters, including allowed support/sidelap counts, boundary minimum, lead limit and gage options. Omitted stock area means not independently confirmed, not guaranteed inventory."
    },
    "dxf_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional new task DXF destination, distinct from map. Written only when exact cell geometry passes, even if procurement or structural checks remain outstanding.",
      "title": "Dxf Path"
    },
    "framing": {
      "anyOf": [
        {
          "$ref": "#/$defs/Framing"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Required with dxf_path, grid axes in ft. DXF uses S-DECK-ZONE, S-DECK-TEXT, S-FRAMING and S-OPENING layers; framing is a simple schematic line grid, not fabrication detail."
    }
  },
  "required": [
    "load_map_path",
    "zones",
    "rules"
  ],
  "title": "audit_roof_deck_zones_input",
  "type": "object"
}
```

## `condense_precast_wall_segments`

- 模块：`tools.engineering.wall_segments`
- 描述：Condense jointed fixed-base cantilever wall panels onto a common roof lateral translation; recover unit-load joint shear, panel base moment and axial force including flexural and shear flexibility. Supports partial-height openings by scaling EI and GA but not EA. Does not model foundation flexibility, connector yielding or out-of-plane response.
- 返回：Segment stiffness and unit-force panel/joint demands, conservative tie-down coefficient and equilibrium residual. Scale by independently determined segment design forces. No capacity or system qualification judgment.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "WallPanel": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "length_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Length Ft",
          "type": "number"
        },
        "solid_fraction": {
          "default": 1,
          "exclusiveMinimum": 0,
          "maximum": 1,
          "title": "Solid Fraction",
          "type": "number"
        }
      },
      "required": [
        "id",
        "length_ft"
      ],
      "title": "WallPanel",
      "type": "object"
    },
    "WallSegment": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "panels": {
          "items": {
            "$ref": "#/$defs/WallPanel"
          },
          "maxItems": 60,
          "minItems": 1,
          "title": "Panels",
          "type": "array"
        },
        "joint_stiffness_kip_per_in": {
          "items": {
            "maximum": 1000000000.0,
            "minimum": 0,
            "type": "number"
          },
          "maxItems": 59,
          "title": "Joint Stiffness Kip Per In",
          "type": "array"
        }
      },
      "required": [
        "id",
        "panels",
        "joint_stiffness_kip_per_in"
      ],
      "title": "WallSegment",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "segments": {
      "description": "Continuous wall runs with ordered panel IDs, lengths in ft, optional solid height fractions and one total vertical shear spring stiffness per adjacent joint in kip/in; zero means disconnected joint.",
      "items": {
        "$ref": "#/$defs/WallSegment"
      },
      "maxItems": 40,
      "minItems": 1,
      "title": "Segments",
      "type": "array"
    },
    "height_ft": {
      "description": "Cantilever height from foundation to diaphragm, excluding parapet.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Height Ft",
      "type": "number"
    },
    "thickness_in": {
      "description": "Panel thickness in inches.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Thickness In",
      "type": "number"
    },
    "concrete_e_ksi": {
      "description": "Concrete elastic modulus in kip/in2.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Concrete E Ksi",
      "type": "number"
    },
    "concrete_g_ksi": {
      "description": "Concrete shear modulus in kip/in2.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Concrete G Ksi",
      "type": "number"
    },
    "cracked_fraction": {
      "description": "Multiplier on gross in-plane moment of inertia.",
      "exclusiveMinimum": 0,
      "maximum": 1,
      "title": "Cracked Fraction",
      "type": "number"
    },
    "shear_area_fraction": {
      "description": "Effective shear area divided by gross area.",
      "exclusiveMinimum": 0,
      "maximum": 1,
      "title": "Shear Area Fraction",
      "type": "number"
    },
    "lever_fraction": {
      "description": "Internal base-couple lever arm divided by panel length.",
      "exclusiveMinimum": 0,
      "maximum": 1,
      "title": "Lever Fraction",
      "type": "number"
    }
  },
  "required": [
    "segments",
    "height_ft",
    "thickness_in",
    "concrete_e_ksi",
    "concrete_g_ksi",
    "cracked_fraction",
    "shear_area_fraction",
    "lever_fraction"
  ],
  "title": "condense_precast_wall_segments_input",
  "type": "object"
}
```

## `analyze_membrane_diaphragm`

- 模块：`tools.engineering.membrane`
- 描述：Solve rectangular four-node plane-stress membrane elements with axial bars and discrete wall springs, for semi-rigid and scaled rigid membrane cases. Explicit nodal forces or mass-proportional forces and torsion; absent cells represent openings. No external FEA dependency. Caller builds the mesh, distributes wall stiffness and mass, and separately computes flexible-envelope and orthogonal demands.
- 返回：Result path, DOF and case counts, and worst solve residual; full forces and displacements saved to file. Does not establish design compliance or load-path suitability.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "MembraneBar": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "start": {
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            },
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            }
          ],
          "title": "Start",
          "type": "array"
        },
        "end": {
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            },
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            }
          ],
          "title": "End",
          "type": "array"
        },
        "ea_kip": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Ea Kip",
          "type": "number"
        }
      },
      "required": [
        "id",
        "start",
        "end",
        "ea_kip"
      ],
      "title": "MembraneBar",
      "type": "object"
    },
    "MembraneCase": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "loads": {
          "default": [],
          "items": {
            "$ref": "#/$defs/NodalLoad"
          },
          "maxItems": 1500,
          "title": "Loads",
          "type": "array"
        },
        "masses": {
          "default": [],
          "items": {
            "$ref": "#/$defs/NodalMass"
          },
          "maxItems": 1500,
          "title": "Masses",
          "type": "array"
        },
        "mass_axis": {
          "default": "X",
          "enum": [
            "X",
            "Y"
          ],
          "title": "Mass Axis",
          "type": "string"
        },
        "mass_coefficient": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Mass Coefficient",
          "type": "number"
        },
        "torque_kip_ft": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Torque Kip Ft",
          "type": "number"
        }
      },
      "required": [
        "id"
      ],
      "title": "MembraneCase",
      "type": "object"
    },
    "MembraneCell": {
      "additionalProperties": false,
      "properties": {
        "i": {
          "maximum": 99,
          "minimum": 0,
          "title": "I",
          "type": "integer"
        },
        "j": {
          "maximum": 99,
          "minimum": 0,
          "title": "J",
          "type": "integer"
        },
        "zone": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Zone",
          "type": "string"
        },
        "shear_kip_per_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Shear Kip Per In",
          "type": "number"
        },
        "axial_kip_per_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Axial Kip Per In",
          "type": "number"
        }
      },
      "required": [
        "i",
        "j",
        "zone",
        "shear_kip_per_in",
        "axial_kip_per_in"
      ],
      "title": "MembraneCell",
      "type": "object"
    },
    "MembraneInput": {
      "additionalProperties": false,
      "properties": {
        "x_ft": {
          "items": {
            "maximum": 1000000000.0,
            "minimum": -1000000000.0,
            "type": "number"
          },
          "maxItems": 51,
          "minItems": 2,
          "title": "X Ft",
          "type": "array"
        },
        "y_ft": {
          "items": {
            "maximum": 1000000000.0,
            "minimum": -1000000000.0,
            "type": "number"
          },
          "maxItems": 51,
          "minItems": 2,
          "title": "Y Ft",
          "type": "array"
        },
        "cells": {
          "items": {
            "$ref": "#/$defs/MembraneCell"
          },
          "maxItems": 1200,
          "minItems": 1,
          "title": "Cells",
          "type": "array"
        },
        "bars": {
          "default": [],
          "items": {
            "$ref": "#/$defs/MembraneBar"
          },
          "maxItems": 2000,
          "title": "Bars",
          "type": "array"
        },
        "springs": {
          "items": {
            "$ref": "#/$defs/MembraneSpring"
          },
          "maxItems": 2000,
          "minItems": 1,
          "title": "Springs",
          "type": "array"
        },
        "cases": {
          "items": {
            "$ref": "#/$defs/MembraneCase"
          },
          "maxItems": 24,
          "minItems": 1,
          "title": "Cases",
          "type": "array"
        },
        "rigid_multiplier": {
          "default": 10000000.0,
          "maximum": 10000000.0,
          "minimum": 1,
          "title": "Rigid Multiplier",
          "type": "number"
        }
      },
      "required": [
        "x_ft",
        "y_ft",
        "cells",
        "springs",
        "cases"
      ],
      "title": "MembraneInput",
      "type": "object"
    },
    "MembraneSpring": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "group": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Group",
          "type": "string"
        },
        "axis": {
          "enum": [
            "X",
            "Y"
          ],
          "title": "Axis",
          "type": "string"
        },
        "node": {
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            },
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            }
          ],
          "title": "Node",
          "type": "array"
        },
        "stiffness_kip_per_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Stiffness Kip Per In",
          "type": "number"
        }
      },
      "required": [
        "id",
        "group",
        "axis",
        "node",
        "stiffness_kip_per_in"
      ],
      "title": "MembraneSpring",
      "type": "object"
    },
    "NodalLoad": {
      "additionalProperties": false,
      "properties": {
        "node": {
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            },
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            }
          ],
          "title": "Node",
          "type": "array"
        },
        "fx_kip": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Fx Kip",
          "type": "number"
        },
        "fy_kip": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Fy Kip",
          "type": "number"
        }
      },
      "required": [
        "node"
      ],
      "title": "NodalLoad",
      "type": "object"
    },
    "NodalMass": {
      "additionalProperties": false,
      "properties": {
        "node": {
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            },
            {
              "maximum": 100,
              "minimum": 0,
              "type": "integer"
            }
          ],
          "title": "Node",
          "type": "array"
        },
        "weight_kip": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Weight Kip",
          "type": "number"
        }
      },
      "required": [
        "node",
        "weight_kip"
      ],
      "title": "NodalMass",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "model": {
      "$ref": "#/$defs/MembraneInput",
      "description": "Grid coordinates in ft, active cells with zone, axial and shear rigidities in kip/in, individual bars with EA in kip, ground springs in kip/in, and cases with nodal forces in kip and optional weights in kip, signed mass coefficient and moment in kip-ft. Nodes are zero-based (x index,y index). Maximum 1200 active DOFs and 24 cases."
    },
    "output_path": {
      "description": "Task-container JSON result file; full field results, signed forces and zone maximum section means for both idealizations.",
      "title": "Output Path",
      "type": "string"
    }
  },
  "required": [
    "model",
    "output_path"
  ],
  "title": "analyze_membrane_diaphragm_input",
  "type": "object"
}
```

## `register_ply_survey`

- 模块：`tools.cad_bim.point_cloud`
- 描述：Register a binary little-endian vertex-only PLY scan in feet to surveyed reflective control points. Fit proper rigid rotation and translation with unknown target order, reject ambiguous or inaccurate fits, optionally count points in narrow vertical wall slices along the building axes. No point-cloud library or machine learning needed.
- 返回：Output path, vertex and target counts, RMS error, fitted controls and slice summaries; detailed bin counts in JSON file. No survey acceptance or opening classification.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "ScanSlice": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "fixed_axis": {
          "enum": [
            "X",
            "Y"
          ],
          "title": "Fixed Axis",
          "type": "string"
        },
        "fixed_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Fixed Ft",
          "type": "number"
        },
        "half_width_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Half Width Ft",
          "type": "number"
        },
        "z_min_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Z Min Ft",
          "type": "number"
        },
        "z_max_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Z Max Ft",
          "type": "number"
        },
        "along_min_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Along Min Ft",
          "type": "number"
        },
        "along_max_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Along Max Ft",
          "type": "number"
        },
        "bin_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Bin Ft",
          "type": "number"
        }
      },
      "required": [
        "id",
        "fixed_axis",
        "fixed_ft",
        "half_width_ft",
        "z_min_ft",
        "z_max_ft",
        "along_min_ft",
        "along_max_ft",
        "bin_ft"
      ],
      "title": "ScanSlice",
      "type": "object"
    },
    "SurveyTarget": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "xyz_ft": {
          "maxItems": 3,
          "minItems": 3,
          "prefixItems": [
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            }
          ],
          "title": "Xyz Ft",
          "type": "array"
        }
      },
      "required": [
        "id",
        "xyz_ft"
      ],
      "title": "SurveyTarget",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "scan_path": {
      "description": "Task-container PLY path with scalar x,y,z,intensity vertex properties, <=9 MB and <=500000 points.",
      "title": "Scan Path",
      "type": "string"
    },
    "targets": {
      "description": "Three to six surveyed target IDs and XYZ coordinates in building-grid feet; isolated noncollinear targets required.",
      "items": {
        "$ref": "#/$defs/SurveyTarget"
      },
      "maxItems": 6,
      "minItems": 3,
      "title": "Targets",
      "type": "array"
    },
    "intensity_threshold": {
      "description": "Strict lower threshold for reflective target points.",
      "maximum": 1000000000.0,
      "minimum": -1000000000.0,
      "title": "Intensity Threshold",
      "type": "number"
    },
    "cluster_radius_ft": {
      "description": "Seed-neighborhood radius large enough to encompass one entire target and smaller than inter-target spacing.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Cluster Radius Ft",
      "type": "number"
    },
    "max_rms_ft": {
      "description": "Maximum permitted control centroid registration RMS in ft; also sets ambiguity threshold at 10 percent of tolerance.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Max Rms Ft",
      "type": "number"
    },
    "output_path": {
      "description": "Task-container JSON output for transform, controls and optional wall slices.",
      "title": "Output Path",
      "type": "string"
    },
    "slices": {
      "default": [],
      "description": "Optional fixed X or Y wall bands, half width in ft, vertical range [z_min,z_max), along-wall range and bin width in ft. Returns counts, not classified openings.",
      "items": {
        "$ref": "#/$defs/ScanSlice"
      },
      "maxItems": 24,
      "title": "Slices",
      "type": "array"
    }
  },
  "required": [
    "scan_path",
    "targets",
    "intensity_threshold",
    "cluster_radius_ft",
    "max_rms_ft",
    "output_path"
  ],
  "title": "register_ply_survey_input",
  "type": "object"
}
```

## `calculate_flexible_diaphragm_beam`

- 模块：`tools.engineering.flexible_beam`
- 描述：Calculate a simply supported flexible diaphragm idealization from signed point and uniform line loads. Returns both sides of each cut at concentrated forces, section mean shear flow using supplied net depth, and chord force from bending moment divided by net depth. No accidental torsion in this idealization. Caller supplies direction-specific mass load, effective net section depth, cut coordinates and separate wall self-inertia.
- 返回：Total force, simple-support reactions, and signed section shears/moments plus absolute peak shear flow in plf and chord demand in kip. Results at supplied cuts only; no automatic envelope or collector analysis.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "BeamSection": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "x_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "X Ft",
          "type": "number"
        },
        "net_depth_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Net Depth Ft",
          "type": "number"
        }
      },
      "required": [
        "id",
        "x_ft",
        "net_depth_ft"
      ],
      "title": "BeamSection",
      "type": "object"
    },
    "LineForce": {
      "additionalProperties": false,
      "properties": {
        "start_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Start Ft",
          "type": "number"
        },
        "end_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "End Ft",
          "type": "number"
        },
        "force_kip_per_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Force Kip Per Ft",
          "type": "number"
        }
      },
      "required": [
        "start_ft",
        "end_ft",
        "force_kip_per_ft"
      ],
      "title": "LineForce",
      "type": "object"
    },
    "PointForce": {
      "additionalProperties": false,
      "properties": {
        "x_ft": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "X Ft",
          "type": "number"
        },
        "force_kip": {
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Force Kip",
          "type": "number"
        }
      },
      "required": [
        "x_ft",
        "force_kip"
      ],
      "title": "PointForce",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "span_ft": {
      "description": "Distance between resisting wall lines in ft; beam coordinate starts at zero.",
      "maximum": 1000000000.0,
      "minimum": 1e-09,
      "title": "Span Ft",
      "type": "number"
    },
    "point_loads": {
      "description": "Signed point forces in kip and coordinates within span.",
      "items": {
        "$ref": "#/$defs/PointForce"
      },
      "maxItems": 300,
      "title": "Point Loads",
      "type": "array"
    },
    "line_loads": {
      "description": "Signed uniform distributed forces in kip/ft and start/end positions within span.",
      "items": {
        "$ref": "#/$defs/LineForce"
      },
      "maxItems": 100,
      "title": "Line Loads",
      "type": "array"
    },
    "sections": {
      "description": "Unique section IDs, coordinates in ft, positive effective net diaphragm depth in ft. Include support cuts and critical sections on both sides of openings where depth changes.",
      "items": {
        "$ref": "#/$defs/BeamSection"
      },
      "maxItems": 80,
      "minItems": 1,
      "title": "Sections",
      "type": "array"
    }
  },
  "required": [
    "span_ft",
    "point_loads",
    "line_loads",
    "sections"
  ],
  "title": "calculate_flexible_diaphragm_beam_input",
  "type": "object"
}
```

## `check_anchored_wall_toe`

- 模块：`tools.engineering.excavation`
- 描述：Screen embedded wall rotation and anchor demand by integrating layer-specific uniform net passive resistance below excavation base. For an explicitly undrained clay layer use 4su - base total overburden (no negative passive credit; reject if negative, requiring separate driving-load analysis). Other strata require independent net pressure or remain uncredited. No proof of mobilization, seepage stability, full wall equilibrium or structural adequacy.
- 返回：Per-layer force and moment, uncredited length, rotation FS, conditional anchor demand and moment-equilibrium diagnostic at the factored passive distribution. Unknown or uncredited resistance never proves the entire model valid.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "ToeLayer": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "bottom_ft": {
          "maximum": 100000,
          "minimum": -100000,
          "title": "Bottom Ft",
          "type": "number"
        },
        "net_passive_psf": {
          "anyOf": [
            {
              "maximum": 100000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Net Passive Psf"
        },
        "undrained_su_psf": {
          "anyOf": [
            {
              "exclusiveMinimum": 0,
              "maximum": 100000000.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Undrained Su Psf"
        }
      },
      "required": [
        "id",
        "bottom_ft"
      ],
      "title": "ToeLayer",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "base_ft": {
      "description": "Excavation subgrade elevation.",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Base Ft",
      "type": "number"
    },
    "toe_ft": {
      "description": "Sheet tip elevation below base.",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Toe Ft",
      "type": "number"
    },
    "anchor_ft": {
      "description": "Anchor elevation above base.",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Anchor Ft",
      "type": "number"
    },
    "driving_force_plf": {
      "description": "Net driving force above base, lb/ft.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Driving Force Plf",
      "type": "number"
    },
    "driving_moment_ftlb_per_ft": {
      "description": "Signed net driving moment about anchor, positive for overturning.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Driving Moment Ftlb Per Ft",
      "type": "number"
    },
    "base_total_overburden_psf": {
      "description": "Retained total vertical stress including surcharge at base; used only for supplied undrained clay model.",
      "maximum": 100000000.0,
      "minimum": 0,
      "title": "Base Total Overburden Psf",
      "type": "number"
    },
    "layers": {
      "description": "Ordered contiguous embedment layers starting at base and covering toe; provide either verified uniform net passive pressure or undrained su for each known layer, neither for unknown.",
      "items": {
        "$ref": "#/$defs/ToeLayer"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Layers",
      "type": "array"
    },
    "minimum_rotation_fs": {
      "description": "Required rotation safety factor.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Minimum Rotation Fs",
      "type": "number"
    },
    "passive_force_factor": {
      "description": "Divisor on credited passive force for conditional anchor demand, at least 1.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Passive Force Factor",
      "type": "number"
    },
    "anchor_spacing_ft": {
      "description": "Anchor spacing along wall.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Anchor Spacing Ft",
      "type": "number"
    },
    "anchor_angle_deg": {
      "description": "Downward angle from horizontal.",
      "maximum": 85,
      "minimum": 0,
      "title": "Anchor Angle Deg",
      "type": "number"
    }
  },
  "required": [
    "base_ft",
    "toe_ft",
    "anchor_ft",
    "driving_force_plf",
    "driving_moment_ftlb_per_ft",
    "base_total_overburden_psf",
    "layers",
    "minimum_rotation_fs",
    "passive_force_factor",
    "anchor_spacing_ft",
    "anchor_angle_deg"
  ],
  "title": "check_anchored_wall_toe_input",
  "type": "object"
}
```

## `check_confined_base_heave`

- 模块：`tools.engineering.excavation`
- 描述：Check the weight-only stability of a residual saturated confining plug against confined aquifer uplift at its underside. Use absolute elevations in a common datum, not shallow water-table depth. No credit for side shear or structural ballast; no pump sizing, hydraulic gradient or excavation approval.
- 返回：Per-stage residual thickness, uplift and resistance in psf, numeric safety factor, maximum permissible head, required drawdown, action-head margin and evidence state. Zero uplift has no finite FS; penetrated clay is not treated as passing.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "PlugStage": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "base_elevation_ft": {
          "maximum": 100000,
          "minimum": -100000,
          "title": "Base Elevation Ft",
          "type": "number"
        },
        "confined_head_ft": {
          "maximum": 100000,
          "minimum": -100000,
          "title": "Confined Head Ft",
          "type": "number"
        },
        "head_confirmed": {
          "anyOf": [
            {
              "type": "boolean"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Head Confirmed"
        }
      },
      "required": [
        "id",
        "base_elevation_ft",
        "confined_head_ft"
      ],
      "title": "PlugStage",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "aquifer_top_ft": {
      "description": "Elevation of underside of clay plug.",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Aquifer Top Ft",
      "type": "number"
    },
    "clay_top_ft": {
      "description": "Elevation of top of confining clay; each stage base must lie in the clay or above it.",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Clay Top Ft",
      "type": "number"
    },
    "saturated_weight_pcf": {
      "description": "Total saturated plug unit weight, not buoyant unit weight.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Saturated Weight Pcf",
      "type": "number"
    },
    "stages": {
      "description": "Excavation stages with confined piezometric heads, explicitly indicate whether observed and confirmed.",
      "items": {
        "$ref": "#/$defs/PlugStage"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Stages",
      "type": "array"
    },
    "resistance_factor": {
      "description": "Applied factor on total plug weight, supplied by design basis.",
      "exclusiveMinimum": 0,
      "maximum": 1,
      "title": "Resistance Factor",
      "type": "number"
    },
    "minimum_fs": {
      "description": "Required ratio of factored plug weight to uplift pressure.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Minimum Fs",
      "type": "number"
    },
    "water_weight_pcf": {
      "default": 62.4,
      "description": "Unit weight of water.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Water Weight Pcf",
      "type": "number"
    },
    "action_head_ft": {
      "anyOf": [
        {
          "maximum": 100000,
          "minimum": -100000,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional absolute monitoring stop/action head for comparison at each stage.",
      "title": "Action Head Ft"
    }
  },
  "required": [
    "aquifer_top_ft",
    "clay_top_ft",
    "saturated_weight_pcf",
    "stages",
    "resistance_factor",
    "minimum_fs"
  ],
  "title": "check_confined_base_heave_input",
  "type": "object"
}
```

## `check_tieback_bond_geometry`

- 模块：`tools.engineering.excavation`
- 描述：Map a straight inclined ground anchor bond zone through actual horizontal strata and compute layer-specific ultimate grout-to-ground bond capacity. Layer coverage or bond stress unknown is never silently substituted from another stratum. Does not verify anchor failure wedge, group effects, installation, testing or permanent-work conflicts.
- 返回：Bond start/end elevations, horizontal reach, actual length in each layer, credited capacity, missing length and conditional bond FS. Full bond check is unknown when any bond stress is missing; proof and lock-off demands do not establish actual test performance.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "BondLayer": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "bottom_ft": {
          "maximum": 100000,
          "minimum": -100000,
          "title": "Bottom Ft",
          "type": "number"
        },
        "ultimate_bond_stress_psi": {
          "anyOf": [
            {
              "maximum": 100000000.0,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Ultimate Bond Stress Psi"
        }
      },
      "required": [
        "id",
        "bottom_ft"
      ],
      "title": "BondLayer",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "anchor_elevation_ft": {
      "description": "Anchor head elevation; first layer starts at this elevation.",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Anchor Elevation Ft",
      "type": "number"
    },
    "inclination_deg": {
      "description": "Downward angle from horizontal, degrees.",
      "maximum": 85,
      "minimum": 0,
      "title": "Inclination Deg",
      "type": "number"
    },
    "free_length_ft": {
      "description": "Unbonded axial length.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Free Length Ft",
      "type": "number"
    },
    "bond_length_ft": {
      "description": "Grouted axial length.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Bond Length Ft",
      "type": "number"
    },
    "bore_diameter_in": {
      "description": "Nominal bond diameter in inches.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Bore Diameter In",
      "type": "number"
    },
    "working_load_kip": {
      "description": "Axial design working load per anchor.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Working Load Kip",
      "type": "number"
    },
    "minimum_bond_fs": {
      "description": "Required ultimate bond capacity / working load.",
      "exclusiveMinimum": 0,
      "maximum": 100,
      "title": "Minimum Bond Fs",
      "type": "number"
    },
    "layers": {
      "description": "Contiguous soil strata from anchor elevation down, with ultimate bond stresses only where justified; must cover anchor tip.",
      "items": {
        "$ref": "#/$defs/BondLayer"
      },
      "maxItems": 30,
      "minItems": 1,
      "title": "Layers",
      "type": "array"
    },
    "tendon_design_kip": {
      "anyOf": [
        {
          "exclusiveMinimum": 0,
          "maximum": 100000000.0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional independently established tendon design capacity.",
      "title": "Tendon Design Kip"
    },
    "proof_factor": {
      "anyOf": [
        {
          "exclusiveMinimum": 0,
          "maximum": 100,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional proof test multiplier on working load (demand only, not test evidence).",
      "title": "Proof Factor"
    },
    "lockoff_factor": {
      "anyOf": [
        {
          "exclusiveMinimum": 0,
          "maximum": 100,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional lock-off multiplier on working load.",
      "title": "Lockoff Factor"
    }
  },
  "required": [
    "anchor_elevation_ft",
    "inclination_deg",
    "free_length_ft",
    "bond_length_ft",
    "bore_diameter_in",
    "working_load_kip",
    "minimum_bond_fs",
    "layers"
  ],
  "title": "check_tieback_bond_geometry_input",
  "type": "object"
}
```

## `integrate_layered_wall_pressure`

- 模块：`tools.engineering.excavation`
- 描述：Integrate layered drained earth pressure plus differential hydrostatic pressure on a vertical exposed wall. Effective vertical stress derives from total soil weight minus retained pore pressure; use caller's K and optional cohesion term -2c sqrt(K), with tension cut off at zero. Exact piecewise-linear force and signed moment about an anchor. This is a hydrostatic scenario, not a seepage solution; coefficients and head profile must be justified.
- 返回：Segment pressures at both ends (soil and signed water), component forces in lb/ft, signed moments in ft-lb/ft, resultant elevation and total/effective vertical stress at base. Soil pressure jumps at layer boundaries are preserved.
- 执行上下文：Agent Python

```json
{
  "$defs": {
    "PressureLayer": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "bottom_elevation_ft": {
          "maximum": 100000,
          "minimum": -100000,
          "title": "Bottom Elevation Ft",
          "type": "number"
        },
        "total_weight_pcf": {
          "exclusiveMinimum": 0,
          "maximum": 100000000.0,
          "title": "Total Weight Pcf",
          "type": "number"
        },
        "earth_coefficient": {
          "exclusiveMinimum": 0,
          "maximum": 100,
          "title": "Earth Coefficient",
          "type": "number"
        },
        "cohesion_psf": {
          "default": 0,
          "maximum": 100000000.0,
          "minimum": 0,
          "title": "Cohesion Psf",
          "type": "number"
        }
      },
      "required": [
        "id",
        "bottom_elevation_ft",
        "total_weight_pcf",
        "earth_coefficient"
      ],
      "title": "PressureLayer",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "grade_ft": {
      "description": "Retained ground surface elevation.",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Grade Ft",
      "type": "number"
    },
    "base_ft": {
      "description": "Bottom elevation of exposed wall; must be below grade.",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Base Ft",
      "type": "number"
    },
    "anchor_ft": {
      "description": "Moment reference elevation (can be within exposed height).",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Anchor Ft",
      "type": "number"
    },
    "layers": {
      "description": "Contiguous layers starting at grade, descending bottom elevations covering base; coefficients may differ by layer.",
      "items": {
        "$ref": "#/$defs/PressureLayer"
      },
      "maxItems": 20,
      "minItems": 1,
      "title": "Layers",
      "type": "array"
    },
    "surcharge_psf": {
      "description": "Uniform retained surface surcharge.",
      "maximum": 100000000.0,
      "minimum": 0,
      "title": "Surcharge Psf",
      "type": "number"
    },
    "retained_water_ft": {
      "description": "Retained-side hydrostatic free surface, no higher than grade.",
      "maximum": 100000,
      "minimum": -100000,
      "title": "Retained Water Ft",
      "type": "number"
    },
    "excavation_water_ft": {
      "anyOf": [
        {
          "maximum": 100000,
          "minimum": -100000,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Excavation-side free water surface, no higher than grade; omit for zero opposing hydrostatic pressure over exposed height.",
      "title": "Excavation Water Ft"
    },
    "water_weight_pcf": {
      "default": 62.4,
      "description": "Water unit weight.",
      "exclusiveMinimum": 0,
      "maximum": 100000000.0,
      "title": "Water Weight Pcf",
      "type": "number"
    }
  },
  "required": [
    "grade_ft",
    "base_ft",
    "anchor_ft",
    "layers",
    "surcharge_psf",
    "retained_water_ft"
  ],
  "title": "integrate_layered_wall_pressure_input",
  "type": "object"
}
```

## `audit_interval_load_window`

- 模块：`tools.engineering.interval_load`
- 描述：Audit a feeder's observed minimum interval load within a specified daily local-clock window and compare it with a requested nameplate capacity. Use the complete calendar months immediately before the review month. Never substitute an overnight minimum, a planning-study minimum or hourly data for a required 15-minute record. No interpolation, averaging or DST adjustment: duplicate local times and off-cadence data are rejected; missing timestamps and invalid loads are disclosed. Optional shorter-period mode uses the longest continuous complete whole-day run within the target months, but requires caller confirmation that no better data are available. Only the specified minimum-load screen is evaluated, not overall approval.
- 返回：Target and selected periods, expected and evaluated counts, missing/invalid slots, exclusion reasons and counts, minimum kW with exact source locations, separate all-clock minimum, signed capacity margin, numerical pass and evidence-qualified screen status. Incomplete coverage or unreviewed exclusions produce inconclusive status. Does not evaluate other interconnection screens.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "LoadExclusion": {
      "additionalProperties": false,
      "properties": {
        "start": {
          "format": "date-time",
          "title": "Start",
          "type": "string"
        },
        "end": {
          "format": "date-time",
          "title": "End",
          "type": "string"
        },
        "reason": {
          "maxLength": 160,
          "minLength": 1,
          "title": "Reason",
          "type": "string"
        },
        "source": {
          "maxLength": 160,
          "minLength": 1,
          "title": "Source",
          "type": "string"
        }
      },
      "required": [
        "start",
        "end",
        "reason",
        "source"
      ],
      "title": "LoadExclusion",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task-container XLSX path, up to 8 MiB compressed and 64 MiB expanded.",
      "title": "Path",
      "type": "string"
    },
    "sheet": {
      "description": "Exact interval-data worksheet name.",
      "title": "Sheet",
      "type": "string"
    },
    "review_date": {
      "description": "Evidence cutoff date YYYY-MM-DD; current calendar month is excluded.",
      "format": "date",
      "title": "Review Date",
      "type": "string"
    },
    "requested_kw": {
      "description": "Requested positive nameplate capacity in kW, regardless of workbook load unit.",
      "exclusiveMinimum": 0,
      "maximum": 1000000000.0,
      "title": "Requested Kw",
      "type": "number"
    },
    "first_row": {
      "default": 2,
      "description": "First data row, after all headings, one-based.",
      "maximum": 1000,
      "minimum": 1,
      "title": "First Row",
      "type": "integer"
    },
    "timestamp_col": {
      "default": 1,
      "description": "One-based timestamp column containing local naive Excel datetimes or ISO datetime strings.",
      "maximum": 256,
      "minimum": 1,
      "title": "Timestamp Col",
      "type": "integer"
    },
    "load_col": {
      "default": 2,
      "description": "One-based raw numeric load column; signed net load allowed, formulas and missing values are not measurements.",
      "maximum": 256,
      "minimum": 1,
      "title": "Load Col",
      "type": "integer"
    },
    "load_unit": {
      "default": "kW",
      "description": "Explicit workbook load unit kW or MW.",
      "enum": [
        "kW",
        "MW"
      ],
      "title": "Load Unit",
      "type": "string"
    },
    "months": {
      "default": 12,
      "description": "Number of most recent complete calendar months required, default 12.",
      "maximum": 24,
      "minimum": 1,
      "title": "Months",
      "type": "integer"
    },
    "cadence_minutes": {
      "default": 15,
      "description": "Expected interval-start cadence, dividing 60; no conversion from other cadences. Maximum 100000 expected slots.",
      "maximum": 60,
      "minimum": 1,
      "title": "Cadence Minutes",
      "type": "integer"
    },
    "window_start": {
      "default": "10:00",
      "description": "Inclusive local-clock HH:MM start aligned to cadence.",
      "pattern": "^\\d{2}:\\d{2}$",
      "title": "Window Start",
      "type": "string"
    },
    "window_end": {
      "default": "16:00",
      "description": "Local-clock HH:MM end aligned to cadence, later than start.",
      "pattern": "^\\d{2}:\\d{2}$",
      "title": "Window End",
      "type": "string"
    },
    "include_end": {
      "default": true,
      "description": "Include an interval whose start equals window_end; default true. Set false for a half-open daily window if required by the governing procedure.",
      "title": "Include End",
      "type": "boolean"
    },
    "exclusions": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/LoadExclusion"
          },
          "maxItems": 30,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Up to 30 nonoverlapping half-open timestamp ranges within the target period, with reason and source for outage, transfer, switching or other authorized exclusions. Missing timestamps remain missing even if excluded.",
      "title": "Exclusions"
    },
    "exclusions_reviewed": {
      "default": false,
      "description": "Caller has independently checked relevant outage, transfer and switching evidence and confirmed the exclusion list, including an empty list if none apply. Default false.",
      "title": "Exclusions Reviewed",
      "type": "boolean"
    },
    "allow_shorter_period": {
      "default": false,
      "description": "If full target coverage is unavailable, calculate over the longest complete whole-day run within it (earliest on tie). Default false; no silent truncation.",
      "title": "Allow Shorter Period",
      "type": "boolean"
    },
    "availability_confirmed": {
      "default": false,
      "description": "Caller confirms shorter period is permitted and longest available based on source availability. Only used for shorter-period determinations; default false.",
      "title": "Availability Confirmed",
      "type": "boolean"
    }
  },
  "required": [
    "path",
    "sheet",
    "review_date",
    "requested_kw"
  ],
  "title": "audit_interval_load_window_input",
  "type": "object"
}
```

## `audit_catalog_membership`

- 模块：`tools.verification.catalog_membership`
- 描述：Audit exact installed equipment identities against explicitly selected formal catalog body rows, with optional historical comparison. Do not search front matter, annotations or superseded references as current listings. No fuzzy matching, inferred firmware compatibility, waiver disposition or operating permission. This tool cannot establish which sites are in scope or whether the installed inventory and catalog edition are authoritative.
- 返回：Current and historical exact-model/make/firmware comparisons with source row addresses; evidence-gated model carriage status and paginated details. Model carriage is distinct from complete equipment/firmware eligibility, test results, waiver or PTO. Missing, conflicting, future-only and incomplete evidence are not silently resolved.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "CatalogBody": {
      "additionalProperties": false,
      "properties": {
        "sheet": {
          "maxLength": 120,
          "minLength": 1,
          "title": "Sheet",
          "type": "string"
        },
        "header_row": {
          "default": 1,
          "maximum": 10000,
          "minimum": 1,
          "title": "Header Row",
          "type": "integer"
        },
        "end_row": {
          "maximum": 20000,
          "minimum": 2,
          "title": "End Row",
          "type": "integer"
        },
        "model_column": {
          "maxLength": 120,
          "minLength": 1,
          "title": "Model Column",
          "type": "string"
        },
        "manufacturer_column": {
          "maxLength": 120,
          "minLength": 1,
          "title": "Manufacturer Column",
          "type": "string"
        },
        "firmware_column": {
          "anyOf": [
            {
              "maxLength": 120,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Firmware Column"
        },
        "effective_date_column": {
          "anyOf": [
            {
              "maxLength": 120,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Effective Date Column"
        }
      },
      "required": [
        "sheet",
        "end_row",
        "model_column",
        "manufacturer_column"
      ],
      "title": "CatalogBody",
      "type": "object"
    },
    "CatalogEdition": {
      "additionalProperties": false,
      "properties": {
        "path": {
          "maxLength": 240,
          "minLength": 1,
          "title": "Path",
          "type": "string"
        },
        "edition": {
          "maxLength": 120,
          "minLength": 1,
          "title": "Edition",
          "type": "string"
        },
        "effective_on": {
          "format": "date",
          "title": "Effective On",
          "type": "string"
        },
        "bodies": {
          "items": {
            "$ref": "#/$defs/CatalogBody"
          },
          "maxItems": 12,
          "minItems": 1,
          "title": "Bodies",
          "type": "array"
        },
        "complete": {
          "default": false,
          "title": "Complete",
          "type": "boolean"
        }
      },
      "required": [
        "path",
        "edition",
        "effective_on",
        "bodies"
      ],
      "title": "CatalogEdition",
      "type": "object"
    },
    "InstalledEquipment": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 120,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "model": {
          "maxLength": 120,
          "minLength": 1,
          "title": "Model",
          "type": "string"
        },
        "source": {
          "maxLength": 240,
          "minLength": 1,
          "title": "Source",
          "type": "string"
        },
        "manufacturer": {
          "anyOf": [
            {
              "maxLength": 120,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Manufacturer"
        },
        "firmware": {
          "anyOf": [
            {
              "maxLength": 120,
              "minLength": 1,
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Firmware"
        },
        "installed_identity_confirmed": {
          "default": false,
          "title": "Installed Identity Confirmed",
          "type": "boolean"
        }
      },
      "required": [
        "id",
        "model",
        "source"
      ],
      "title": "InstalledEquipment",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "current": {
      "$ref": "#/$defs/CatalogEdition",
      "description": "Caller-selected current XLSX edition, effective date and explicit body sheet/header/end rows and identity columns. Complete confirms all relevant body tables are included. Select formal listing rows only, not notes or cover sheets. Effective date columns, if provided, accept Excel dates, YYYY-MM-DD or MM/DD/YYYY; otherwise membership dates are based on edition date only. Firmware column is optional and must be an exact family label if provided."
    },
    "equipment": {
      "description": "Up to 100 distinct caller-transcribed equipment identities (unique id, model, source, optional manufacturer and firmware). Confirm actual installed identity only after checking field evidence, not application or cover sheet alone. Use the full exact manufacturer/model text; matching is case-sensitive after trimming outer whitespace.",
      "items": {
        "$ref": "#/$defs/InstalledEquipment"
      },
      "maxItems": 100,
      "minItems": 1,
      "title": "Equipment",
      "type": "array"
    },
    "as_of": {
      "description": "Review date for edition and row-effective-date comparisons, YYYY-MM-DD.",
      "format": "date",
      "title": "As Of",
      "type": "string"
    },
    "previous": {
      "anyOf": [
        {
          "$ref": "#/$defs/CatalogEdition"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional older edition with explicit body ranges; only historical evidence, never current eligibility. Prior row dates are checked against the review date to allow documented addenda after original publication."
    },
    "current_edition_confirmed": {
      "default": false,
      "description": "Caller confirms selected edition is in force on as_of and no successor supersedes it. Defaults false; tool does not establish this independently.",
      "title": "Current Edition Confirmed",
      "type": "boolean"
    },
    "offset": {
      "default": 0,
      "description": "Zero-based equipment detail offset for identical inputs.",
      "maximum": 100,
      "minimum": 0,
      "title": "Offset",
      "type": "integer"
    },
    "limit": {
      "default": 10,
      "description": "Maximum detail records, additionally limited by output character budget.",
      "maximum": 25,
      "minimum": 1,
      "title": "Limit",
      "type": "integer"
    }
  },
  "required": [
    "current",
    "equipment",
    "as_of"
  ],
  "title": "audit_catalog_membership_input",
  "type": "object"
}
```

## `calculate_wind_patch_transfer`

- 模块：`tools.engineering.wind_wall`
- 描述：Compute gross facade patch pressures and simple-span roof/base reactions including parapet lever action. Applies caller-specified exposure, elevation, pressure/load factors; torsion uses projected factored resultant. No internal pressure added; caller confirms its cancellation. CSV patch IDs use panel-band convention.
- 返回：Strength-level roof velocity pressure, case count and output path. Transfer each case ID, line_loads_kip_per_ft and torque_kip_ft to the structured diaphragm solver. No code or permit determination.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "Panel": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "line": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Line",
          "type": "string"
        },
        "s0_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "S0 Ft",
          "type": "number"
        },
        "s1_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "S1 Ft",
          "type": "number"
        },
        "thickness_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Thickness In",
          "type": "number"
        },
        "top_z_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Top Z Ft",
          "type": "number"
        },
        "openings_ft": {
          "description": "Opening horizontal extents measured along wall line, not panel-local; vertical dimensions not used for pier strips",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "maximum": 1000000000.0,
                "minimum": 0,
                "type": "number"
              },
              {
                "maximum": 1000000000.0,
                "minimum": 0,
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 20,
          "title": "Openings Ft",
          "type": "array"
        }
      },
      "required": [
        "id",
        "line",
        "s0_ft",
        "s1_ft",
        "thickness_in",
        "top_z_ft"
      ],
      "title": "Panel",
      "type": "object"
    },
    "WindBand": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "lower_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Lower Ft",
          "type": "number"
        },
        "upper_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Upper Ft",
          "type": "number"
        }
      },
      "required": [
        "id",
        "lower_ft",
        "upper_ft"
      ],
      "title": "WindBand",
      "type": "object"
    },
    "WindCase": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "azimuth_deg": {
          "exclusiveMaximum": 360,
          "minimum": 0,
          "title": "Azimuth Deg",
          "type": "number"
        },
        "pressure_factor": {
          "default": 1,
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Pressure Factor",
          "type": "number"
        },
        "eccentricity_fraction": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": -1000000000.0,
          "title": "Eccentricity Fraction",
          "type": "number"
        },
        "perpendicular_width_ft": {
          "default": 0,
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Perpendicular Width Ft",
          "type": "number"
        }
      },
      "required": [
        "id",
        "azimuth_deg"
      ],
      "title": "WindCase",
      "type": "object"
    },
    "WindInput": {
      "additionalProperties": false,
      "properties": {
        "lines": {
          "items": {
            "$ref": "#/$defs/WindLine"
          },
          "maxItems": 60,
          "minItems": 1,
          "title": "Lines",
          "type": "array"
        },
        "panels": {
          "items": {
            "$ref": "#/$defs/Panel"
          },
          "maxItems": 400,
          "minItems": 1,
          "title": "Panels",
          "type": "array"
        },
        "bands": {
          "items": {
            "$ref": "#/$defs/WindBand"
          },
          "maxItems": 30,
          "minItems": 1,
          "title": "Bands",
          "type": "array"
        },
        "roof_height_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Roof Height Ft",
          "type": "number"
        },
        "wind_speed_mph": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Wind Speed Mph",
          "type": "number"
        },
        "kzt": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Kzt",
          "type": "number"
        },
        "kd": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Kd",
          "type": "number"
        },
        "ke": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Ke",
          "type": "number"
        },
        "kz_coefficient": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Kz Coefficient",
          "type": "number"
        },
        "kz_gradient_height_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Kz Gradient Height Ft",
          "type": "number"
        },
        "kz_exponent": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Kz Exponent",
          "type": "number"
        },
        "kz_min_height_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Kz Min Height Ft",
          "type": "number"
        },
        "load_factor": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Load Factor",
          "type": "number"
        },
        "parapet_band": {
          "default": "P",
          "maxLength": 64,
          "minLength": 1,
          "title": "Parapet Band",
          "type": "string"
        },
        "cases": {
          "items": {
            "$ref": "#/$defs/WindCase"
          },
          "maxItems": 24,
          "minItems": 1,
          "title": "Cases",
          "type": "array"
        }
      },
      "required": [
        "lines",
        "panels",
        "bands",
        "roof_height_ft",
        "wind_speed_mph",
        "kzt",
        "kd",
        "ke",
        "kz_coefficient",
        "kz_gradient_height_ft",
        "kz_exponent",
        "kz_min_height_ft",
        "load_factor",
        "cases"
      ],
      "title": "WindInput",
      "type": "object"
    },
    "WindLine": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "length_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Length Ft",
          "type": "number"
        },
        "inward_normal": {
          "maxItems": 2,
          "minItems": 2,
          "prefixItems": [
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            },
            {
              "maximum": 1000000000.0,
              "minimum": -1000000000.0,
              "type": "number"
            }
          ],
          "title": "Inward Normal",
          "type": "array"
        }
      },
      "required": [
        "id",
        "length_ft",
        "inward_normal"
      ],
      "title": "WindLine",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "model": {
      "$ref": "#/$defs/WindInput",
      "description": "Wall lines, full panel extents, wall elevation bands, pressure parameters and wind cases. Panel extents must partition each line. Explicit load factor (1 strength or e.g. 0.6 ASD); torsion eccentricity is signed fraction of perpendicular width."
    },
    "coefficients_path": {
      "description": "Task-container UTF-8 CSV with patch_id, azimuth_deg, cp; exact azimuth match, no interpolation. Parapet coefficients are net values, other coefficients referenced to mean roof height.",
      "title": "Coefficients Path",
      "type": "string"
    },
    "output_path": {
      "description": "Task JSON file with pressures, signed transfers and line loads, in kip/ft, plus torque in kip-ft for each case.",
      "title": "Output Path",
      "type": "string"
    }
  },
  "required": [
    "model",
    "coefficients_path",
    "output_path"
  ],
  "title": "calculate_wind_patch_transfer_input",
  "type": "object"
}
```

## `check_independent_wall_panels`

- 模块：`tools.engineering.wind_wall`
- 描述：Generate independent cantilever piers from opening strips; optionally check panel connection and stability demands from structured diaphragm results. No panel-to-panel shear transfer, gross panel weight, signed pier shear summed per panel before envelope. Caller supplies allowable basis and all vendor limits.
- 返回：Output path, pier count, ignored leg count, and panel check failure count if demands provided. To build the structured solver input, select id, line, station_ft and stiffness_kip_per_in from each pier. No connection approval; excludes out-of-plane behavior and anchor detailing.
- 执行上下文：TaskBridge 会话注入

```json
{
  "$defs": {
    "Panel": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Id",
          "type": "string"
        },
        "line": {
          "maxLength": 64,
          "minLength": 1,
          "title": "Line",
          "type": "string"
        },
        "s0_ft": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "S0 Ft",
          "type": "number"
        },
        "s1_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "S1 Ft",
          "type": "number"
        },
        "thickness_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Thickness In",
          "type": "number"
        },
        "top_z_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Top Z Ft",
          "type": "number"
        },
        "openings_ft": {
          "description": "Opening horizontal extents measured along wall line, not panel-local; vertical dimensions not used for pier strips",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "maximum": 1000000000.0,
                "minimum": 0,
                "type": "number"
              },
              {
                "maximum": 1000000000.0,
                "minimum": 0,
                "type": "number"
              }
            ],
            "type": "array"
          },
          "maxItems": 20,
          "title": "Openings Ft",
          "type": "array"
        }
      },
      "required": [
        "id",
        "line",
        "s0_ft",
        "s1_ft",
        "thickness_in",
        "top_z_ft"
      ],
      "title": "Panel",
      "type": "object"
    },
    "PanelRules": {
      "additionalProperties": false,
      "properties": {
        "roof_height_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Roof Height Ft",
          "type": "number"
        },
        "concrete_e_ksi": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Concrete E Ksi",
          "type": "number"
        },
        "concrete_g_ksi": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Concrete G Ksi",
          "type": "number"
        },
        "shear_flexibility_factor": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Shear Flexibility Factor",
          "type": "number"
        },
        "min_leg_width_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Min Leg Width Ft",
          "type": "number"
        },
        "weight_pcf": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Weight Pcf",
          "type": "number"
        },
        "dead_factor": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Dead Factor",
          "type": "number"
        },
        "embed_capacity_kip": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Embed Capacity Kip",
          "type": "number"
        },
        "max_embed_spacing_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Max Embed Spacing Ft",
          "type": "number"
        },
        "min_embeds": {
          "maximum": 100,
          "minimum": 0,
          "title": "Min Embeds",
          "type": "integer"
        },
        "base_capacity_kip_per_ft": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Base Capacity Kip Per Ft",
          "type": "number"
        },
        "tiedown_capacity_kip": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Tiedown Capacity Kip",
          "type": "number"
        },
        "embed_cost": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Embed Cost",
          "type": "number"
        },
        "tiedown_cost": {
          "maximum": 1000000000.0,
          "minimum": 0,
          "title": "Tiedown Cost",
          "type": "number"
        },
        "max_drift_in": {
          "maximum": 1000000000.0,
          "minimum": 1e-09,
          "title": "Max Drift In",
          "type": "number"
        }
      },
      "required": [
        "roof_height_ft",
        "concrete_e_ksi",
        "concrete_g_ksi",
        "shear_flexibility_factor",
        "min_leg_width_ft",
        "weight_pcf",
        "dead_factor",
        "embed_capacity_kip",
        "max_embed_spacing_ft",
        "min_embeds",
        "base_capacity_kip_per_ft",
        "tiedown_capacity_kip",
        "embed_cost",
        "tiedown_cost",
        "max_drift_in"
      ],
      "title": "PanelRules",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "panels": {
      "description": "Panel geometry and opening horizontal intervals in wall-line coordinates; union overlapping openings before calling.",
      "items": {
        "$ref": "#/$defs/Panel"
      },
      "maxItems": 400,
      "minItems": 1,
      "title": "Panels",
      "type": "array"
    },
    "rules": {
      "$ref": "#/$defs/PanelRules",
      "description": "Concrete properties, shear flexibility, minimum pier width, gross-weight factor, allowable embed/base/tiedown capacities, spacing and unit costs, drift limit."
    },
    "output_path": {
      "description": "Task JSON file containing pier IDs, positions, stiffness, ignored legs and optional panel checks.",
      "title": "Output Path",
      "type": "string"
    },
    "diaphragm_results_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional structured diaphragm result JSON (same pier IDs and stiffnesses, ASD demands); omit to only generate piers. Caller must confirm load basis before use.",
      "title": "Diaphragm Results Path"
    }
  },
  "required": [
    "panels",
    "rules",
    "output_path"
  ],
  "title": "check_independent_wall_panels_input",
  "type": "object"
}
```

## `solve_structured_diaphragm`

- 模块：`tools.engineering.structured_diaphragm`
- 描述：Solve one structured square-mesh orthotropic Q4 diaphragm with independent wall piers, chord bars and uniform inward-normal wall-line loads. Uses compact banded Cholesky instead of a dense matrix. Supports area-weighted torsion, station shear recovery, support-relative displacement and signed equilibrium. Run separate mesh levels for convergence; no automatic design optimization.
- 返回：Output path, mesh counts, band storage, maximum residual and maximum unit shear. Numerical solution does not establish model or code compliance.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "model_path": {
      "description": "Task JSON file with outline_ft polygon, optional openings_ft polygons and origin_ft, mesh_size_ft, axial_x_kip_per_ft, axial_y_kip_per_ft, zones [{id,polygon_ft,g_prime_kip_per_in,capacity_asd_plf?}], walls [{id,start_ft,end_ft,inward_normal}], bars [{id,start_ft,end_ft,ea_kip,tension_capacity_kip?,compression_capacity_kip?}], piers [{id,line,station_ft,stiffness_kip_per_in}], cases [{id,line_loads_kip_per_ft map,torque_kip_ft?}], optional station_fractions, displacement_limit_in and pier_drift_limit_in. All lines axis-aligned and grid-aligned; stations measured from wall start. Cases must specify every wall, even zero. Load factor already applied upstream. Limits: 10000 bounding cells, 16000 active DOFs, 3 million band entries, 500 million DOF-times-bandwidth-squared, 24 cases.",
      "title": "Model Path",
      "type": "string"
    },
    "output_path": {
      "description": "Task JSON file for per-case line reactions, station shears, zone peaks, chord and pier demands, displacement and equilibrium; compact, no full nodal field.",
      "title": "Output Path",
      "type": "string"
    }
  },
  "required": [
    "model_path",
    "output_path"
  ],
  "title": "solve_structured_diaphragm_input",
  "type": "object"
}
```

## `read_ifc_property_sets`

- 模块：`tools.cad_bim.ifc_properties`
- 描述：Collect direct instance IFC property sets and scalar properties with source STEP IDs. Also identifies direct opening-to-parent void relations. Does not evaluate geometry or infer units; unsupported property types are preserved as raw text.
- 返回：Output path, input entity count and number of object/property-set rows. Maximum 5000 rows and 8 MB output.
- 执行上下文：TaskBridge 会话注入

```json
{
  "additionalProperties": false,
  "properties": {
    "path": {
      "description": "Task text IFC, <=8 MiB, <=80000 entities (simple STEP records).",
      "title": "Path",
      "type": "string"
    },
    "output_path": {
      "description": "Task JSON output file with object names/IDs, property-set names/IDs, properties and opening parent IDs.",
      "title": "Output Path",
      "type": "string"
    },
    "property_set_names": {
      "default": [],
      "description": "Exact property set names; empty means all direct property sets.",
      "items": {
        "type": "string"
      },
      "maxItems": 30,
      "title": "Property Set Names",
      "type": "array"
    },
    "entity_types": {
      "default": [],
      "description": "Exact IFC entity types (case insensitive); empty means all.",
      "items": {
        "type": "string"
      },
      "maxItems": 30,
      "title": "Entity Types",
      "type": "array"
    }
  },
  "required": [
    "path",
    "output_path"
  ],
  "title": "read_ifc_property_sets_input",
  "type": "object"
}
```
