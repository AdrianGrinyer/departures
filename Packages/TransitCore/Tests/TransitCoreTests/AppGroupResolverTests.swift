import XCTest
@testable import TransitCore

final class AppGroupResolverTests: XCTestCase {
    private let renamed = "group.uk.personal.departures.TEAM123456"

    private func profile(groups: [String]) throws -> Data {
        let plist: [String: Any] = ["Entitlements": ["com.apple.security.application-groups": groups]]
        let xml = try PropertyListSerialization.data(fromPropertyList: plist, format: .xml, options: 0)
        return Data([0x30, 0x82, 0xFF]) + xml + Data([0x00, 0xFE, 0x01])
    }

    func testFallsBackToDeclaredName() {
        XCTAssertEqual(AppGroupResolver.candidates(infoDictionary: [:], provisioningProfile: nil),
                       [AppGroupResolver.declaredName])
    }

    func testPrefersAltStoreName() {
        let result = AppGroupResolver.candidates(infoDictionary: ["ALTAppGroups": [renamed]], provisioningProfile: nil)
        XCTAssertEqual(result, [renamed, AppGroupResolver.declaredName])
    }

    func testReadsNameFromSignedProfile() throws {
        let result = AppGroupResolver.candidates(infoDictionary: [:], provisioningProfile: try profile(groups: [renamed]))
        XCTAssertEqual(result.first, renamed)
    }

    func testUnrelatedGroupIsTriedLast() throws {
        let result = AppGroupResolver.candidates(infoDictionary: ["ALTAppGroups": ["group.other", renamed]],
                                                 provisioningProfile: try profile(groups: [renamed]))
        XCTAssertEqual(result, [renamed, AppGroupResolver.declaredName, "group.other"])
    }

    func testDamagedProfileIsIgnored() {
        XCTAssertEqual(AppGroupResolver.groups(inProfile: Data("<?xml nonsense".utf8)), [])
        XCTAssertEqual(AppGroupResolver.groups(inProfile: Data()), [])
    }
}
