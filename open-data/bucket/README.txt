ENTFAC AWS Open Data release v1
===================================

ENTFAC (Exploratory NavigaTion in Forest for Autonomous Control) is a
multisensor ROS 1 dataset for robotic perception, localization, mapping, and
autonomous navigation in forest environments.

Release layout
--------------

data/release=v1/format=ros1-bag/
    Immutable raw ROS 1 recordings partitioned by site, route, collection date,
    and collection number.

calibration/release=v1/
    Successful IMU, camera, camera-IMU, and LiDAR-IMU calibration inputs and
    result artifacts.

metadata/release=v1/
    Object, collection, topic, calibration, and SHA-256 discovery metadata.

docs/release=v1/
    Data dictionary, collection protocol, known issues, and individual protocol
    artifacts.

Start with metadata/release=v1/collections.csv to select a collection and
metadata/release=v1/objects.csv to resolve its objects. Original local
filenames and repository-relative source paths are preserved in objects.csv;
the normalized public keys do not treat known 1969 filename timestamps as real
collection dates.

The approximately 119 GiB Gascola recording is intentionally preserved as one
byte-identical ROS bag. The release contains individual objects and is not
wrapped in a ZIP or TAR archive.

License: CC BY 4.0 (see LICENSE.txt)
Documentation: https://github.com/Forestry-Robotics-UC/ENTFAC
Technical support: https://github.com/Forestry-Robotics-UC/ENTFAC/issues
Administrative contact: duda.andrada@isr.uc.pt
