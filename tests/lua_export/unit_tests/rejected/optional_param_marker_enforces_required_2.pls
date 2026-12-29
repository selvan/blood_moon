fn greet(name: string, title?: string): string {
    return title ?? name;
}
fn main(): string { return greet(title: "Dr."); }
