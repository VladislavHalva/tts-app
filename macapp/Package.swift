// swift-tools-version:6.0
import PackageDescription

let package = Package(
    name: "TtsMic",
    platforms: [.macOS("26.0")],
    targets: [
        .executableTarget(
            name: "TtsMic",
            path: "Sources/TtsMic"
        ),
        .testTarget(
            name: "TtsMicTests",
            dependencies: ["TtsMic"],
            path: "Tests/TtsMicTests"
        )
    ]
)
