import Foundation
import XCTest

@testable import TtsMic

final class LineBufferTests: XCTestCase {
    func testCompleteLine() {
        var buffer = LineBuffer()
        let lines = buffer.append(Data("{\"a\":1}\n".utf8))
        XCTAssertEqual(lines.count, 1)
        XCTAssertEqual(String(data: lines[0], encoding: .utf8), "{\"a\":1}")
    }

    func testPartialLineBuffersUntilNewline() {
        var buffer = LineBuffer()
        XCTAssertTrue(buffer.append(Data("{\"a\":".utf8)).isEmpty)  // no newline yet
        let lines = buffer.append(Data("1}\n".utf8))
        XCTAssertEqual(lines.map { String(data: $0, encoding: .utf8) }, ["{\"a\":1}"])
    }

    func testMultipleLinesInOneChunk() {
        var buffer = LineBuffer()
        let lines = buffer.append(Data("a\nb\n".utf8))
        XCTAssertEqual(lines.map { String(data: $0, encoding: .utf8) }, ["a", "b"])
    }

    func testBlankLineEmittedEmpty() {
        var buffer = LineBuffer()
        let lines = buffer.append(Data("\n".utf8))
        XCTAssertEqual(lines.count, 1)
        XCTAssertEqual(lines[0].count, 0)
    }

    func testTrailingPartialAfterMultipleLines() {
        var buffer = LineBuffer()
        let lines = buffer.append(Data("a\nb\nc".utf8))  // no trailing newline
        XCTAssertEqual(lines.map { String(data: $0, encoding: .utf8) }, ["a", "b"])
        let more = buffer.append(Data("\n".utf8))
        XCTAssertEqual(more.map { String(data: $0, encoding: .utf8) }, ["c"])
    }
}

final class RestartPolicyTests: XCTestCase {
    func testBackoffIncreasesAndCaps() {
        var policy = RestartPolicy(maxAttempts: 6, baseDelay: 0.5, maxDelay: 4)
        let delays = (0..<6).map { _ in policy.nextDelay() }
        XCTAssertEqual(delays, [0.5, 1.0, 2.0, 4.0, 4.0, 4.0])  // doubles, then caps
    }

    func testStopsRetryingAtCap() {
        var policy = RestartPolicy(maxAttempts: 3)
        XCTAssertTrue(policy.canRetry)
        for _ in 0..<3 { _ = policy.nextDelay() }
        XCTAssertFalse(policy.canRetry)
        policy.reset()
        XCTAssertTrue(policy.canRetry)  // reset re-enables
    }
}

@MainActor
final class EngineClientTests: XCTestCase {
    func testEncodeCommand() throws {
        let data = try XCTUnwrap(EngineClient.encode(["action": "speak", "text": "hi"]))
        let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        XCTAssertEqual(obj?["action"] as? String, "speak")
        XCTAssertEqual(obj?["text"] as? String, "hi")
    }

    func testApplyStatusUpdatesModel() {
        let client = EngineClient()
        client.applyEvent(["action": "setStatus", "status": "playing"])
        XCTAssertEqual(client.model.status, "playing")
    }

    func testApplyDevicesUpdatesModel() {
        let client = EngineClient()
        client.applyEvent(["action": "setDevices", "list": ["A", "B"], "selected": ["A"]])
        XCTAssertEqual(client.model.devices, ["A", "B"])
        XCTAssertEqual(client.model.selectedDevices, ["A"])
    }

    func testApplyLanguagesUpdatesModel() {
        let client = EngineClient()
        client.applyEvent([
            "action": "setLanguages",
            "list": [["code": "en", "name": "English"], ["code": "cs", "name": "Czech"]],
            "current": "cs",
        ])
        XCTAssertEqual(client.model.languages.map(\.code), ["en", "cs"])
        XCTAssertEqual(client.model.language, "cs")
    }

    func testUnknownActionIsIgnored() {
        let client = EngineClient()
        client.applyEvent(["action": "nonsense"])
        XCTAssertEqual(client.model.status, "idle")  // unchanged
    }

    func testApplyBannerSetsTextAndKind() {
        let client = EngineClient()
        client.applyEvent(["action": "setBanner", "text": "Missing BlackHole", "kind": "warn"])
        XCTAssertEqual(client.model.banner, "Missing BlackHole")
        XCTAssertEqual(client.model.bannerKind, "warn")
    }

    func testApplyBannerClearResetsKind() {
        let client = EngineClient()
        client.applyEvent(["action": "setBanner", "text": "x", "kind": "warn"])
        client.applyEvent(["action": "setBanner", "text": "", "kind": "ok"])
        XCTAssertEqual(client.model.banner, "")
        XCTAssertEqual(client.model.bannerKind, "ok")
    }

    func testApplyRecentAndEngine() {
        let client = EngineClient()
        client.applyEvent(["action": "setEngine", "name": "say"])
        client.applyEvent(["action": "setRecent", "list": ["a", "b"]])
        XCTAssertEqual(client.model.engine, "say")
        XCTAssertEqual(client.model.recent, ["a", "b"])
    }
}
