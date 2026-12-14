# MotivIQ on QNX 8.0 - build + deploy
#
#   source ~/qnx800/qnxsdp-env.sh          # puts qcc on PATH (Linux/macOS host)
#   make ARCH=x86_64                       # QEMU x86_64 target
#   make ARCH=aarch64le                    # Raspberry Pi 5 / aarch64 QEMU target
#   make deploy TARGET_IP=192.168.122.50 SSH_KEY=~/.ssh/qnx-target
#
# If the -V variant is rejected run `qcc -V` to list what your SDP offers.

ARCH       ?= x86_64
QCC        ?= qcc
VARIANT    ?= gcc_nto$(ARCH)
OUT        := build/$(ARCH)
CFLAGS     ?= -V$(VARIANT) -Wall -Wextra -O2 -Iqnx/include -Icore/include
LDLIBS     := -lm
TARGET_DIR ?= /data/motiviq
SSH_KEY    ?= $(HOME)/.ssh/qnx-target
SSH_OPTS   := -i $(SSH_KEY) -o StrictHostKeyChecking=no

BINS := $(OUT)/sensord $(OUT)/monitord $(OUT)/loadgen

all: $(BINS)

$(OUT):
	mkdir -p $(OUT)

HDRS := qnx/include/dw_proto.h core/include/dw_engine.h core/include/dw_thresholds.h
$(OUT)/monitord: EXTRA := core/src/dw_engine.c

$(OUT)/%: qnx/src/%.c $(HDRS) | $(OUT)
	$(QCC) $(CFLAGS) -o $@ $< $(EXTRA) $(LDLIBS)

deploy: all
	@test -n "$(TARGET_IP)" || (echo "set TARGET_IP (mkqnximage --getip)"; exit 1)
	ssh $(SSH_OPTS) root@$(TARGET_IP) 'mkdir -p $(TARGET_DIR)'
	scp $(SSH_OPTS) $(BINS) qnx/gateway/gateway.py qnx/scripts/run_demo.sh qnx/scripts/collect_evidence.sh root@$(TARGET_IP):$(TARGET_DIR)/
	ssh $(SSH_OPTS) root@$(TARGET_IP) 'chmod +x $(TARGET_DIR)/*'

# ---- No QNX needed -------------------------------------------------------------------------
# Regenerate the C headers after editing spec/*.json (commit the result)
gen:
	python3 tools/gen_c.py

# Python tests (stdlib unittest, runs on Windows/Linux/macOS)
test-host:
	cd host && python3 -m unittest discover -s tests -v

# Portable C engine against the same conformance vectors (any host gcc: WSL Ubuntu is fine)
test-core:
	mkdir -p build
	gcc -Wall -Wextra -O2 -Icore/include -Icore/tests -o build/test_vectors core/tests/test_vectors.c core/src/dw_engine.c
	./build/test_vectors

test: test-host test-core

# Dashboard with SIMULATED data (clearly labelled in the UI)
sim:
	cd host && DW_SOURCE=sim python3 server.py

clean:
	rm -rf build

.PHONY: all deploy gen test-host test-core test sim clean evidence

evidence:
	@test -n "$(TARGET_IP)" || (echo "set TARGET_IP"; exit 1)
	ssh $(SSH_OPTS) root@$(TARGET_IP) '$(TARGET_DIR)/collect_evidence.sh'
	scp -r $(SSH_OPTS) root@$(TARGET_IP):/tmp/dw_evidence evidence/
