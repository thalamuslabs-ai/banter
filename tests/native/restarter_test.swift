// Compiled together with Restarter.swift by tests/test_native.py. Prints one line per result.
import Foundation

struct Busy: Error {}

func run(_ name: String, seconds: Double, _ body: (@escaping (String) -> Void) -> Void) {
    var log: [String] = []
    body { log.append($0) }
    RunLoop.main.run(until: Date(timeIntervalSinceNow: seconds))
    print("\(name): \(log.joined(separator: " "))")
}

@main struct Tests {
    static func main() {
        var kept: [Restarter] = []
        run("later", seconds: 0.2) { log in
            let restarter = Restarter(every: 0.05, giveUpAfter: 0.5, attempt: { log("attempt") }, done: { _ in log("done") })
            kept.append(restarter)
            restarter.request()
            log("returned")
        }
        run("once", seconds: 0.2) { log in
            let restarter = Restarter(every: 0.05, giveUpAfter: 0.5, attempt: { log("attempt") }, done: { _ in log("done") })
            kept.append(restarter)
            restarter.request()
            restarter.request()
        }
        run("retries", seconds: 0.5) { log in
            var left = 2
            let restarter = Restarter(
                every: 0.05, giveUpAfter: 5,
                attempt: {
                    log("attempt")
                    if left > 0 { left -= 1; throw Busy() }
                }, done: { log($0 == nil ? "ok" : "failed") })
            kept.append(restarter)
            restarter.request()
        }
        run("gives-up", seconds: 0.6) { log in
            var first = true
            let restarter = Restarter(
                every: 0.05, giveUpAfter: 0.2,
                attempt: {
                    if first { log("attempt"); first = false }
                    throw Busy()
                }, done: { log($0 is Busy ? "failed" : "ok") })
            kept.append(restarter)
            restarter.request()
        }
        run("again", seconds: 0.4) { log in
            let restarter = Restarter(every: 0.05, giveUpAfter: 0.5, attempt: { log("attempt") }, done: { _ in log("done") })
            kept.append(restarter)
            restarter.request()
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.1) { restarter.request() }
        }
    }
}
