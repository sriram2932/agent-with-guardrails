"""Calculator: valid arithmetic and rejected input."""

import pytest

from agent.tools import calculator


def test_add_and_multiply_order():
    assert calculator("2 + 3 * 4")["result"] == 14


def test_parentheses():
    assert calculator("(2 + 3) * 4")["result"] == 20


def test_power_and_modulo():
    assert calculator("2 ** 3")["result"] == 8
    assert calculator("10 % 3")["result"] == 1


def test_division_and_negative():
    assert calculator("10 / 4")["result"] == 2.5
    assert calculator("-5 + 3")["result"] == -2


def test_name_rejected():
    with pytest.raises(ValueError):
        calculator("x + 1")


def test_function_call_rejected():
    with pytest.raises(ValueError):
        calculator("abs(-5)")


def test_import_rejected():
    with pytest.raises(ValueError):
        calculator("__import__('os').system('ls')")


def test_empty_rejected():
    with pytest.raises(ValueError):
        calculator("   ")


def test_division_by_zero_rejected():
    with pytest.raises(ValueError, match="Division by zero"):
        calculator("1 / 0")


def test_huge_exponent_rejected():
    with pytest.raises(ValueError):
        calculator("2 ** 101")
