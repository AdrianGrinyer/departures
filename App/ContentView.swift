import SwiftUI
import TransitCore
import UIKit
import WidgetKit

struct ContentView: View {
    let tester: LiveActivityTester
    @Environment(\.scenePhase) private var scenePhase
    @State private var store = SharedStore()
    @State private var code = ""
    @State private var widgetLastRan: Date?

    var body: some View {
        NavigationStack {
            TimelineView(.periodic(from: .now, by: 1)) { context in
                List {
                    sharingSection
                    activitySection(now: context.date)
                    Section("Results") {
                        ShareLink("Share results", item: report(now: context.date))
                    }
                }
            }
            .navigationTitle("Phase 0 checks")
        }
        .onChange(of: scenePhase, initial: true) { _, phase in
            if phase == .active { refresh() }
        }
    }

    private var sharingSection: some View {
        Section {
            LabeledContent("Shared storage", value: store == nil ? "Failed" : "Open")
            if store != nil {
                LabeledContent("Code from app", value: code.isEmpty ? "Not sent" : code)
                Button("Send a new code to the widget", action: sendCode)
                LabeledContent("Widget last wrote", value: widgetLastRan.map(clock) ?? "Never")
            }
        } header: {
            Text("1. App and widget sharing")
        } footer: {
            Text("Add the Departures widget, send a code, and check the widget shows the same one.")
        }
    }

    private func activitySection(now: Date) -> some View {
        Section {
            if tester.isRunning {
                Button("Stop test", role: .destructive, action: tester.stop)
            } else {
                Button("Start 15 minute test", action: tester.start)
            }
            if let run = tester.run {
                LabeledContent("Result", value: describe(run.verdict(now: now)))
                LabeledContent("Running for", value: minutes(run.duration(now: now)))
                LabeledContent("Updates", value: "\(run.updates.count)")
                LabeledContent("Longest gap", value: "\(Int(run.longestGap(now: now))) seconds")
            }
            if let problem = tester.problem { Text(problem) }
        } header: {
            Text("2. Live Activity")
        } footer: {
            Text("Start, lock the phone and leave it for 15 minutes. It stops by itself after 30.")
        }
    }

    private func sendCode() {
        code = String(Int.random(in: 1000...9999))
        store?.codeFromApp = code
        WidgetCenter.shared.reloadAllTimelines()
    }

    private func refresh() {
        store = SharedStore()
        code = store?.codeFromApp ?? ""
        widgetLastRan = store?.widgetLastRan
    }

    private func clock(_ date: Date) -> String { date.formatted(date: .omitted, time: .standard) }

    private func minutes(_ seconds: TimeInterval) -> String {
        Duration.seconds(seconds.rounded(.down)).formatted(.time(pattern: .minuteSecond))
    }

    private func describe(_ verdict: UpdateRun.Verdict) -> String {
        switch verdict {
        case .running: "Running"
        case .passed: "Passed"
        case .tooShort: "Stopped too early"
        case .stalled: "Failed: updates stalled"
        }
    }

    /// Contains no location, account or App Group name, so it is safe to paste anywhere.
    private func report(now: Date) -> String {
        var lines = ["Departures Phase 0", "iOS \(UIDevice.current.systemVersion)",
                     "Shared storage: \(store == nil ? "failed" : "open")",
                     "Group renamed by signing tool: \(store.map { $0.groupName == AppGroupResolver.declaredName ? "no" : "yes" } ?? "unknown")",
                     "Widget wrote back: \(widgetLastRan == nil ? "no" : "yes")"]
        if let run = tester.run {
            lines += ["Live Activity: \(describe(run.verdict(now: now)))",
                      "Duration: \(minutes(run.duration(now: now)))",
                      "Updates: \(run.updates.count), longest gap \(Int(run.longestGap(now: now))) seconds"]
        }
        if let problem = tester.problem { lines.append("Problem: \(problem)") }
        return lines.joined(separator: "\n")
    }
}
