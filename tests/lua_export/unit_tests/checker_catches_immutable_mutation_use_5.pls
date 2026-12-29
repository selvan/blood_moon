fn ok(path: string): string needs { std.sys.Fs } fails { std.sys.IoError } { return std.sys.Fs.readText(path)?; }
