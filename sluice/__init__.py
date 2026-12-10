# SPDX-License-Identifier: GPL-3.0-or-later
"""Sluice: a virtual audio mixer for PipeWire.

Since 0.15.0-beta.17 Sluice is a Rust program (bin/sluice-window and bin/sluice-cli). What is left here is only a bridge
for copies installed before then: their Python updater reads the version from this file, tries out the new version by
importing a few modules, and starts it again with Python. The bridge passes everything on to bin/sluice. Nothing else of
Sluice is Python, and the bridge goes in a later version."""

__version__ = "0.15.0-beta.21"
