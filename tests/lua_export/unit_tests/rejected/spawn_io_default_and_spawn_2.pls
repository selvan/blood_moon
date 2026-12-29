fn f(): int {
    const h = spawn<compute>((x: int): int => x, 1);
    return h.await();
}
