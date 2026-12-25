import pytest

from bmv.book import Book, Windows


def test_synthetic_book_meets_the_contract(book):
    book.validate()
    assert book.span(12, 15) == "q12-15" and book.label(19) == "q19"


def test_contract_violations_fail_loudly(book):
    broken = Book(obs=book.obs.drop(columns=["dpd30"]), loans=book.loans, defaults=book.defaults, z=book.z, n_q=book.n_q)
    with pytest.raises(ValueError, match="dpd30"):
        broken.validate()
    with pytest.raises(ValueError, match="one value per quarter"):
        Book(obs=book.obs, loans=book.loans, defaults=book.defaults, z=book.z[:-1], n_q=book.n_q).validate()


def test_windows_leave_a_full_12_month_outcome():
    Windows().check(24)
    with pytest.raises(ValueError):
        Windows(recovery=21).check(24)          # q21-24 needs a 25th quarter
    with pytest.raises(ValueError):
        Windows(in_sample=14).check(24)         # in-sample window would cross dev_end


def test_calendar_labels_name_the_windows(book):
    labels = [f"{2000 + i // 4}Q{i % 4 + 1}" for i in range(book.n_q)]
    real = Book(obs=book.obs, loans=book.loans, defaults=book.defaults, z=book.z, n_q=book.n_q, labels=labels)
    assert real.span(16, 19) == "2004Q1-2004Q4"
