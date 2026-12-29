import ActivityKit
import Foundation

struct TestActivityAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        var updateNumber: Int
        var updatedAt: Date
    }

    var startedAt: Date
}
