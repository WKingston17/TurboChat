# OAuth 2.0 authorization code flow with PKCE

OAuth 2.0 lets an application obtain limited access to a user's account on another service without learning the user's password. The authorization code flow is the recommended flow for web and mobile applications.

## Steps

The application redirects the user to the authorization server with a client_id, a redirect_uri, the requested scopes and a state value. After the user consents, the server redirects back to the application with a short-lived authorization code. The application then exchanges that code for an access token by calling the token endpoint directly.

## PKCE

Proof Key for Code Exchange protects public clients, such as single-page applications and mobile apps, that cannot keep a client secret. The client generates a random code_verifier and sends its SHA-256 hash, the code_challenge, in the first request. When exchanging the code it sends the original code_verifier, and the server checks that it matches. An attacker who steals the authorization code cannot use it without the verifier.

## State parameter

The state value is an unguessable string that the application checks on return. It protects against cross-site request forgery on the redirect endpoint.
