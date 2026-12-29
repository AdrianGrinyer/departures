// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "TransitCore",
    platforms: [.iOS("26.0"), .macOS("15.0")],
    products: [.library(name: "TransitCore", targets: ["TransitCore"])],
    targets: [
        .target(name: "TransitCore"),
        .testTarget(name: "TransitCoreTests", dependencies: ["TransitCore"]),
    ],
    swiftLanguageModes: [.v5]
)
