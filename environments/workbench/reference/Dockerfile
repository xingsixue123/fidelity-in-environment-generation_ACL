# WorkBench (olly-styles/WorkBench): pinned upstream code, patches/ (W1-W7) applied.
# Build, from environments/:  docker build -t reference-workbench -f workbench/reference/Dockerfile .
FROM reference-base

# Runtime deps: exact versions + hashes copied from upstream uv.lock (only what src/tools imports).
COPY workbench/reference/requirements.lock.txt /tmp/requirements.lock.txt
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/requirements.lock.txt \
 && rm /tmp/requirements.lock.txt && pip freeze > /opt/pip-freeze.txt

# Pinned upstream: `git archive` of the exact commit, extracted to /opt/workbench.
ARG WORKBENCH_REPO=https://github.com/olly-styles/WorkBench.git
ARG WORKBENCH_COMMIT=49c7dfd00c03d384ec59ea57374f50b766aa5613
RUN git clone --quiet --filter=blob:none --no-checkout "$WORKBENCH_REPO" /tmp/wb \
 && git -C /tmp/wb archive --format=tar --prefix=workbench/ "$WORKBENCH_COMMIT" LICENSE src data/processed data/raw \
    | tar -x -C /opt \
 && rm -rf /tmp/wb
COPY workbench/reference/build_record.py /opt/build_record.py
RUN python /opt/build_record.py pristine /opt/workbench

# Patches, applied in name order and recorded; a patch that does not apply fails the build.
COPY workbench/reference/patches /opt/workbench/golden_patches
RUN cd /opt/workbench && for p in golden_patches/*.patch; do echo "applying $p"; git apply --verbose "$p" || exit 1; done \
 && python /opt/build_record.py patched /opt/workbench \
 && find /opt/workbench -name '__pycache__' -prune -exec rm -rf {} +

# The reference itself: shared interface, then this environment.
COPY reference_common/ /reference/common/
COPY workbench/reference/ /reference/units/workbench/
WORKDIR /reference
