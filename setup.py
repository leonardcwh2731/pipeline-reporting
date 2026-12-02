"""Shim for older pip/setuptools that cannot read [project] from pyproject.toml.

Modern tooling uses pyproject.toml only; the explicit arguments below apply only when the
installed setuptools is too old to read it.
"""
import setuptools

_major = int(setuptools.__version__.split(".")[0])
if _major >= 61:
    setuptools.setup()
else:
    setuptools.setup(
        name="pipeline-reporting",
        version="0.1.0",
        package_dir={"": "src"},
        packages=setuptools.find_packages("src"),
        python_requires=">=3.9",
    )
