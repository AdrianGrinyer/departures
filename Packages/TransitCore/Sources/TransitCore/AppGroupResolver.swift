import Foundation

/// Works out what the App Group is really called on this phone.
///
/// Sideloading tools re-sign the app with a free Apple ID and may add a suffix
/// to the group name, so the name written in the project cannot be trusted.
public enum AppGroupResolver {
    public static let declaredName = "group.uk.personal.departures"

    /// Names to try, most trustworthy first, without duplicates.
    public static func candidates(infoDictionary: [String: Any], provisioningProfile: Data?) -> [String] {
        // AltStore records the rewritten names under this Info.plist key.
        let fromAltStore = infoDictionary["ALTAppGroups"] as? [String] ?? []
        let fromProfile = provisioningProfile.map(groups(inProfile:)) ?? []
        // Prefer our own group over any other the signing tool may have added.
        let found = fromAltStore + fromProfile
        let ours = found.filter { $0.hasPrefix(declaredName) }
        let others = found.filter { !$0.hasPrefix(declaredName) }

        var seen = Set<String>()
        return (ours + [declaredName] + others).filter { seen.insert($0).inserted }
    }

    /// A provisioning profile is a signed wrapper around a plain XML property list.
    static func groups(inProfile data: Data) -> [String] {
        guard let start = data.range(of: Data("<?xml".utf8)),
              let end = data.range(of: Data("</plist>".utf8), in: start.lowerBound..<data.endIndex),
              let plist = try? PropertyListSerialization.propertyList(
                  from: data.subdata(in: start.lowerBound..<end.upperBound), format: nil) as? [String: Any],
              let entitlements = plist["Entitlements"] as? [String: Any]
        else { return [] }
        return entitlements["com.apple.security.application-groups"] as? [String] ?? []
    }

    /// The first group iOS will actually let this process open, or nil.
    public static func workingGroup(bundle: Bundle = .main) -> String? {
        let profile = bundle.url(forResource: "embedded", withExtension: "mobileprovision")
            .flatMap { try? Data(contentsOf: $0) }
        return candidates(infoDictionary: bundle.infoDictionary ?? [:], provisioningProfile: profile)
            .first { FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: $0) != nil }
    }
}
