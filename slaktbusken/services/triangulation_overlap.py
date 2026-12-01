"""Shared-DNA totals of a triangulation, from the segments of several persons.

A triangulation is the part of the genome that *all* the persons share with the
kit owner. The pasted data holds, per match person, the segments that person
shares with the kit owner. The triangulated regions are therefore the
intersection of those segments over every person, chromosome by chromosome.

The centimorgan value of a region is not in the data. It is estimated from each
person's own segment: a segment of ``c`` cM spanning ``n`` base pairs is taken
to hold ``c * m / n`` cM in a part of ``m`` base pairs (a constant rate within
the segment). The persons' estimates of the same region differ a little, and
the lowest one is used, because a shared region cannot hold more than the
smallest of the segments it lies in.

Pure module: no Qt, no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from slaktbusken.services.dna_match_csv_parser import MatchSegmentRecord


@dataclass(frozen=True)
class OverlapRegion:
    """One region that every person shares."""

    chromosome: str
    start: int
    end: int
    centimorgans: float


@dataclass(frozen=True)
class TriangulationTotals:
    """The three figures of a triangulation, and the regions they come from."""

    shared_cm: float
    segment_count: int
    largest_segment_cm: float
    regions: tuple[OverlapRegion, ...]
    person_count: int


def _chromosome_key(chromosome: str) -> tuple[int, int, str]:
    """Natural order: 1 to 22, then X, Y, MT, then anything else."""
    name = chromosome.strip().upper()
    if name.isdigit():
        return (0, int(name), "")
    order = {"X": 1, "Y": 2, "XY": 3, "MT": 4, "M": 4}
    return (1, order.get(name, 99), name)


def _usable(segment: MatchSegmentRecord) -> bool:
    return segment.end_position > segment.start_position


def _intersect(
    regions: Sequence[tuple[int, int]],
    segments: Sequence[MatchSegmentRecord],
) -> list[tuple[int, int]]:
    """The parts of *regions* that lie inside some segment, merged."""
    pieces: list[tuple[int, int]] = []
    for r_start, r_end in regions:
        for segment in segments:
            start = max(r_start, segment.start_position)
            end = min(r_end, segment.end_position)
            if end > start:
                pieces.append((start, end))
    pieces.sort()
    merged: list[tuple[int, int]] = []
    for start, end in pieces:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _estimate_cm(
    region: tuple[int, int], segments: Sequence[MatchSegmentRecord]
) -> float:
    """cM of *region* according to one person's segments (constant rate per segment)."""
    r_start, r_end = region
    total = 0.0
    for segment in segments:
        length = segment.end_position - segment.start_position
        overlap = min(r_end, segment.end_position) - max(r_start, segment.start_position)
        if overlap > 0:
            total += segment.centimorgans * overlap / length
    return total


def compute_triangulation_totals(
    segments_by_person: Mapping[str, Sequence[MatchSegmentRecord]],
) -> TriangulationTotals:
    """The overlap of every person's segments and its totals.

    Only chromosomes where *every* person has a segment can hold a region. With
    one person the regions are that person's own segments. When nothing is
    shared the result has no regions and all three figures are zero.
    """
    people = [
        [s for s in segments if _usable(s)]
        for segments in segments_by_person.values()
    ]
    people = [segments for segments in people if segments]
    if not people:
        return TriangulationTotals(0.0, 0, 0.0, (), 0)

    per_chromosome: list[dict[str, list[MatchSegmentRecord]]] = []
    for segments in people:
        grouped: dict[str, list[MatchSegmentRecord]] = {}
        for segment in segments:
            grouped.setdefault(segment.chromosome.strip().upper(), []).append(segment)
        per_chromosome.append(grouped)

    common = set(per_chromosome[0])
    for grouped in per_chromosome[1:]:
        common &= set(grouped)

    regions: list[OverlapRegion] = []
    for chromosome in sorted(common, key=_chromosome_key):
        first = per_chromosome[0][chromosome]
        current = _intersect(
            [(s.start_position, s.end_position) for s in first], first
        )
        for grouped in per_chromosome[1:]:
            current = _intersect(current, grouped[chromosome])
            if not current:
                break
        for region in current:
            estimates = [
                _estimate_cm(region, grouped[chromosome]) for grouped in per_chromosome
            ]
            regions.append(
                OverlapRegion(chromosome, region[0], region[1], round(min(estimates), 2))
            )

    if not regions:
        return TriangulationTotals(0.0, 0, 0.0, (), len(people))
    return TriangulationTotals(
        shared_cm=round(sum(r.centimorgans for r in regions), 2),
        segment_count=len(regions),
        largest_segment_cm=max(r.centimorgans for r in regions),
        regions=tuple(regions),
        person_count=len(people),
    )