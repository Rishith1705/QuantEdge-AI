import io

import numpy as np
import pandas as pd
import pytest

from data.data_loader import load_csv
from data.validator import DataError, clean
from tests.helpers import random_market


def test_bad_rows_are_removed_and_counted():
    raw = random_market()
    raw.iloc[10, 3] = np.nan                    # blank close
    raw.iloc[20, 4] = 0                         # nothing traded
    raw.iloc[30, 1] = raw.iloc[30, 2] * 0.5     # high below low
    raw = pd.concat([raw, raw.iloc[[40]]])      # repeated day
    prices, quality = clean(raw)
    assert len(prices) == 697
    assert [v for k, v in quality.counts.items() if k.startswith("Removed")] == [0, 1, 1, 1, 1]


def test_double_split_is_undone():
    raw = random_market()
    raw.iloc[300:302, :4] /= 10
    raw.iloc[300:302, 4] *= 10
    prices, quality = clean(raw)
    pd.testing.assert_series_equal(prices.close, random_market().close, check_freq=False)
    assert quality.counts["Corrected: share split applied twice"] == 2


def test_false_open_is_replaced_but_the_close_never_is():
    index = random_market()
    raw = index.copy()
    raw.iloc[50, 0] *= 1.08
    raw.iloc[50, 1] = raw.iloc[50, 0]
    prices, _ = clean(raw, index)
    assert prices.open.iloc[50] == pytest.approx(index.open.iloc[50])
    assert prices.corrected.sum() == 1
    pd.testing.assert_series_equal(prices.close, raw.close, check_freq=False)


def test_days_without_an_index_price_are_removed():
    index = random_market()
    prices, quality = clean(index, index.drop(index.index[100]))
    assert index.index[100] not in prices.index
    assert quality.counts["Removed: no index price to check against"] == 1


@pytest.mark.parametrize("text", ["", "date,open\n2020-01-01,5", "a,b\n1,2",
                                  "date,open,high,low,close,volume\n2020-01-01,1,1,1,1,1"])
def test_unusable_uploads_give_a_clear_error(text):
    with pytest.raises(DataError):
        load_csv(io.StringIO(text))


def test_a_good_upload_loads():
    data = load_csv(io.StringIO(random_market().to_csv()), "mine.csv")
    assert len(data.prices) == 700 and "mine.csv" in data.source
