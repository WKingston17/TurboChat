# Git internals

Git is a content-addressed store. Every object is identified by the hash of its content, which is SHA-1 by default, with SHA-256 available in newer repositories.

## Object types

A blob holds the contents of a file, without its name. A tree maps names to blobs and to other trees, which gives the directory structure. A commit points to one tree, to zero or more parent commits, and carries the author, the committer and the message. An annotated tag points to another object and adds a message and a signature.

## Branches

A branch is only a file containing the hash of a commit. Creating a branch therefore costs almost nothing. HEAD is a reference to the current branch, or directly to a commit in the detached HEAD state.

## Packfiles

Storing every object separately would waste space. Git periodically packs objects into packfiles, where similar objects are stored as deltas against each other. The command git gc triggers this packing.

## Rebase

A rebase replays commits on top of another base. Because commits are immutable and identified by their hash, the replayed commits are new objects with new hashes, which is why rewriting shared history disrupts collaborators.
