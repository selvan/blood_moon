fn id<T>(x: T): T { return x; }
fn main(): int { return id<int>("nope"); }
