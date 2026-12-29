fn load(path: string): string needs { io } fails { IoError } {
    return io.readText(path)?;
}
fn main(): void needs { io, env } {
    const home = env.get("HOME");
    const raw = try load(home) catch (e) {
        io.println("err");
        return;
    };
    io.println(raw);
}
