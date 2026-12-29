import ActivityKit
import SwiftUI
import WidgetKit

struct TestLiveActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: TestActivityAttributes.self) { context in
            VStack(alignment: .leading, spacing: 4) {
                Text("Live Activity test").font(.headline)
                Text("Update \(context.state.updateNumber) at \(clock(context.state.updatedAt))")
                Text(context.isStale ? "Stalled: no recent update" : "Updating")
                    .foregroundStyle(context.isStale ? .red : .secondary)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding()
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.center) {
                    Text("Update \(context.state.updateNumber) at \(clock(context.state.updatedAt))")
                }
                DynamicIslandExpandedRegion(.bottom) {
                    Text(context.isStale ? "Stalled: no recent update" : "Updating")
                }
            } compactLeading: {
                Image(systemName: "bus.fill")
            } compactTrailing: {
                Text("\(context.state.updateNumber)")
            } minimal: {
                Text("\(context.state.updateNumber)")
            }
        }
    }

    private func clock(_ date: Date) -> String { date.formatted(date: .omitted, time: .standard) }
}
