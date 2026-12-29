macro boom() {
    comptime.error("bad type")
    return ""
}
boom!()
