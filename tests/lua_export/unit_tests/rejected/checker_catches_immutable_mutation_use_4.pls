fn bad(): string { return std.sys.Fs.readText('a')?; }
