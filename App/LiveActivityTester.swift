import ActivityKit
import CoreLocation
import Observation
import TransitCore

/// Runs one Live Activity and keeps it updated from background location.
///
/// Location is only used as the reason for iOS to keep the app awake. The
/// coordinates are never read, stored or sent.
@MainActor
@Observable
final class LiveActivityTester: NSObject {
    private static let updateInterval: TimeInterval = 15
    private static let timeout: TimeInterval = 30 * 60
    private static let savedRunKey = "lastRun"

    private(set) var run: UpdateRun?
    private(set) var problem: String?
    private(set) var isRunning = false

    @ObservationIgnored private let manager = CLLocationManager()
    @ObservationIgnored private var backgroundSession: CLBackgroundActivitySession?
    @ObservationIgnored private var activity: Activity<TestActivityAttributes>?
    @ObservationIgnored private var startWhenAuthorised = false

    override init() {
        super.init()
        if let data = UserDefaults.standard.data(forKey: Self.savedRunKey) {
            run = try? JSONDecoder().decode(UpdateRun.self, from: data)
        }
        manager.delegate = self
        // If iOS closed the app mid test, clear up the activity it left behind.
        // The saved run then shows the gap instead of hiding it.
        let leftovers = Activity<TestActivityAttributes>.activities
        if !leftovers.isEmpty {
            problem = "The app was closed while the test was running."
            Task { for old in leftovers { await old.end(nil, dismissalPolicy: .immediate) } }
        }
    }

    func start() {
        problem = nil
        switch manager.authorizationStatus {
        case .notDetermined:
            startWhenAuthorised = true
            manager.requestWhenInUseAuthorization()
        case .authorizedWhenInUse, .authorizedAlways:
            begin()
        default:
            problem = "Location is turned off for this app. Allow it in Settings, then try again."
        }
    }

    func stop() {
        run?.end(at: .now)
        save()
        isRunning = false
        manager.stopUpdatingLocation()
        manager.allowsBackgroundLocationUpdates = false
        backgroundSession?.invalidate()
        backgroundSession = nil
        let finished = activity
        activity = nil
        Task { await finished?.end(nil, dismissalPolicy: .immediate) }
    }

    private func begin() {
        guard !isRunning else { return }
        guard ActivityAuthorizationInfo().areActivitiesEnabled else {
            problem = "Live Activities are turned off for this app in Settings."
            return
        }
        let now = Date.now
        do {
            activity = try Activity.request(
                attributes: TestActivityAttributes(startedAt: now),
                content: content(number: 0, at: now))
        } catch {
            problem = "The Live Activity did not start: \(error.localizedDescription)"
            return
        }
        run = UpdateRun(startedAt: now)
        save()
        isRunning = true

        manager.desiredAccuracy = kCLLocationAccuracyBest
        manager.distanceFilter = kCLDistanceFilterNone
        manager.activityType = .otherNavigation
        manager.pausesLocationUpdatesAutomatically = false
        manager.allowsBackgroundLocationUpdates = true
        manager.showsBackgroundLocationIndicator = true
        backgroundSession = CLBackgroundActivitySession()
        manager.startUpdatingLocation()
    }

    private func locationArrived() {
        guard isRunning, var current = run, let activity else { return }
        let now = Date.now
        if current.duration(now: now) >= Self.timeout {
            stop()
            return
        }
        let last = current.updates.last ?? current.startedAt
        guard now.timeIntervalSince(last) >= Self.updateInterval else { return }
        current.recordUpdate(at: now)
        run = current
        save()
        let next = content(number: current.updates.count, at: now)
        Task { await activity.update(next) }
    }

    private func content(number: Int, at date: Date) -> ActivityContent<TestActivityAttributes.ContentState> {
        ActivityContent(state: .init(updateNumber: number, updatedAt: date),
                        staleDate: date.addingTimeInterval(UpdateRun.longestAllowedGap))
    }

    private func save() {
        guard let run, let data = try? JSONEncoder().encode(run) else { return }
        UserDefaults.standard.set(data, forKey: Self.savedRunKey)
    }
}

extension LiveActivityTester: CLLocationManagerDelegate {
    nonisolated func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        let status = manager.authorizationStatus
        Task { @MainActor in
            guard startWhenAuthorised, status != .notDetermined else { return }
            startWhenAuthorised = false
            start()
        }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        Task { @MainActor in locationArrived() }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        // "Location unknown" is temporary: iOS keeps trying.
        guard (error as? CLError)?.code != .locationUnknown else { return }
        let message = error.localizedDescription
        Task { @MainActor in problem = "Location stopped: \(message)" }
    }
}
