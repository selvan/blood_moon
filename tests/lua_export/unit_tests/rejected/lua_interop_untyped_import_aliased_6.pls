extern module "mathx" { fn add(a: int, b: int): int }
import "mathx"
return mathx.missing(1, 2)
