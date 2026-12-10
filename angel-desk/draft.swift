import Foundation
import FoundationModels

if CommandLine.arguments.contains("--check") {
    print(SystemLanguageModel.default.isAvailable ? "available" : "unavailable")
    exit(0)
}

guard SystemLanguageModel.default.isAvailable else {
    exit(2)
}

let input = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)
let session = LanguageModelSession(instructions: """
Write a friendly, concise operational email body in English using only the supplied fictional facts.
Address the named recipient and request the next action. No subject line, markdown or fictional details.
Do not invent dates, confirmation of funds, bank instructions, or legal terms. Use no more than 100 words.
""")
do {
    print(try await session.respond(to: input).content)
} catch {
    FileHandle.standardError.write(Data((String(describing: error) + "\n").utf8))
    exit(3)
}
