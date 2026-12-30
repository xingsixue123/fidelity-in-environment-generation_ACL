# SOPBench hotel domain (permissive backend): pinned upstream code, patches/ applied.
# Build, from environments/:  docker build -t reference-hotel -f hotel/reference/Dockerfile .
FROM reference-base

ARG SOPBENCH_REPO=https://github.com/Leezekun/SOPBench.git
ARG SOPBENCH_COMMIT=8790ed7406acbd22270f90bd1c4038de3fc5db8f

# 1. Pinned upstream source, sparse: the env package, the task data, the harness file we mirror, licences.
RUN git clone --quiet --filter=blob:none --no-checkout "$SOPBENCH_REPO" /opt/sopbench \
 && cd /opt/sopbench \
 && git sparse-checkout set --no-cone /env /data/hotel_tasks.json /swarm/core.py /LICENSE /DATA_LICENSE \
 && git -c advice.detachedHead=false checkout --quiet "$SOPBENCH_COMMIT" \
 && test "$(git rev-parse HEAD)" = "$SOPBENCH_COMMIT"

# 2. Patches, applied in file-name order to the pinned copy; the applied set is recorded.
COPY hotel/reference/patches/ /opt/patches/
RUN cd /opt/sopbench \
 && for p in $(ls /opt/patches/*.patch | sort); do git apply --whitespace=nowarn "$p" || exit 1; done \
 && git -c user.email= -c user.name=build commit --quiet -am "patches" \
 && python - <<'PY'
import hashlib, json, pathlib, subprocess
pdir = pathlib.Path("/opt/patches")
h = hashlib.sha256()
for p in sorted(pdir.glob("*.patch")):
    h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
base = subprocess.check_output(["git", "-C", "/opt/sopbench", "rev-parse", "HEAD~1"], text=True).strip()
json.dump({"upstream_commit": base, "patches_sha256": h.hexdigest(),
           "patches": sorted(p.name for p in pdir.glob("*.patch"))},
          open("/opt/sopbench/GOLDEN_BUILD.json", "w"), indent=1)
PY

ENV SOPBENCH_ROOT=/opt/sopbench
RUN cd /opt/sopbench && python -c "import json; from env.domains.hotel.hotel import Hotel; d=json.load(open('data/hotel_tasks.json')); print(sum(map(len, d.values())), 'hotel tasks')"
# The reference itself: shared interface, then this environment.
COPY reference_common/ /reference/common/
COPY hotel/reference/ /reference/units/sopbench_hotel/
WORKDIR /reference
