# ENTFAC v1 Collection Protocol

ENTFAC recordings are grouped by physical site, route when applicable,
calendar collection date, and numbered collection. Each public ROS bag remains
byte-identical to its local source; only its S3 key is normalized.

The sensing apparatus combines LiDAR, inertial, stereo RGB, multispectral, and
GNSS sensing. Recorder parameters stored beside each collection are published
under the corresponding `collection-parameters` metadata prefix. Apparatus
URDF/mesh files, planned GPX/KML routes, RTK-quality exports, and collection
records are published as individual objects under
`docs/release=v1/collection-protocol/`.

Successful calibration inputs and results are grouped by stable
`calibration_id`. The public calibration manifest is the authoritative list;
failed and duplicate unversioned runs are not included.

The original collection worksheets and route files may contain field notes.
They must pass the release privacy review before the public-upload gate is
approved. This document does not replace the signed release checklist.
