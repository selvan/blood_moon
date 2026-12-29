import "lua_globals"
extern const LUA_BONUS: int
extern fn luaDouble(x: int): int
fn printResult(): void needs { std.sys.Stdio } {
    print(luaDouble(10) + LUA_BONUS);
}
printResult();
