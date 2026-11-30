# HTTP caching

## Cache-Control

The Cache-Control response header tells browsers and intermediaries how long a response may be reused. The max-age directive gives a lifetime in seconds. The no-store directive forbids storing the response at all, while no-cache allows storing it but requires revalidation before each reuse. The private directive restricts storage to the user's own browser cache, so shared caches such as a CDN must not keep it.

## Validation

When a stored response is stale, the client can revalidate it instead of downloading it again. The server sends an ETag, an opaque identifier of the version. The client later sends it back in an If-None-Match header. If the resource has not changed, the server answers 304 Not Modified with an empty body.

## Immutable assets

Files whose name contains a content hash, for example app.3f9a1c.js, never change under that name. They can be served with a very long max-age and the immutable directive, because a new version gets a new name.
