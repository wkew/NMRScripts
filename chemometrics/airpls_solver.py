"""Natural-order five-diagonal Cholesky for order-two airPLS."""

from math import inf, sqrt

import numpy as np


class SecondDifferenceSolver:
    def __init__(self, points):
        self.points = points

    def __call__(self, bands, rhs):
        n = self.points
        diagonal, sub_one, sub_two = bands.tolist()
        forward = rhs.tolist()

        # Store Cholesky bands over the penalty bands as they are consumed.
        pivot = diagonal[0]
        if not 0.0 < pivot < inf:
            raise np.linalg.LinAlgError("airPLS weighted band matrix is not positive definite")
        diag_old = diagonal[0] = sqrt(pivot)
        forward_old = forward[0] = forward[0] / diag_old

        factor_old = sub_one[0] = sub_one[0] / diag_old
        pivot = diagonal[1] - factor_old * factor_old
        if not 0.0 < pivot < inf:
            raise np.linalg.LinAlgError("airPLS weighted band matrix is not positive definite")
        diag_prev = diagonal[1] = sqrt(pivot)
        forward_prev = forward[1] = (forward[1] - factor_old * forward_old) / diag_prev

        for i in range(2, n):
            two = i - 2
            one = i - 1
            older = sub_two[two] / diag_old
            recent = (sub_one[one] - older * factor_old) / diag_prev
            pivot = diagonal[i] - older * older - recent * recent
            if not 0.0 < pivot < inf:
                raise np.linalg.LinAlgError("airPLS weighted band matrix is not positive definite")
            factor = sqrt(pivot)
            value = (forward[i] - older * forward_old - recent * forward_prev) / factor
            sub_two[two] = older
            sub_one[one] = recent
            diagonal[i] = factor
            forward[i] = value
            diag_old, diag_prev = diag_prev, factor
            forward_old, forward_prev = forward_prev, value
            factor_old = recent

        value_two = forward[n - 1] = forward[n - 1] / diagonal[n - 1]
        value_one = forward[n - 2] = (forward[n - 2] - sub_one[n - 2] * value_two) / diagonal[n - 2]
        for i in range(n - 3, -1, -1):
            value = (forward[i] - sub_two[i] * value_two - sub_one[i] * value_one) / diagonal[i]
            forward[i] = value
            value_two, value_one = value_one, value

        return np.asarray(forward)
