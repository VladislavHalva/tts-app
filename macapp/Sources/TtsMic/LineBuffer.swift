import Foundation

/// Accumulates byte chunks from the helper's stdout and yields complete,
/// newline-delimited lines, buffering any trailing partial line until the rest
/// arrives. The framing the JSON event stream depends on.
struct LineBuffer {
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
        return lines
    }
}
