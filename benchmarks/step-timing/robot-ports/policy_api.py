"""The exact frozen Go1 policy, with native-state feedback at every control tick."""

import ctypes
import os

import numpy as np

Doubles = np.ctypeslib.ndpointer(dtype=np.float64, ndim=1, flags="C_CONTIGUOUS")


class Policy:
    def __init__(self, library, model):
        self.lib = ctypes.CDLL(str(library))
        self.lib.go1_open.argtypes = [ctypes.c_char_p]
        self.lib.go1_open.restype = ctypes.c_void_p
        self.lib.go1_control.argtypes = [ctypes.c_void_p, Doubles, Doubles]
        self.lib.go1_control.restype = None
        self.lib.go1_close.argtypes = [ctypes.c_void_p]
        self.lib.go1_close.restype = None
        self.state = self.lib.go1_open(os.fsencode(model))
        if not self.state:
            raise ValueError("Frozen policy does not declare the 33-sensor, 12-motor Go1 contract")
        self.targets = np.zeros(12)

    def control(self, sensors):
        assert sensors.shape == (33,)
        self.lib.go1_control(self.state, np.ascontiguousarray(sensors, dtype=np.float64), self.targets)
        return self.targets

    def close(self):
        self.lib.go1_close(self.state)
