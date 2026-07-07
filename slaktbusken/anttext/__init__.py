"""Släktbuske anträd-text format: strict ancestor-tree plain-text import/export.

The anträd-text format encodes a family tree as an indented list of persons,
each preceded by a relationship code (a per-character path from a root person:
``F``=far, ``M``=mor, ``B``=bror, ``S``=syster, ``s``=son, ``d``=dotter). See
``parser.py`` for the full grammar.
"""
