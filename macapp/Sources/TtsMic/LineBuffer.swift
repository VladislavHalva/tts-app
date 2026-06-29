import Foundation

/// Accumulates byte chunks from the helper's stdout and yields complete,
/// newline-delimited lines, buffering any trailing partial line until the rest
/// arrives. The framing the JSON event stream depends on.
struct LineBuffer {
    /// Ceiling on a single un-terminated line; a newline-less flood past this is
    /// dropped rather than grown without bound. Engine lines are small JSON.
    static let maxPending = 1 << 20  // 1 MiB

    private var data = Data()

    /// Append a chunk and return every complete line it completed (without the
    /// trailing newline). A partial final line stays buffered.
    mutating func append(_ chunk: Data) -> [Data] {
        data.append(chunk)
        var lines: [Data] = []
        while let newline = data.firstIndex(of: 0x0A) {
            lines.append(data.subdata(in: data.startIndex..<newline))
            data.removeSubrange(data.startIndex...newline)
        }
        if data.count > Self.maxPending {
            data.removeAll(keepingCapacity: false)  // drop a runaway partial line
        }
        return lines
    }
}
