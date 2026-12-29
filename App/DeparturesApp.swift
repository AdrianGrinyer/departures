import SwiftUI

@main
struct DeparturesApp: App {
    @State private var tester = LiveActivityTester()

    var body: some Scene {
        WindowGroup { ContentView(tester: tester) }
    }
}
