# CTkForge

Custom extension widgets for [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter): a high-performance table, responsive thumbnail gallery grid, popup messageboxes, and a numeric spinbox.

[![PyPI version](https://img.shields.io/pypi/v/ctkforge.svg)](https://pypi.org/project/ctkforge/)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

![CTkForge CustomTkinter widgets preview: table, thumbnail gallery grid, popup messagebox dialog, and numeric spinbox](docs/assets/ctkforge-customtkinter-widgets.jpg)

## Installation

```bash
pip install ctkforge
```

## Components

| Component | Description | Documentation |
| :--- | :--- | :--- |
| [**CTkTable**](docs/table.md) | High-performance table with live filtering, sorting, row/cell selection, cell editing, and clipboard support. | [API Reference](docs/table.md) • [User Guide](docs/table_user_guide.md) |
| [**CTkGallery**](docs/gallery.md) | Virtualized, auto-reflowing image card-grid with built-in sorting/filtering, thumbnail caching, and corner controls. | [API Reference](docs/gallery.md) • [User Guide](docs/gallery_user_guide.md) |
| [**CTkPopup**](docs/popup.md) | Modern modal dialogs for alerts, confirmations, and errors with auto-scrolling and keyboard shortcuts. | [API Reference](docs/popup.md) • [User Guide](docs/popup_user_guide.md) |
| [**CTkSpinbox**](docs/spinbox.md) | Numeric input widget with classic arrow steppers, mouse wheel control, limits, and custom steps. | [API Reference](docs/spinbox.md) |
| [**Utilities**](docs/utilities.md) | High-DPI screen coordinate unscaling (`unscale`) and PyInstaller asset path resolution (`resource_path`). | [Utilities Reference](docs/utilities.md) |

### CustomTkinter Table

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/assets/customtkinter-table.png" alt="CTkTable - CustomTkinter table widget with custom styling, progress bars, and column visibility" width="420">
    </td>
    <td width="50%" valign="top">
      <p><a href="docs/table.md"><strong>CTkTable</strong></a> is a fast CustomTkinter table widget built for responsive desktop apps.</p>
      <ul>
        <li>Smart column sorting &amp; column visibility</li>
        <li>Row and cell selection with inline editing</li>
        <li>Per-cell styling &amp; progress bars</li>
        <li>Clipboard copy support (Ctrl+C)</li>
      </ul>
      <p><a href="docs/table.md">API Reference</a> • <a href="docs/table_user_guide.md">User Guide</a></p>
    </td>
  </tr>
</table>

### CustomTkinter Thumbnail Gallery & Responsive Image Grid

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/assets/customtkinter-thumbnail-gallery-grid.png" alt="CTkGallery - CustomTkinter scrollable frame responsive thumbnail gallery and image grid tile view" width="420">
    </td>
    <td width="50%" valign="top">
      <p><a href="docs/gallery.md"><strong>CTkGallery</strong></a> is a CustomTkinter virtualized, scrollable frame image grid and tile view that auto-reflows dynamically as the window resizes.</p>
      <ul>
        <li>Dynamic, responsive thumbnail grid</li>
        <li>Virtualized rendering &amp; thumbnail caching</li>
        <li>Explorer-style gap spacing</li>
        <li>Built-in corner controls (checkbox, expand, remove)</li>
      </ul>
      <p><a href="docs/gallery.md">API Reference</a> • <a href="docs/gallery_user_guide.md">User Guide</a></p>
    </td>
  </tr>
</table>

### CustomTkinter Popup & Messagebox

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/assets/customtkinter-popup-messagebox.png" alt="CTkPopup - CustomTkinter modal popup messagebox dialog for confirmations and alerts" width="420">
    </td>
    <td width="50%" valign="top">
      <p><a href="docs/popup.md"><strong>CTkPopup</strong></a> provides modern CustomTkinter modal popup dialogs and messageboxes for alerts, confirmations, and errors.</p>
      <ul>
        <li>Clean confirmation, alert &amp; error dialogs</li>
        <li>Auto-scrolling for long messages</li>
        <li>Keyboard shortcut support</li>
        <li>Matches your CustomTkinter theme</li>
      </ul>
      <p><a href="docs/popup.md">API Reference</a> • <a href="docs/popup_user_guide.md">User Guide</a></p>
    </td>
  </tr>
</table>

### CustomTkinter Spinbox

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/assets/customtkinter-spinbox.png" alt="CTkSpinbox - CustomTkinter numeric spinbox widget with arrow steppers" width="420">
    </td>
    <td width="50%" valign="top">
      <p><a href="docs/spinbox.md"><strong>CTkSpinbox</strong></a> is a CustomTkinter numeric input widget designed for clean, tactile number entry.</p>
      <ul>
        <li>Classic up/down arrow steppers</li>
        <li>Mouse wheel support</li>
        <li>Configurable min/max limits</li>
        <li>Custom step sizes</li>
      </ul>
      <p><a href="docs/spinbox.md">API Reference</a></p>
    </td>
  </tr>
</table>

---

<p align="center">Crafted and maintained by <b>Rafalus</b>. Happy forging!</p>
