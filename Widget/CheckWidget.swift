import AppIntents
import SwiftUI
import WidgetKit

/// Proves that settings can live in Edit Widget if App Group sharing fails.
struct CheckConfiguration: WidgetConfigurationIntent {
    static let title: LocalizedStringResource = "Phase 0 check"

    @Parameter(title: "Label", default: "My label")
    var label: String
}

/// WidgetKit reloads the widget once this returns, so there is nothing to do here.
struct RefreshIntent: AppIntent {
    static let title: LocalizedStringResource = "Refresh"
    func perform() async throws -> some IntentResult { .result() }
}

struct CheckEntry: TimelineEntry {
    let date: Date
    let label: String
    let sharing: String
    let fetch: String
}

struct CheckProvider: AppIntentTimelineProvider {
    func placeholder(in context: Context) -> CheckEntry {
        CheckEntry(date: .now, label: "My label", sharing: "Code 0000", fetch: "Worked")
    }

    func snapshot(for configuration: CheckConfiguration, in context: Context) async -> CheckEntry {
        placeholder(in: context)
    }

    func timeline(for configuration: CheckConfiguration, in context: Context) async -> Timeline<CheckEntry> {
        let store = SharedStore()
        store?.widgetLastRan = .now
        let sharing = store.map { $0.codeFromApp.map { "Code \($0)" } ?? "Open, no code yet" } ?? "Failed"
        let entry = CheckEntry(date: .now, label: configuration.label, sharing: sharing, fetch: await fetch())
        return Timeline(entries: [entry], policy: .after(.now.addingTimeInterval(30 * 60)))
    }

    /// A small public page that needs no key and is sent nothing about the user.
    private func fetch() async -> String {
        var request = URLRequest(url: URL(string: "https://api.tfl.gov.uk/Line/victoria/Status")!)
        request.timeoutInterval = 10
        request.cachePolicy = .reloadIgnoringLocalCacheData
        do {
            let (_, response) = try await URLSession.shared.data(for: request)
            let status = (response as? HTTPURLResponse)?.statusCode ?? 0
            return status == 200 ? "Worked" : "Failed (\(status))"
        } catch {
            return "Failed (no connection)"
        }
    }
}

struct CheckWidgetView: View {
    let entry: CheckEntry

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(entry.label).font(.headline)
            Text("Sharing: \(entry.sharing)")
            Text("Own fetch: \(entry.fetch)")
            Spacer(minLength: 0)
            HStack {
                Text("Updated \(entry.date.formatted(date: .omitted, time: .standard))")
                    .foregroundStyle(.secondary)
                Spacer()
                Button(intent: RefreshIntent()) {
                    Label("Refresh", systemImage: "arrow.clockwise").labelStyle(.iconOnly)
                }
            }
        }
        .font(.subheadline)
        .containerBackground(.background, for: .widget)
    }
}

struct CheckWidget: Widget {
    var body: some WidgetConfiguration {
        AppIntentConfiguration(kind: "CheckWidget", intent: CheckConfiguration.self, provider: CheckProvider()) {
            CheckWidgetView(entry: $0)
        }
        .configurationDisplayName("Phase 0 check")
        .description("Shows whether the widget can share data and go online.")
        .supportedFamilies([.systemMedium])
    }
}
