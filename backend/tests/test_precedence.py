"""Precedence rules for choosing a primary category when one review raises several topics."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from prompts import FEW_SHOT_EXAMPLES  # noqa: E402
from taxonomy import CATEGORIES, CATEGORY_PRECEDENCE, PRECEDENCE_RANK, apply_precedence  # noqa: E402


def test_precedence_covers_every_category_exactly_once():
    assert sorted(CATEGORY_PRECEDENCE) == sorted(CATEGORIES)
    assert len(CATEGORY_PRECEDENCE) == len(set(CATEGORY_PRECEDENCE))


def test_single_category_is_untouched():
    assert apply_precedence("Offers & Discounts", []) == ("Offers & Discounts", [])


def test_higher_precedence_secondary_is_promoted():
    """The motivating case: 'I can't log in and I'm getting a billing issue'."""
    assert apply_precedence("App/Technical Issues", ["Payment Issues"]) == (
        "Payment Issues",
        ["App/Technical Issues"],
    )


def test_already_correct_order_is_left_alone():
    assert apply_precedence("Payment Issues", ["App/Technical Issues"]) == (
        "Payment Issues",
        ["App/Technical Issues"],
    )


def test_three_categories_are_fully_ranked():
    primary, secondaries = apply_precedence(
        "Pricing & Charges", ["Customer Support & Refunds", "Delivery Experience"]
    )
    assert primary == "Delivery Experience"
    assert secondaries == ["Customer Support & Refunds", "Pricing & Charges"]


def test_duplicate_category_is_dropped():
    assert apply_precedence("Payment Issues", ["Payment Issues"]) == ("Payment Issues", [])


def test_general_praise_never_outranks_a_specific_topic():
    primary, secondaries = apply_precedence(
        "General Praise / Positive Experience", ["Delivery Experience"]
    )
    assert primary == "Delivery Experience"
    assert secondaries == ["General Praise / Positive Experience"]


def test_result_is_order_independent():
    """Same topics in either order must resolve to the same primary."""
    a = apply_precedence("Food/Order Quality", ["Delivery Experience"])
    b = apply_precedence("Delivery Experience", ["Food/Order Quality"])
    assert a == b


@pytest.mark.parametrize("example", FEW_SHOT_EXAMPLES, ids=lambda e: e["output"]["primary_category"])
def test_few_shot_examples_obey_precedence(example):
    """The examples we teach the model must match what the pipeline enforces afterwards."""
    output = example["output"]
    primary, secondaries = apply_precedence(output["primary_category"], output["secondary_categories"])
    assert primary == output["primary_category"]
    assert secondaries == output["secondary_categories"]


def test_few_shot_secondaries_are_listed_in_precedence_order():
    for example in FEW_SHOT_EXAMPLES:
        secondaries = example["output"]["secondary_categories"]
        ranks = [PRECEDENCE_RANK[c] for c in secondaries]
        assert ranks == sorted(ranks)
