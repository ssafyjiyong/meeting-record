# Custom build target invoked by `sam build` (Metadata.BuildMethod: makefile).
# SAM sets ARTIFACTS_DIR and expects the deployable code+deps copied there.
#
# We download wheels for the Lambda platform/python explicitly, so the build is
# correct even when run on a host with a different Python (e.g. AWS CloudShell,
# this Windows machine's 3.14) and WITHOUT Docker.

build-ApiFunction:
	python3 -m pip install -r requirements.txt \
		--platform manylinux2014_x86_64 \
		--implementation cp \
		--python-version 3.12 \
		--only-binary=:all: \
		--target "$(ARTIFACTS_DIR)"
	cp -r app "$(ARTIFACTS_DIR)/app"
