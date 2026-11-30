# Ownership in Rust

Rust manages memory without a garbage collector. Three rules govern values: each value has exactly one owner, there can be only one owner at a time, and the value is dropped when the owner goes out of scope.

## Borrowing

A function can borrow a value with a reference instead of taking ownership. At any moment you may have either any number of shared references (&T) or exactly one mutable reference (&mut T), never both. The compiler's borrow checker enforces this at compile time, which rules out data races in safe code.

## Lifetimes

A lifetime annotation such as 'a tells the compiler how long a reference stays valid relative to others. Most lifetimes are inferred by elision rules, and explicit annotations are needed mainly when a function returns a reference derived from several inputs.

## Copy and Clone

Simple types such as integers implement Copy, so assigning them duplicates the bits and the original stays usable. Types owning heap memory, like String, are moved on assignment. To duplicate them explicitly you call clone.
