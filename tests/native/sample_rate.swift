// The sample rate of the default microphone: prints it, or sets it to the first argument and waits for the change.
import CoreAudio
import Foundation

var address = AudioObjectPropertyAddress(
    mSelector: kAudioHardwarePropertyDefaultInputDevice, mScope: kAudioObjectPropertyScopeGlobal,
    mElement: kAudioObjectPropertyElementMain)
var device = AudioDeviceID(kAudioObjectUnknown)
var size = UInt32(MemoryLayout<AudioDeviceID>.size)
AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &address, 0, nil, &size, &device)
address.mSelector = kAudioDevicePropertyNominalSampleRate

func rate() -> Double {
    var rate = 0.0
    var size = UInt32(MemoryLayout<Double>.size)
    AudioObjectGetPropertyData(device, &address, 0, nil, &size, &rate)
    return rate
}

if let wanted = CommandLine.arguments.dropFirst().first.flatMap(Double.init) {
    for _ in 0..<50 where rate() != wanted {
        var value = wanted
        AudioObjectSetPropertyData(device, &address, 0, nil, UInt32(MemoryLayout<Double>.size), &value)
        usleep(100_000)
    }
    if rate() != wanted { exit(1) }
}
print(rate())
