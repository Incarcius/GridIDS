"""Small dataset-free checks for the published evaluation protocol."""
import unittest
from unittest.mock import patch

import numpy as np

from baseline import impute, split
from demo import ANGLES, FEATURES, LOGS, power_components, two_step


class ProtocolTests(unittest.TestCase):
    def test_power_pairs_each_phase_and_ignores_shared_reference_rotation(self):
        x = np.zeros((1, 56))
        x[0, :24] = np.arange(1, 25)
        angles = x[:, 32:].reshape(4, 6)
        angles[:, :3] = [0, 90, -90]
        power = power_components(x)
        products = x[0, :24].reshape(4, 6)
        products = products[:, :3] * products[:, 3:]
        np.testing.assert_allclose(power[:, 32:44].reshape(4, 3), products * [1, 0, 0], atol=1e-10)
        np.testing.assert_allclose(power[:, 44:].reshape(4, 3), products * [0, 1, -1], atol=1e-10)
        angles[:] = (angles + 170 + 180) % 360 - 180
        np.testing.assert_allclose(power_components(x), power, atol=1e-10)

    def test_angles_reach_only_the_second_decision(self):
        fields = FEATURES + LOGS + ANGLES
        self.assertEqual(len(set(fields)), 56)
        x = np.arange(4 * len(fields)).reshape(4, len(fields))
        y = np.array([0, 1, 2, 2])
        with patch("demo.fit_forest") as fit:
            gate, diagnosis = unittest.mock.Mock(), unittest.mock.Mock()
            gate.predict.return_value = np.array([True, False])
            diagnosis.classes_ = np.array([0, 1])
            diagnosis.predict_proba.return_value = np.array([[0.25, 0.75]])
            fit.side_effect = [gate, diagnosis]
            predicted, _ = two_step(x, y, x[:2])
        np.testing.assert_array_equal(fit.call_args_list[0].args[0], x[:, :24])
        np.testing.assert_array_equal(fit.call_args_list[1].args[0], x[:2])
        np.testing.assert_array_equal(diagnosis.predict_proba.call_args.args[0], x[:1])
        np.testing.assert_array_equal(predicted, [1, 2])

    def test_published_scenarios_and_file_boundaries(self):
        attacks = [7, 8, 9, 10, 11, 12, *range(15, 31), *range(35, 41)]
        faults = list(range(1, 7))
        markers = attacks + faults + [13, 14, 41]
        ids = np.tile(markers, 15)
        files = np.repeat(np.arange(1, 16), len(markers))
        train, test, labels = split(ids, files)
        held = {2, 5, 7, 11, 17, 21, 25, 29, 37}
        expected_train = (files <= 12) & ~np.isin(ids, sorted(held | {13, 14}))
        expected_test = (files >= 13) & np.isin(ids, sorted(held | {41}))
        np.testing.assert_array_equal(train, expected_train)
        np.testing.assert_array_equal(test, expected_test)
        np.testing.assert_array_equal(labels, np.tile([0]*28 + [1]*6 + [-1, -1, 2], 15))

    def test_missing_test_readings_use_training_medians(self):
        train = np.array([[2., np.nan], [6., 9.]])
        test = np.array([[1000., 2000.], [np.nan, np.nan]])
        filled_train, filled_test = impute(train, test)
        np.testing.assert_array_equal(filled_test[1], [4., 9.])
        np.testing.assert_array_equal(filled_train[0], [2., 9.])
