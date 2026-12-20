from setuptools import setup
from pybind11.setup_helpers import Pybind11Extension, build_ext

ext_modules = [
    Pybind11Extension("dino_core", ["dino_core.cpp"], cxx_std=17),
]

setup(
    name="dino_core",
    version="5.0",
    description="Dino Stages v5 - C++ game core",
    ext_modules=ext_modules,
    cmdclass={"build_ext": build_ext},
)
