import XCTest
@testable import TransitCore

final class UpdateRunTests: XCTestCase {
    private let start = Date(timeIntervalSince1970: 1_800_000_000)
    private func at(_ seconds: TimeInterval) -> Date { start.addingTimeInterval(seconds) }

    private func run(updatesUntil last: Int) -> UpdateRun {
        var run = UpdateRun(startedAt: start)
        for second in stride(from: 15, through: last, by: 15) { run.recordUpdate(at: at(Double(second))) }
        return run
    }

    func testSteadyRunPassesAfterFifteenMinutes() {
        XCTAssertEqual(run(updatesUntil: 300).verdict(now: at(301)), .running)
        XCTAssertEqual(run(updatesUntil: 900).verdict(now: at(901)), .passed)
    }

    func testUpdatesStoppingEarlyIsAStallEvenIfNobodyPressedStop() {
        XCTAssertEqual(run(updatesUntil: 180).verdict(now: at(900)), .stalled)
    }

    func testGapInTheMiddleIsAStall() {
        var run = self.run(updatesUntil: 300)
        run.recordUpdate(at: at(600))
        XCTAssertEqual(run.longestGap(now: at(601)), 300)
        XCTAssertEqual(run.verdict(now: at(601)), .stalled)
    }

    func testStoppingEarlyIsTooShortNotPassed() {
        var run = self.run(updatesUntil: 300)
        run.end(at: at(301))
        XCTAssertEqual(run.verdict(now: at(5000)), .tooShort)
        run.recordUpdate(at: at(400))
        XCTAssertEqual(run.updates.count, 20)
    }

    func testSurvivesSaving() throws {
        let original = run(updatesUntil: 60)
        let copy = try JSONDecoder().decode(UpdateRun.self, from: JSONEncoder().encode(original))
        XCTAssertEqual(copy, original)
    }
}
