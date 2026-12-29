import "fs";
fn load(path: string): string fails { fs.IoError } {
    return fs.readText(path)?;
}
