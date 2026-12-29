import Foundation

/// A record of one Live Activity test: when it ran and when each update landed.
/// Holds times only, never locations.
public struct UpdateRun: Codable, Equatable {
    public static let targetDuration: TimeInterval = 15 * 60
    public static let longestAllowedGap: TimeInterval = 90

    public enum Verdict: Equatable {
        case running
        case passed
        case tooShort
        case stalled
    }

    public private(set) var startedAt: Date
    public private(set) var updates: [Date] = []
    public private(set) var endedAt: Date?

    public init(startedAt: Date) { self.startedAt = startedAt }

    public mutating func recordUpdate(at date: Date) {
        guard endedAt == nil else { return }
        updates.append(date)
    }

    public mutating func end(at date: Date) {
        if endedAt == nil { endedAt = date }
    }

    public func duration(now: Date) -> TimeInterval {
        (endedAt ?? now).timeIntervalSince(startedAt)
    }

    /// Includes the silence before the first update and after the last one, so a
    /// run that died part way through cannot look healthy.
    public func longestGap(now: Date) -> TimeInterval {
        let points = [startedAt] + updates + [endedAt ?? now]
        return zip(points, points.dropFirst()).map { $1.timeIntervalSince($0) }.max() ?? 0
    }

    public func verdict(now: Date) -> Verdict {
        if longestGap(now: now) > Self.longestAllowedGap { return .stalled }
        if duration(now: now) >= Self.targetDuration { return .passed }
        return endedAt == nil ? .running : .tooShort
    }
}
