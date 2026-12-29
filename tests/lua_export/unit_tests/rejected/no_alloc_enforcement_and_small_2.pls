struct V { x: int } fn bad(): V no_alloc { const v: V = { x: 1 }; return v }
