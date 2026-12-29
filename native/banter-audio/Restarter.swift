import Foundation

/// Starts the engine again after its devices changed. Use on the main thread.
///
/// It never does so inside the caller: the engine must not be released while its notification is handled, which
/// can deadlock. A device that was just connected can need a moment, so a failed attempt is repeated for a while.
final class Restarter {
    private let interval: Double
    private let limit: Double
    private let attempt: () throws -> Void
    private let done: (Error?) -> Void
    private var active = false

    /// Times are in seconds. `done` gets nil, or the last error after giving up.
    init(every interval: Double, giveUpAfter limit: Double, attempt: @escaping () throws -> Void, done: @escaping (Error?) -> Void) {
        self.interval = interval
        self.limit = limit
        self.attempt = attempt
        self.done = done
    }

    /// Does nothing while an earlier request is still being worked on.
    func request() {
        guard !active else { return }
        active = true
        let deadline = DispatchTime.now() + limit
        DispatchQueue.main.async { self.run(until: deadline) }
    }

    private func run(until deadline: DispatchTime) {
        do {
            try attempt()
        } catch {
            if DispatchTime.now() + interval < deadline {
                DispatchQueue.main.asyncAfter(deadline: .now() + interval) { self.run(until: deadline) }
            } else {
                active = false
                done(error)
            }
            return
        }
        active = false
        done(nil)
    }
}
