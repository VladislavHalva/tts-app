import Foundation

/// Bounded exponential backoff for restarting the helper after an unexpected
/// exit. Capped attempts so a helper that can't start doesn't loop forever.
struct RestartPolicy {
    private(set) var attempts = 0
    let maxAttempts: Int
    let baseDelay: TimeInterval
    let maxDelay: TimeInterval

    init(maxAttempts: Int = 5, baseDelay: TimeInterval = 0.5, maxDelay: TimeInterval = 8) {
        self.maxAttempts = maxAttempts
        self.baseDelay = baseDelay
        self.maxDelay = maxDelay
    }

    var canRetry: Bool { attempts < maxAttempts }

    /// The delay before the next attempt, and advances the attempt counter.
    mutating func nextDelay() -> TimeInterval {
        let delay = min(maxDelay, baseDelay * pow(2.0, Double(attempts)))
        attempts += 1
        return delay
    }

    mutating func reset() { attempts = 0 }
}
