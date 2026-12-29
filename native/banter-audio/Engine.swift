import AVFoundation
import CoreAudio

/// The Mac's microphone and speakers, with Apple's echo cancellation.
///
/// Voice processing hears what the engine plays, so it can remove it from the microphone.
final class Engine {
    static let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 24_000, channels: 1, interleaved: false)!

    private let playback: SampleQueue
    private let microphone: SampleQueue
    private let voiceProcessing: Bool
    private var engine = AVAudioEngine()
    private var capture: Capture?
    private var observer: NSObjectProtocol?
    private var restarter: Restarter?

    /// `playback` is emptied by the speakers and `microphone` filled, both at 24 kHz.
    init(playback: SampleQueue, microphone: SampleQueue, voiceProcessing: Bool) {
        self.playback = playback
        self.microphone = microphone
        self.voiceProcessing = voiceProcessing
    }

    /// Call on the main thread. `onRouteChange` runs there after moving to other devices, or failing to.
    func start(onRouteChange: @escaping (Error?) -> Void) throws {
        try build()
        // Python waits 8 s for microphone audio, so give up well before that.
        let restarter = Restarter(every: 0.3, giveUpAfter: 4, attempt: { [weak self] in try self?.build() }, done: onRouteChange)
        self.restarter = restarter
        observer = NotificationCenter.default.addObserver(
            forName: .AVAudioEngineConfigurationChange, object: nil, queue: .main
        ) { [weak self] note in
            // The engine stops itself when its devices change. Our own restart also sends this, while running.
            guard let self, note.object as? AVAudioEngine === self.engine, !self.engine.isRunning else { return }
            restarter.request()
        }
    }

    private func build() throws {
        capture?.stop()
        engine.stop()
        engine = AVAudioEngine()
        let input = engine.inputNode
        if voiceProcessing {
            try input.setVoiceProcessingEnabled(true)
            input.isVoiceProcessingAGCEnabled = false
            input.voiceProcessingOtherAudioDuckingConfiguration = .init(enableAdvancedDucking: false, duckingLevel: .min)
        }
        let inputFormat = input.outputFormat(forBus: 0)
        guard inputFormat.sampleRate > 0, inputFormat.channelCount > 0 else {
            throw HelperError(code: "no_device", message: "no microphone found")
        }

        let playback = playback
        let speaker = AVAudioSourceNode(format: Engine.format) { _, _, frames, buffers in
            let output = UnsafeMutableAudioBufferListPointer(buffers)[0].mData!.assumingMemoryBound(to: Float.self)
            playback.read(into: output, count: Int(frames))
            return noErr
        }
        engine.attach(speaker)
        engine.connect(speaker, to: engine.mainMixerNode, format: Engine.format)
        if voiceProcessing {
            // Voice processing refuses to start unless both sides use one sample rate. The built-in microphone
            // and speakers can differ (48 and 44.1 kHz), and the engine would use each device's own.
            let outputFormat = AVAudioFormat(standardFormatWithSampleRate: inputFormat.sampleRate, channels: 2)
            engine.connect(engine.mainMixerNode, to: engine.outputNode, format: outputFormat)
        }

        let capture = try Capture(from: inputFormat, into: microphone)
        engine.attach(capture.node)
        engine.connect(input, to: capture.node, format: inputFormat)
        engine.prepare()
        try engine.start()
        capture.start()
        self.capture = capture
    }

    static func deviceName(input: Bool) -> String? {
        var address = AudioObjectPropertyAddress(
            mSelector: input ? kAudioHardwarePropertyDefaultInputDevice : kAudioHardwarePropertyDefaultOutputDevice,
            mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
        var device = AudioDeviceID(kAudioObjectUnknown)
        var size = UInt32(MemoryLayout<AudioDeviceID>.size)
        guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &address, 0, nil, &size, &device) == noErr,
            device != kAudioObjectUnknown
        else { return nil }
        address.mSelector = kAudioObjectPropertyName
        address.mScope = kAudioObjectPropertyScopeGlobal
        var name: Unmanaged<CFString>?
        size = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
        guard AudioObjectGetPropertyData(device, &address, 0, nil, &size, &name) == noErr else { return nil }
        return name?.takeRetainedValue() as String?
    }
}

/// Takes the first microphone channel in the audio callback, and converts it to 24 kHz on its own thread.
private final class Capture: @unchecked Sendable {
    let node: AVAudioSinkNode
    private let raw: SampleQueue
    private let output: SampleQueue
    private let format: AVAudioFormat
    private let converter: AVAudioConverter
    private let stopping = NSLock()
    private var running = true

    init(from input: AVAudioFormat, into output: SampleQueue) throws {
        guard let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: input.sampleRate, channels: 1, interleaved: false),
            let converter = AVAudioConverter(from: format, to: Engine.format)
        else { throw HelperError(code: "engine", message: "cannot convert audio from \(input)") }
        self.format = format
        self.converter = converter
        self.output = output
        let raw = SampleQueue(capacity: Int(input.sampleRate))
        self.raw = raw
        node = AVAudioSinkNode { _, frames, buffers in
            if let data = buffers.pointee.mBuffers.mData {
                _ = raw.write(data.assumingMemoryBound(to: Float.self), count: Int(frames))
            }
            return noErr
        }
    }

    func start() {
        let thread = Thread { [self] in convert() }
        thread.qualityOfService = .userInteractive
        thread.start()
    }

    /// Returns once the thread no longer writes to the shared queue.
    func stop() { stopping.withLock { running = false } }

    private func convert() {
        let size = 1024
        let source = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(size))!
        let target = AVAudioPCMBuffer(pcmFormat: Engine.format, frameCapacity: 4096)!
        while true {
            let available = min(raw.state.queued, size)
            let more = stopping.withLock { () -> Bool in
                guard running else { return false }
                guard available > 0 else { return true }
                raw.read(into: source.floatChannelData![0], count: available)
                source.frameLength = AVAudioFrameCount(available)
                var given = false
                converter.convert(to: target, error: nil) { _, status in
                    status.pointee = given ? .noDataNow : .haveData
                    defer { given = true }
                    return given ? nil : source
                }
                _ = output.write(target.floatChannelData![0], count: Int(target.frameLength))
                return true
            }
            if !more { return }
            if available == 0 { usleep(4000) }
        }
    }
}
