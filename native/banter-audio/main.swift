// The microphone and speakers for banter, as a process that Python starts.
//
//   stdin   audio to play: float32, mono, 24 kHz. When it closes, the helper exits.
//   stdout  the microphone in blocks of 1928 bytes: uint32 samples waiting to be played,
//           uint32 samples that came too late so far, then 480 float32 samples (20 ms).
//   stderr  one JSON object per line: ready, route_changed, power, error.
import AVFoundation

struct HelperError: Error {
    let code: String
    let message: String
}

let blockSamples = 480
let arguments = Set(CommandLine.arguments.dropFirst())
let playback = SampleQueue(capacity: 30 * 24_000)
let microphone = SampleQueue(capacity: 5 * 24_000)
signal(SIGPIPE, SIG_IGN)

func send(_ event: String, _ fields: [String: Any] = [:]) {
    var line = try! JSONSerialization.data(withJSONObject: fields.merging(["event": event]) { $1 }, options: .sortedKeys)
    line.append(0x0A)
    try? FileHandle.standardError.write(contentsOf: line)
}

func fail(_ error: Error) -> Never {
    let known = error as? HelperError
    send("error", ["code": known?.code ?? "engine", "message": known?.message ?? error.localizedDescription])
    exit(1)
}

func sendDevices(_ event: String) {
    send(event, [
        "input": Engine.deviceName(input: true) ?? "unknown",
        "output": Engine.deviceName(input: false) ?? "unknown",
    ])
}

func sendPower() {
    let info = ProcessInfo.processInfo
    let thermal =
        switch info.thermalState {
        case .nominal: "nominal"
        case .fair: "fair"
        case .serious: "serious"
        default: "critical"
        }
    send("power", ["thermal": thermal, "low_power": info.isLowPowerModeEnabled])
}

func onThread(_ work: @escaping () -> Void) {
    let thread = Thread(block: work)
    thread.qualityOfService = .userInteractive
    thread.start()
}

/// Moves audio from stdin to the playback queue, waiting while it is full.
func readPlayback() {
    var bytes = [UInt8](repeating: 0, count: 1 << 16)
    var kept = 0  // bytes of a sample whose rest has not arrived yet
    while true {
        let n = bytes.withUnsafeMutableBytes { read(0, $0.baseAddress! + kept, $0.count - kept) }
        if n < 0 && errno == EINTR { continue }
        if n <= 0 { exit(0) }
        let total = kept + n
        let count = total / 4
        bytes.withUnsafeBytes { raw in
            let samples = raw.bindMemory(to: Float.self).baseAddress!
            var done = 0
            while done < count {
                done += playback.write(samples + done, count: count - done)
                if done < count { usleep(10_000) }
            }
        }
        kept = total % 4
        for i in 0..<kept { bytes[i] = bytes[count * 4 + i] }
    }
}

/// Sends one block, taking the samples from `queue`.
func sendBlock(from queue: SampleQueue) {
    var block = [UInt32](repeating: 0, count: 2 + blockSamples)
    block.withUnsafeMutableBytes { raw in
        let samples = (raw.baseAddress! + 8).assumingMemoryBound(to: Float.self)
        queue.read(into: samples, count: blockSamples)
        let state = playback.state
        raw.storeBytes(of: UInt32(clamping: state.queued), toByteOffset: 0, as: UInt32.self)
        raw.storeBytes(of: UInt32(clamping: state.missed), toByteOffset: 4, as: UInt32.self)
        var sent = 0
        while sent < raw.count {
            let n = write(1, raw.baseAddress! + sent, raw.count - sent)
            if n < 0 && errno == EINTR { continue }
            if n <= 0 { exit(0) }
            sent += n
        }
    }
}

func requestMicrophone() throws {
    guard AVCaptureDevice.default(for: .audio) != nil else {
        throw HelperError(code: "no_device", message: "no microphone found")
    }
    let answered = DispatchSemaphore(value: 0)
    AVCaptureDevice.requestAccess(for: .audio) { _ in answered.signal() }
    answered.wait()
    guard AVCaptureDevice.authorizationStatus(for: .audio) == .authorized else {
        throw HelperError(code: "mic_denied", message: "microphone access is off")
    }
}

if arguments.contains("--loopback") {
    onThread(readPlayback)
    onThread {
        var next = DispatchTime.now()
        while true {
            sendBlock(from: playback)
            next = next + .milliseconds(20)
            let now = DispatchTime.now()
            if next > now { usleep(UInt32((next.uptimeNanoseconds - now.uptimeNanoseconds) / 1000)) }
        }
    }
    RunLoop.main.run()
}

do { try requestMicrophone() } catch { fail(error) }
if arguments.contains("--check") {
    sendDevices("ready")
    exit(0)
}

let engine = Engine(
    playback: playback, microphone: microphone, voiceProcessing: !arguments.contains("--no-voice-processing"))
do {
    try engine.start { error in
        if let error { fail(error) }
        sendDevices("route_changed")
    }
} catch { fail(error) }
sendDevices("ready")
sendPower()
for name in [ProcessInfo.thermalStateDidChangeNotification, .NSProcessInfoPowerStateDidChange] {
    NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { _ in sendPower() }
}
onThread(readPlayback)
onThread {
    while true {
        if microphone.state.queued >= blockSamples { sendBlock(from: microphone) } else { usleep(4000) }
    }
}
RunLoop.main.run()
