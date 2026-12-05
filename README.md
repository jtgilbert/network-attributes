# network-attributes
Functions for adding frequently-used attributes to stream network feature classes.

Installation requires the GDAL development libraries and `gdal-config` on the
PATH. The Python GDAL package is pinned to the version reported by
`gdal-config --version`.

Python 3.14 uses newer Shapely, rasterio, and pysheds dependencies than earlier
Python versions. Python 3.14 installation and segmentation have been checked,
but other workflows and older Python versions have not been verified.

If importing pysheds aborts with an LLVM machine-model error, set
`NUMBA_CPU_NAME=generic` when running the command.
