# Feature: residence-periods, Property 31: Observations fill an empty documented core and never touch a bound that is set
"""Property-based test for the documented core after attaching observations.

Feature: residence-periods, Property 31: Observations fill an empty documented core and never touch a bound that is set

After attaching observations, `start.latest` equals min(observed_from) only when no value
was stored, `end.earliest` equals max(observed_to) only when no value was stored, a stored
value (entered by the user) is never replaced, and `start.earliest`/`end.latest` are NEVER
touched.

**Validates: Requirements 9.5, 16.3, 16.4, 16.5, 16.6, 16.9, 16.11**
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from slaktbusken.model.residence import Observation, ResidenceFact, core_aggregate
from slaktbusken.services.residence_edit_ops import attach_observations
from tests.test_model.residence_strategies import observations, residence_facts


def _is_empty(value: str | None) -> bool:
    return value is None or value.strip() == ""


class TestCoreFillProperty:
    """Property 31: Observations fill an empty documented core and never touch a bound that is set.

    **Validates: Requirements 9.5, 16.3, 16.4, 16.5, 16.6, 16.9, 16.11**
    """

    @given(
        fact=residence_facts(
            include_many_observations=False,
            max_observations=4,
            include_blank_references=False,
            shape="ordered",
        ),
        new_obs=st.lists(
            observations(shape="ordered"),
            min_size=1,
            max_size=5,
        ),
    )
    @settings(max_examples=100, deadline=None)
    def test_observations_fill_empty_core_and_never_touch_set_bounds(
        self,
        fact: ResidenceFact,
        new_obs: list[Observation],
    ) -> None:
        """Attaching observations fills only empty core bounds and never changes outer bounds.

        Feature: residence-periods, Property 31: Observations fill an empty documented core and never touch a bound that is set

        **Validates: Requirements 9.5, 16.3, 16.4, 16.5, 16.6, 16.9, 16.11**
        """
        result = attach_observations(fact, new_obs)

        # Outer bounds are never touched (Req 16.3).
        assert result.start.earliest == fact.start.earliest
        assert result.end.latest == fact.end.latest

        agg_from, agg_to = core_aggregate(list(fact.observations) + list(new_obs))

        # start.latest: kept when set, aggregate only when nothing was stored (Req 16.4).
        if _is_empty(fact.start.latest):
            assert result.start.latest == agg_from
        else:
            assert result.start.latest == fact.start.latest

        # end.earliest: kept when set, aggregate only when nothing was stored (Req 16.4).
        if _is_empty(fact.end.earliest):
            assert result.end.earliest == agg_to
        else:
            assert result.end.earliest == fact.end.earliest

        # The observations are appended in order, whatever happens to the bounds.
        assert result.observations[: len(fact.observations)] == list(fact.observations)
        assert result.observations[len(fact.observations):] == list(new_obs)