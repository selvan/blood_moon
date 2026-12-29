import "fs";
import "stdio";
fn load(path: string): string needs { fs.Fs } fails { fs.IoError } {
    return fs.readText(path)?;
}
fn main(): void needs { stdio.Out, fs.Fs } {
    const raw = try load("app.toml") catch (e) {
        stdio.println("err");
        return;
    };
    stdio.println(raw);
}
