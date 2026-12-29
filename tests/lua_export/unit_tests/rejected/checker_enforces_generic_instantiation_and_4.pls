struct Box<T> { value: T; }
fn main(): i64 {
    const b: Box<i64> = { value: "wrong" };
    return b.value;
}
