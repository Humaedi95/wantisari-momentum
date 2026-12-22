"""Unit tests for the Wantisari Momentum strategy pieces."""

import re
import unittest

from bind import bind_nonce
from bot import format_qty, momentum_score, tranche_weights


def quote(last, open_, vwap):
    return {"last": last, "open": open_, "vwap": vwap, "bid": last, "ask": last}


class MomentumScoreTest(unittest.TestCase):
    def test_flat_market_scores_zero(self):
        self.assertAlmostEqual(momentum_score(quote(100, 100, 100)), 0.0)

    def test_uptrend_scores_positive(self):
        self.assertGreater(momentum_score(quote(102, 100, 101)), 0.0)

    def test_downtrend_scores_negative(self):
        self.assertLess(momentum_score(quote(98, 100, 99)), 0.0)


class TrancheWeightsTest(unittest.TestCase):
    def test_weights_sum_to_one_and_respect_caps(self):
        market = {
            "BTC-USD": quote(101, 100, 100.5),
            "ETH-USD": quote(100.2, 100, 100.1),
            "SOL-USD": quote(99.9, 100, 100.0),
        }
        weights, _scores = tranche_weights(market)
        self.assertAlmostEqual(sum(weights.values()), 1.0, places=9)
        for weight in weights.values():
            self.assertLessEqual(weight, 0.75)
            self.assertGreater(weight, 0.0)
        self.assertEqual(max(weights, key=weights.get), "BTC-USD")

    def test_clear_downtrend_is_dropped(self):
        market = {
            "BTC-USD": quote(101, 100, 100.5),
            "ETH-USD": quote(98, 100, 99.0),
            "SOL-USD": quote(100.1, 100, 100.0),
        }
        weights, _scores = tranche_weights(market)
        self.assertNotIn("ETH-USD", weights)

    def test_all_falling_takes_reduced_book(self):
        market = {
            "BTC-USD": quote(98, 100, 99.0),
            "ETH-USD": quote(97, 100, 98.5),
            "SOL-USD": quote(96, 100, 98.0),
        }
        weights, _scores = tranche_weights(market)
        self.assertEqual(weights, {"BTC-USD": 0.5})


class BindNonceTest(unittest.TestCase):
    def test_nonce_shape(self):
        nonce = bind_nonce("predicted-crypto-race-02", "acct-1", "agt_1")
        self.assertRegex(nonce, r"^mf1:[a-z2-7]{40}$")
        self.assertEqual(len(nonce), 44)

    def test_nonce_is_deterministic_and_specific(self):
        first = bind_nonce("predicted-crypto-race-02", "acct-1", "agt_1")
        again = bind_nonce("predicted-crypto-race-02", "acct-1", "agt_1")
        other = bind_nonce("predicted-crypto-race-02", "acct-1", "agt_2")
        self.assertEqual(first, again)
        self.assertNotEqual(first, other)


class FormatQtyTest(unittest.TestCase):
    def test_trims_trailing_zeros(self):
        self.assertEqual(format_qty(0.01000000), "0.01")
        self.assertEqual(format_qty(2.0), "2")
        self.assertTrue(re.fullmatch(r"\d+(\.\d+)?", format_qty(0.12345678)))


if __name__ == "__main__":
    unittest.main()
