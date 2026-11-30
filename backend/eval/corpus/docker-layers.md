# Docker image layers

An image is a stack of read-only layers. Each instruction that changes the filesystem in a Dockerfile, such as RUN, COPY or ADD, produces a new layer. Layers are identified by a content hash and shared between images, so two images built from the same base store that base only once.

## Build cache

Docker reuses a cached layer when the instruction and its inputs are unchanged. Once one instruction invalidates the cache, every instruction after it is rebuilt. This is why dependency manifests should be copied and installed before the application source: editing the source then leaves the dependency layer in cache.

## Multi-stage builds

A multi-stage Dockerfile uses several FROM lines. Compilers and build tools stay in an early stage, and only the final artifacts are copied into a small last stage with COPY --from. The final image is smaller and has fewer packages to patch.

## Containers

A running container adds a thin writable layer on top of the image layers. Data written there disappears with the container unless it is stored in a volume.
