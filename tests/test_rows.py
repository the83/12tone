import pytest

from twelvetone import rows


def test_parse_numeric_names_and_te():
    assert rows.parse_row("0 11 7 8 3 1 2 10 6 5 4 9") == [0, 11, 7, 8, 3, 1, 2, 10, 6, 5, 4, 9]
    assert rows.parse_row("0,e,7,8,3,1,2,t,6,5,4,9") == [0, 11, 7, 8, 3, 1, 2, 10, 6, 5, 4, 9]
    assert rows.parse_row("C B G Ab Eb C# D Bb F# F E A") == [0, 11, 7, 8, 3, 1, 2, 10, 6, 5, 4, 9]


@pytest.mark.parametrize("bad", ["0 1 2", "0 0 1 2 3 4 5 6 7 8 9 10", "C D X"])
def test_parse_rejects_non_rows(bad):
    with pytest.raises(ValueError):
        rows.parse_row(bad)


def test_forms_are_48_permutations_with_correct_relations():
    row = [0, 11, 7, 8, 3, 1, 2, 10, 6, 5, 4, 9]
    f = rows.forms(row)
    assert len(f) == 48
    assert all(sorted(v) == list(range(12)) for v in f.values())
    assert f["P0"] == row
    assert f["I0"] == [(-pc) % 12 for pc in row]
    assert f["R3"] == f["P3"][::-1]
    assert f["RI5"] == f["I5"][::-1]


def test_matrix_diagonal_is_constant():
    m = rows.matrix([4, 5, 7, 1, 6, 3, 8, 2, 11, 0, 9, 10])
    assert len({m[i][i] for i in range(12)}) == 1
    assert all(sorted(r) == list(range(12)) for r in m)
    assert all(sorted(col) == list(range(12)) for col in zip(*m))


def test_derive_row_keeps_head_and_completes():
    row = rows.derive_row([7, 7, 9, 11, 0, 2, 4, 5], head=4)
    assert row[:4] == [7, 9, 11, 0]
    assert sorted(row) == list(range(12))


def test_derive_row_empty_melody():
    assert sorted(rows.derive_row([])) == list(range(12))
