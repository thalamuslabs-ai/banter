import Foundation
import os

/// A fixed-size first-in, first-out buffer of samples between an audio callback and other threads.
///
/// The lock is held only while copying samples, and lends its priority to the waiting audio thread.
final class SampleQueue: @unchecked Sendable {
    private let storage: UnsafeMutablePointer<Float>
    private let capacity: Int
    private let lock = OSAllocatedUnfairLock()
    private var head = 0
    private var filled = 0
    private var started = false
    private var missed = 0

    init(capacity: Int) {
        self.capacity = capacity
        storage = .allocate(capacity: capacity)
        storage.initialize(repeating: 0, count: capacity)
    }

    deinit { storage.deallocate() }

    /// Samples waiting, and samples that were asked for but missing since the first one arrived.
    var state: (queued: Int, missed: Int) { lock.withLockUnchecked { (filled, missed) } }

    /// Adds as many samples as fit and returns how many that was.
    func write(_ samples: UnsafePointer<Float>, count: Int) -> Int {
        lock.withLockUnchecked {
            let n = min(count, capacity - filled)
            let tail = (head + filled) % capacity
            let first = min(n, capacity - tail)
            (storage + tail).update(from: samples, count: first)
            storage.update(from: samples + first, count: n - first)
            filled += n
            if n > 0 { started = true }
            return n
        }
    }

    /// Takes up to `count` samples, fills the rest with silence, and returns how many were real.
    @discardableResult
    func read(into output: UnsafeMutablePointer<Float>, count: Int) -> Int {
        lock.withLockUnchecked {
            let n = min(count, filled)
            let first = min(n, capacity - head)
            output.update(from: storage + head, count: first)
            (output + first).update(from: storage, count: n - first)
            (output + n).update(repeating: 0, count: count - n)
            head = (head + n) % capacity
            filled -= n
            if started { missed += count - n }
            return n
        }
    }
}
