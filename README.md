About {#mainpage}
=====================
## SEIMS: A modular and parallelized watershed modeling framework

Copyright (C) 2013-2025 [LREIS](http://www.lreis.ac.cn), [NJNU](http://en.njnu.edu.cn), and [LZU](http://www.lzu.edu.cn). All rights reserved.

* [SEIMS GitHub](https://github.com/lreis2415/SEIMS)
* SEIMS Documentations
  * [Archieved PDF version in English](SEIMS-UserManual.pdf)
  * Online versions:
  [English version](https://lreis2415.github.io/SEIMS/),
  [简体中文版](https://lreis2415.github.io/SEIMS/zh-cn/)

## Build Status

[![Build on Windows using MSVC](https://github.com/lreis2415/SEIMS/actions/workflows/Build_on_Windows.yml/badge.svg)](https://github.com/lreis2415/SEIMS/actions/workflows/Build_on_Windows.yml)
[![Build on Ubuntu using GCC](https://github.com/lreis2415/SEIMS/actions/workflows/Build_on_Linux.yml/badge.svg)](https://github.com/lreis2415/SEIMS/actions/workflows/Build_on_Linux.yml)
[![Build on macOS using AppleClang](https://github.com/lreis2415/SEIMS/actions/workflows/Build_on_macOS.yml/badge.svg)](https://github.com/lreis2415/SEIMS/actions/workflows/Build_on_macOS.yml)

## Brief Introduction

The **Spatially Explicit Integrated Modeling System** (**SEIMS**),
is a lightweight, modular, and parallelized watershed modeling framework,
that focusing on build and perform watershed process models in a plug-and-play way, and
conduct scenario optimization of watershed best management practices (BMPs).

SEIMS is implemented using standard C++ and Python to be cross-platform compatible.
SEIMS uses [CMake](https://cmake.org) to manage the entire project for compatibility
on mainstream compilation environments.
The compiled C++ programs include the SEIMS main programs (the OpenMP version and the
MPI&OpenMP version), SEIMS module library (i.e., dynamic/shared libraries), and
executable programs for data preprocessing.
Python is used for utility tools including data preprocessing, calibration,
sensitivity analysis, scenario analysis, and so on.

SEIMS contains several module categories, include
**Hydrology, Erosion, Nutrient, Plant Growth, BMP Management**, etc.
Algorithms are integrated from SWAT, LISEM, WetSpa Extension, DHSVM, CASC2D, etc.

SEIMS is still being developing and any constructive feedback
(issues or push requests) will be welcome and appreciated.

## Installation
Users are highly recommended to take a look at the automatic workflow of installation and testing of SEIMS on Windows, Linux, and macOS through GitHub actions. The configuration yml scripts are located in `SEIMS/.github/workflows`.
The detailed instruction for installing SEIMS can be found [here](https://lreis2415.github.io/SEIMS/download_installation.html).

## Reproduce the Andrews Forest experiment

The case covers the 1994 and 2007 storms. Each of the three parameter sets (`P_D8`, `P_DINF`, `P_MFDMD`) is run with D8, DINF, and MFDMD. The supplied spatial and climate data are the finalized inputs used in the experiment. Each simulation has a 14 day warmup and a 300 second time step. Run the commands below from the repository root.

1. Create the Python environment and start a local MongoDB server. The case defaults to `127.0.0.1:27017` and creates `andrews_reproduce` and `andrews_reproduce_climate`. Use unused database names for the first import. For a different port, update `PORT` in the case INI files.

   ```sh
   conda env create -f environment.yml
   conda activate pyseims-andrews
   ```

2. Build and install SEIMS. CMake needs a C++ compiler, MPI, GDAL and the MongoDB C driver with libbson. Use a compiler with OpenMP support for the OMP executable. If CMake cannot find the dependencies, set `GDAL_INCLUDE_DIR`, `GDAL_LIBRARY`, `BSON_ROOT` and `MONGOC_ROOT` to their local locations. On macOS with Homebrew LLVM, also set `CMAKE_C_COMPILER`, `CMAKE_CXX_COMPILER` and `LLVM_ROOT_DIR`. The case imports the supplied grids directly, so the build can omit the TauDEM tools.

   ```sh
   cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_TAUDEMEXT=OFF
   cmake --build build --config Release --parallel 4
   cmake --install build --config Release
   ```

   When building on macOS with GDAL from the active Conda environment, add `-DGDAL_INCLUDE_DIR="$CONDA_PREFIX/include" -DGDAL_LIBRARY="$CONDA_PREFIX/lib/libgdal.dylib" -DCMAKE_INSTALL_RPATH="$CONDA_PREFIX/lib"` to the configure command. Use `$CONDA_PREFIX/share/gdal` and `$CONDA_PREFIX/share/proj` for `GDAL_DATA` and `PROJ_DATA` if needed.

   The supplied INI files expect the executable under `build/bin`. If the program is installed elsewhere, set `BIN_DIR` in the run and postprocess INI files to the installed executable directory.

3. Run the preprocessing entry once to build the two databases. Then run the model and postprocessor. The example uses the `P_D8` parameter set and D8 flow directions for 1994.

   ```sh
   python seims/preprocess/main.py -ini data/AndrewsForest/model_configs/preprocess.ini
   python seims/run_seims.py -ini data/AndrewsForest/model_configs/run/P_D8_D8_1994.ini
   python seims/postprocess/main.py -ini data/AndrewsForest/model_configs/postprocess/P_D8_D8_1994.ini
   ```

   For another combination, use the matching `parameter_set_flow_year.ini` files in `run/` and `postprocess/`. For all 18 combinations on macOS or Linux, run the following after preprocessing.

   ```sh
   for cfg in data/AndrewsForest/model_configs/run/*.ini; do
     python seims/run_seims.py -ini "$cfg" || break
     python seims/postprocess/main.py -ini "data/AndrewsForest/model_configs/postprocess/$(basename "$cfg")" || break
   done
   ```

Each run writes to its own `OUTPUT` directory under `data/AndrewsForest/andrews_reproduce/`. Use `Q.txt` for simulated outlet discharge and `Q_statistics.json` for event statistics. The postprocessor also writes a comparison CSV and hydrographs. The `P_D8` configurations additionally write soil water rasters for five event stages. Compare the statistics with the [18 reference rows](data/AndrewsForest/reference/matrix_metrics.csv). The warmup is excluded from the reported statistics.

The experiment uses precipitation, air temperature and discharge observations from the H.J. Andrews Experimental Forest research program. The supplied weather and discharge series were prepared for the case time windows and the model time step. [Precipitation (MS004)](https://andrewsforest.oregonstate.edu/data/datacatalog/MS004) · [Air temperature (MS001)](https://andrewsforest.oregonstate.edu/data/datacatalog/MS001) · [Discharge (HF004)](https://andrewsforest.oregonstate.edu/data/datacatalog/HF004).

## Selected peer-reviewed papers

### Watershed modeling framework

+ Zhu, L.-J., Liu, J., Qin, C.-Z., Zhu, A-X., **2019**.
[A modular and parallelized watershed modeling framework](http://www.sciencedirect.com/science/article/pii/S1364815218309241).
_Environmental Modelling & Software_ 122, 104526.
+ Liu, J., Zhu, A-X., Qin, C.-Z., Wu, H., Jiang, J., **2016**.
[A two-level parallelization method for distributed hydrological models](http://dx.doi.org/10.1016/j.envsoft.2016.02.032).
_Environmental Modelling & Software_ 80: 175–184.
+ Liu, J., Zhu, A-X., Liu, Y., Zhu, T., Qin, C.-Z., **2014**.
[A layered approach to parallel computing for spatially distributed hydrological modeling](http://dx.doi.org/10.1016/j.envsoft.2013.10.005).
_Environmental Modelling & Software_ 51: 221–227.
+ Liu, J., Zhu, A-X., Qin, C.-Z., **2013**.
[Estimation of theoretical maximum speedup ratio for parallel computing of grid-based distributed hydrological models](https://doi.org/10.1016/j.cageo.2013.04.030).
_Computers & Geosciences_ 60: 58–62.

### Scenario optimization of BMPs

+ Shen, S., Qin, C.-Z., Zhu, L.-J., Zhu, A-X. **2023**.
[Optimizing the implementation plan of watershed best management practices with time-varying effectiveness under stepwise investment](https://doi.org/10.1029/2022WR032986).
_Water Resources Research_ 59(6), e2022WR032986.
+ Zhu, L.-J., Qin, C.-Z., and Zhu, A-X. **2021**.
[Spatial Optimization of Watershed Best Management Practice Scenarios Based on Boundary-Adaptive Configuration Units](https://doi.org/10.1177/0309133320939002).
_Progress in Physical Geography: Earth and Environment_ 45(2): 207–227.
+ Zhu, L.-J., Qin, C.-Z., Zhu, A-X., Liu, J., Wu, H., **2019**.
[Effects of different spatial configuration units for the spatial optimization of watershed best management practice scenarios](https://doi.org/10.3390/w11020262).
_Water_ 11(2), 262.
+ Qin, C.-Z., Gao, H.-R., Zhu, L.-J., Zhu, A-X., Liu, J.-Z., Wu, H., **2018**.
[Spatial optimization of watershed best management practices based on slope position units](https://doi.org/10.2489/jswc.73.5.504).
_Journal of Soil and Water Conservation_ 73(5): 504–517.
+ Wu, H., Zhu, A-X., Liu, J., Liu, Y., Jiang, J., **2018**.
[Best Management Practices Optimization at Watershed Scale: Incorporating Spatial Topology among Fields](https://doi.org/10.1007/s11269-017-1801-8).
_Water Resource Management_ 32: 155–177.


### Data sets

+ Liu, J., Fang, P., Que, Y., Zhu, L.-J., Duan, Z., Tang, G., Liu, P., Ji, M., Liu, Y., **2022**. [A dataset of lake-catchment characteristics for the Tibetan Plateau](https://doi.org/10.5194/essd-14-3791-2022). Earth Syst. Sci. Data, 14: 3791–3805.


## Support

SEIMS is an open source software. Support is provided through the Github issues and Email of present developers.

+ Issues: https://github.com/lreis2415/SEIMS/issues
+ Emails of present developers:
  + Dr. Liang-Jun Zhu (zlj@lreis.ac.cn)
  + Prof. Junzhi Liu (liujunzhi@lzu.edu.cn)

