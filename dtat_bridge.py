"""Wrapper around DJI Thermal Analysis Tool 3 DTAT3.0.dll."""

from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional
import sys


DLL_RELATIVE_PATH = Path(
    "DJI Thermal Analysis Tool 3/resources/app/dist/electron/renderer/dll_lib/x64-release"
)


def _resolve_dll_directory(explicit_path: Optional[Path]) -> Path:
    if explicit_path is not None:
        candidate = Path(explicit_path).resolve()
        if candidate.exists():
            return candidate
        raise DTATBridgeError(f"DLL directory not found: {candidate}")

    candidates = []

    # PyInstaller bundle support
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        bundle_path = Path(bundle_dir)
        candidates.append(bundle_path / "dtat_dll")
        candidates.append(bundle_path / DLL_RELATIVE_PATH.name)

    # Project-relative locations
    module_dir = Path(__file__).resolve().parent
    candidates.append(module_dir / DLL_RELATIVE_PATH)
    candidates.append(module_dir.parent / DLL_RELATIVE_PATH)
    candidates.append(Path.cwd() / DLL_RELATIVE_PATH)

    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()

    raise DTATBridgeError(
        "DTAT library directory not found. Expected at: "
        + ", ".join(str(path) for path in candidates)
    )


class DTATBridgeError(RuntimeError):
    """Raised when interaction with DTAT3.0.dll fails."""


class DTATBridge:
    """Minimal wrapper around the DTAT3.0.dll JSON API."""

    def __init__(self, dll_path: Optional[Path] = None) -> None:
        self._dll_dir = _resolve_dll_directory(dll_path)

        # Ensure Windows loader can resolve dependencies
        os.add_dll_directory(str(self._dll_dir))
        dll_file = self._dll_dir / "DTAT3.0.dll"
        if not dll_file.exists():
            raise DTATBridgeError(f"DTAT3.0.dll not found in {self._dll_dir}")

        self._lib = ctypes.WinDLL(str(dll_file))
        self._setup_prototypes()

    def _setup_prototypes(self) -> None:
        c_char_p = ctypes.c_char_p
        c_void_p = ctypes.c_void_p
        c_int = ctypes.c_int

        self._lib.Constructor.argtypes = [c_char_p]
        self._lib.Constructor.restype = c_void_p

        self._lib.Destroy.argtypes = [c_char_p]
        self._lib.Destroy.restype = c_void_p

        self._lib.SetPseudoColor.argtypes = [c_char_p]
        self._lib.SetPseudoColor.restype = c_void_p

        self._lib.SetMeasurementParams.argtypes = [c_char_p]
        self._lib.SetMeasurementParams.restype = c_void_p

        self._lib.SetTemperatureRange.argtypes = [c_char_p]
        self._lib.SetTemperatureRange.restype = c_void_p

        self._lib.GetProcessData.argtypes = [c_char_p]
        self._lib.GetProcessData.restype = c_void_p

        self._lib.SaveCustomParams.argtypes = [c_char_p]
        self._lib.SaveCustomParams.restype = c_void_p

        self._lib.Delete.argtypes = [c_char_p]
        self._lib.Delete.restype = c_int

        self._lib.Init.argtypes = [c_char_p]
        self._lib.Init.restype = c_int

    # ------------------------------------------------------------------
    # Internal helpers

    def _call_json(self, func, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = json.dumps(payload).encode("utf-8")
        ptr = func(request)
        if not ptr:
            raise DTATBridgeError("DTAT function returned null pointer")

        addr = ctypes.cast(ptr, ctypes.c_void_p).value
        try:
            raw = ctypes.cast(ptr, ctypes.c_char_p).value
            if raw is None:
                raise DTATBridgeError("DTAT returned empty response")
            return json.loads(raw.decode("utf-8"))
        finally:
            if addr is not None:
                payload = json.dumps({"buffer": hex(addr)}).encode("utf-8")
                self._lib.Delete(payload)

    # ------------------------------------------------------------------
    # Public API

    def constructor(self, image_path: Path) -> Dict[str, Any]:
        return self._call_json(self._lib.Constructor, {"file_path": str(image_path)})

    def destroy(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if "file_handle" not in payload:
            raise DTATBridgeError("destroy payload requires 'file_handle'")
        return self._call_json(self._lib.Destroy, payload)

    def set_measurement_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        return self._call_json(self._lib.SetMeasurementParams, params)

    def set_temperature_range(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._call_json(self._lib.SetTemperatureRange, payload)

    def get_process_data(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._call_json(self._lib.GetProcessData, payload)

    def set_pseudo_color(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._call_json(self._lib.SetPseudoColor, payload)

    def init(self, payload: Dict[str, Any]) -> int:
        request = json.dumps(payload).encode("utf-8")
        return self._lib.Init(request)


