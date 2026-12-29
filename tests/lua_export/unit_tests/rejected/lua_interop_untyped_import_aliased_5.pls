extern module "mathx" { fn add(a: int, b: int): int }
import "mathx"
return mathx.add("oops", 2)
