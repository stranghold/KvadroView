"""Solve for Planck-like constants using sample points."""

import numpy as np


# Sample data from screenshot (raw value -> Celsius)
RAW_VALUES = np.array([17548.0, 18004.0, 19032.0])
TEMP_C = np.array([-5.3, 2.9, 21.5])
TEMP_K = TEMP_C + 273.15


R1 = 2048.000501871109
R2 = 3.051758533842985e-05
A = R2 / R1


def residual(params: np.ndarray) -> np.ndarray:
    """Residual for simplified Planck-like relation."""

    B, C, O = params
    lhs = A * np.exp(B / TEMP_K) - C
    rhs = 1.0 / (RAW_VALUES + O)
    return lhs - rhs


def solve() -> np.ndarray:
    params = np.array([1400.0, 1e-3, -1000.0])
    lr = 1e-4
    for _ in range(20000):
        res = residual(params)
        loss = np.sum(res**2)
        grad = np.zeros_like(params)
        eps = 1e-6
        for i in range(len(params)):
            pert = params.copy()
            pert[i] += eps
            grad[i] = (np.sum(residual(pert) ** 2) - loss) / eps
        params -= lr * grad
    return params


def main() -> None:
    params = solve()
    B, C, O = params
    F = C * R1 / R2
    print("Solved params (B, F, O):", (B, F, O))
    print("Residuals:", residual(params))


if __name__ == "__main__":
    main()

