# ToolSandbox (apple/ToolSandbox) Reminder app: pinned upstream code, patches/ applied.
# Build, from environments/:  docker build -t reference-reminders -f reminders/reference/Dockerfile .
FROM reference-base

ARG TS_REPO=https://github.com/apple/ToolSandbox.git
ARG TS_COMMIT=c8571d7854316d2e1c5f288e59fe1e34e53f6dd1

# 1. Runtime libraries (exact versions, no resolver: every transitive package is listed in the lock file).
COPY reminders/reference/requirements.lock.txt /tmp/requirements.lock.txt
RUN pip install --no-cache-dir --no-deps --only-binary=:all: -r /tmp/requirements.lock.txt \
 && pip check && rm /tmp/requirements.lock.txt && pip freeze > /opt/pip-freeze.txt

# 2. Pinned upstream source (sparse: the package, pyproject, licence). The commit hash is checked after checkout.
#    /opt/upstream/toolsandbox stays pristine ; /opt/toolsandbox gets the patch set.
RUN git clone --quiet --filter=blob:none --no-checkout "$TS_REPO" /opt/upstream/toolsandbox \
 && cd /opt/upstream/toolsandbox \
 && git sparse-checkout set --no-cone /tool_sandbox /pyproject.toml /LICENSE /ACKNOWLEDGEMENTS /README.md \
 && git -c advice.detachedHead=false checkout --quiet "$TS_COMMIT" \
 && test "$(git rev-parse HEAD)" = "$TS_COMMIT" \
 && cp -a /opt/upstream/toolsandbox /opt/toolsandbox

# 3. Patches, applied in file-name order to the copy; the applied set is recorded.
COPY reminders/reference/patches/ /opt/patches/
RUN cd /opt/toolsandbox \
 && for p in $(ls /opt/patches/*.patch | sort); do git apply --whitespace=nowarn "$p" || exit 1; done \
 && git -c user.email= -c user.name=build commit --quiet -am "patches" \
 && python - <<'EOF'
import hashlib, json, pathlib, subprocess
pdir = pathlib.Path("/opt/patches")
h = hashlib.sha256()
for p in sorted(pdir.glob("*.patch")):
    h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
base = subprocess.check_output(["git", "-C", "/opt/toolsandbox", "rev-parse", "HEAD~1"], text=True).strip()
json.dump({"upstream_commit": base, "patches_sha256": h.hexdigest(),
           "patches": sorted(p.name for p in pdir.glob("*.patch"))},
          open("/opt/toolsandbox/GOLDEN_BUILD.json", "w"), indent=1)
EOF
RUN find /opt/upstream /opt/toolsandbox -name '__pycache__' -prune -exec rm -rf {} + \
 && chmod -R a-w /opt/upstream /opt/toolsandbox

# The patched source is imported straight from the pinned tree. tsenv.py pins the clock and the time zone itself,
# whatever TZ the container is started with.
ENV PYTHONPATH=/opt/toolsandbox TOOLSANDBOX_PRISTINE=/opt/upstream/toolsandbox
RUN python -c "import tool_sandbox.tools.reminder as r, inspect; assert 'return reminder_id' in inspect.getsource(r.remove_reminder)"
# The reference itself: shared interface, then this environment.
COPY reference_common/ /reference/common/
COPY reminders/reference/ /reference/units/toolsandbox_reminder/
WORKDIR /reference
