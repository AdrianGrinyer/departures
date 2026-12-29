import Foundation
import TransitCore

/// The small set of values the app and widget pass to each other in Phase 0.
struct SharedStore {
    let groupName: String
    private let defaults: UserDefaults

    /// Nil when iOS will not open any App Group, which means sharing has failed.
    init?() {
        guard let name = AppGroupResolver.workingGroup(), let defaults = UserDefaults(suiteName: name) else { return nil }
        groupName = name
        self.defaults = defaults
    }

    var codeFromApp: String? {
        get { defaults.string(forKey: "codeFromApp") }
        nonmutating set { defaults.set(newValue, forKey: "codeFromApp") }
    }

    var widgetLastRan: Date? {
        get { defaults.object(forKey: "widgetLastRan") as? Date }
        nonmutating set { defaults.set(newValue, forKey: "widgetLastRan") }
    }
}
