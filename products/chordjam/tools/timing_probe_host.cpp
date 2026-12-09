#include <windows.h>
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#ifndef VSTCALLBACK
#define VSTCALLBACK CALLBACK
#endif

using VstInt8 = int8_t;
using VstInt16 = int16_t;
using VstInt32 = int32_t;
using VstIntPtr = intptr_t;
using VstFloat32 = float;

struct AEffect;
using AudioMasterCallback = VstIntPtr (VSTCALLBACK *)(AEffect*, VstInt32, VstInt32, VstIntPtr, void*, VstFloat32);
using AEffectDispatcherProc = VstIntPtr (VSTCALLBACK *)(AEffect*, VstInt32, VstInt32, VstIntPtr, void*, VstFloat32);
using AEffectProcessProc = void (VSTCALLBACK *)(AEffect*, float**, float**, VstInt32);
using AEffectSetParameterProc = void (VSTCALLBACK *)(AEffect*, VstInt32, VstFloat32);
using AEffectGetParameterProc = VstFloat32 (VSTCALLBACK *)(AEffect*, VstInt32);

struct AEffect {
    VstInt32 magic;
    AEffectDispatcherProc dispatcher;
    AEffectProcessProc process;
    AEffectSetParameterProc setParameter;
    AEffectGetParameterProc getParameter;
    VstInt32 numPrograms;
    VstInt32 numParams;
    VstInt32 numInputs;
    VstInt32 numOutputs;
    VstInt32 flags;
    VstIntPtr reserved1;
    VstIntPtr reserved2;
    VstInt32 initialDelay;
    VstInt32 realQualities;
    VstInt32 offQualities;
    VstFloat32 ioRatio;
    void* object;
    void* user;
    VstInt32 uniqueID;
    VstInt32 version;
    AEffectProcessProc processReplacing;
    void* processDoubleReplacing;
    char future[56];
};

struct VstTimeInfo {
    double samplePos;
    double sampleRate;
    double nanoSeconds;
    double ppqPos;
    double tempo;
    double ppqBarStartPos;
    double cycleStartPos;
    double cycleEndPos;
    VstInt32 timeSigNumerator;
    VstInt32 timeSigDenominator;
    VstInt32 smpteOffset;
    VstInt32 smpteFrameRate;
    VstInt32 samplesToNextClock;
    VstInt32 flags;
};

static_assert(sizeof(VstTimeInfo) == 88);
static_assert(offsetof(VstTimeInfo, ppqBarStartPos) == 40);
static_assert(offsetof(VstTimeInfo, timeSigNumerator) == 64);
static_assert(offsetof(VstTimeInfo, flags) == 84);

struct VstEvent {
    VstInt32 type;
    VstInt32 byteSize;
    VstInt32 deltaFrames;
    VstInt32 flags;
};

struct VstMidiEvent {
    VstInt32 type;
    VstInt32 byteSize;
    VstInt32 deltaFrames;
    VstInt32 flags;
    VstInt32 noteLength;
    VstInt32 noteOffset;
    char midiData[4];
    VstInt8 detune;
    VstInt8 noteOffVelocity;
    VstInt8 reserved1;
    VstInt8 reserved2;
};

struct VstEvents {
    VstInt32 numEvents;
    VstIntPtr reserved;
    VstEvent* events[2];
};

enum {
    kVstMidiType = 1,
    kVstMidiEventIsLive = 1 << 1,
    kVstMidiEventIsRealtime = 1 << 2,
};

enum {
    effOpen = 0,
    effClose = 1,
    effSetProgram = 2,
    effGetProgram = 3,
    effSetProgramName = 4,
    effGetProgramName = 5,
    effSetSampleRate = 10,
    effSetBlockSize = 11,
    effMainsChanged = 12,
    effSetChunk = 24,
    effProcessEvents = 25,
    effGetPlugCategory = 35,
    effGetEffectName = 45,
    effGetVendorString = 47,
    effGetProductString = 48,
    effCanDo = 51,
};

enum {
    audioMasterVersion = 1,
    audioMasterCurrentId = 2,
    audioMasterGetTime = 7,
    audioMasterProcessEvents = 8,
    audioMasterWantMidi = 6,
    audioMasterGetSampleRate = 16,
    audioMasterGetBlockSize = 17,
    audioMasterGetVendorString = 47,
    audioMasterGetProductString = 48,
    audioMasterGetVendorVersion = 49,
    audioMasterCanDo = 51,
    audioMasterGetLanguage = 58,
};

struct OutMsg {
    int delta;
    unsigned char status;
    unsigned char data1;
    unsigned char data2;
};

static std::vector<OutMsg> gOut;
static VstTimeInfo gTime{};
static double rate=44100., bpm=120.;

static void capture(VstEvents* events) {
    if (!events) return;
    for (VstInt32 i = 0; i < events->numEvents; ++i) {
        VstEvent* base = nullptr;
        std::memcpy(&base, reinterpret_cast<const unsigned char*>(events) + offsetof(VstEvents, events) + static_cast<size_t>(i) * sizeof(base), sizeof(base));
        if (!base || base->type != kVstMidiType) continue;
        auto* msg = reinterpret_cast<VstMidiEvent*>(base);
        OutMsg out{
            msg->deltaFrames,
            static_cast<unsigned char>(msg->midiData[0]),
            static_cast<unsigned char>(msg->midiData[1]),
            static_cast<unsigned char>(msg->midiData[2])
        };
        gOut.push_back(out);
        std::printf("MIDI_OUT frame=%lld delta=%d bytes=%02X %02X %02X\n",
                    static_cast<long long>(gTime.samplePos), out.delta, out.status, out.data1, out.data2);
    }
}

static VstIntPtr VSTCALLBACK host(AEffect*, VstInt32 opcode, VstInt32, VstIntPtr, void* ptr, VstFloat32) {
    switch (opcode) {
        case audioMasterVersion:
            return 2400;
        case audioMasterCurrentId:
            return 0;
        case audioMasterGetSampleRate:
            return static_cast<VstIntPtr>(rate);
        case audioMasterGetBlockSize:
            return 512;
        case audioMasterWantMidi:
            return 1;
        case audioMasterProcessEvents:
            capture(reinterpret_cast<VstEvents*>(ptr));
            return 1;
        case audioMasterGetTime:
            gTime.sampleRate = rate;
            gTime.tempo = bpm;
            gTime.ppqPos = gTime.samplePos * gTime.tempo / (60.0 * gTime.sampleRate);
            gTime.ppqBarStartPos = static_cast<long>(gTime.ppqPos / 4.0) * 4.0;
            gTime.timeSigNumerator = 4;
            gTime.timeSigDenominator = 4;
            gTime.flags = (1 << 1) | (1 << 9) | (1 << 10) | (1 << 11) | (1 << 13);
            return reinterpret_cast<VstIntPtr>(&gTime);
        case audioMasterCanDo: {
            const char* text = reinterpret_cast<const char*>(ptr);
            if (!text) return 0;
            if (std::strcmp(text, "sendVstEvents") == 0) return 1;
            if (std::strcmp(text, "sendVstMidiEvent") == 0) return 1;
            if (std::strcmp(text, "receiveVstMidiEvent") == 0) return 1;
            return 0;
        }
        case audioMasterGetVendorString:
            if (ptr) std::strncpy(static_cast<char*>(ptr), "OpenAI RE Host", 63);
            return 1;
        case audioMasterGetProductString:
            if (ptr) std::strncpy(static_cast<char*>(ptr), "AudioModern Chordjam Clean-Room Harness", 63);
            return 1;
        case audioMasterGetVendorVersion:
            return 1;
        case audioMasterGetLanguage:
            return 1;
        default:
            return 0;
    }
}

using PluginMain = AEffect* (VSTCALLBACK *)(AudioMasterCallback);

static void sendMidi(AEffect* fx, unsigned char status, unsigned char data1, unsigned char data2) {
    VstMidiEvent msg{};
    msg.type = kVstMidiType;
    msg.byteSize = sizeof(VstMidiEvent);
    msg.deltaFrames = 0;
    msg.flags = kVstMidiEventIsLive | kVstMidiEventIsRealtime;
    msg.noteLength = 0;
    msg.noteOffset = 0;
    msg.midiData[0] = static_cast<char>(status);
    msg.midiData[1] = static_cast<char>(data1);
    msg.midiData[2] = static_cast<char>(data2);
    VstEvents events{};
    events.numEvents = 1;
    events.events[0] = reinterpret_cast<VstEvent*>(&msg);
    fx->dispatcher(fx, effProcessEvents, 0, 0, &events, 0.0f);
}

static void process(AEffect* fx, int blocks) {
    const int n = 512;
    float inL[n] = {};
    float inR[n] = {};
    float outL[n] = {};
    float outR[n] = {};
    float* in[2] = {inL, inR};
    float* out[2] = {outL, outR};
    if (fx->processReplacing) {
        for (int i = 0; i < blocks; ++i) {
            fx->processReplacing(fx, in, out, n);
            gTime.samplePos += n;
        }
    }
}

int main(int argc, char** argv) {
    if (argc != 8) {
        std::fprintf(stderr, "usage: chordjam_state_probe_host.exe PLUGIN_DLL NOTE VELOCITY CHUNK_FILE HOLD_BLOCKS RATE BPM\n");
        return 2;
    }

    std::setvbuf(stdout, nullptr, _IONBF, 0);
    const bool allNotes = std::strcmp(argv[2], "all") == 0;
    const bool full = std::strcmp(argv[2], "full") == 0;
    const int note = full ? 0 : (allNotes ? 60 : std::atoi(argv[2]));
    const int hold = std::atoi(argv[5]);
    rate=std::atof(argv[6]);bpm=std::atof(argv[7]);
    if(rate<8000||rate>192000||bpm<20||bpm>300)return 2;
    if (hold < 1 || hold > 512) return 2;
    const int velocity = std::atoi(argv[3]);
    const char* chunkPath = argv[4];
    if (note < 0 || note > 127 || velocity < 1 || velocity > 127) return 2;
    std::printf("INPUT note=%d velocity=%d\n", note, velocity);

    std::FILE* chunkFile = std::fopen(chunkPath, "rb");
    if (!chunkFile) {
        std::fprintf(stderr, "chunk fopen failed\n");
        return 8;
    }
    std::fseek(chunkFile, 0, SEEK_END);
    const long chunkSize = std::ftell(chunkFile);
    std::rewind(chunkFile);
    if (chunkSize <= 0) {
        std::fclose(chunkFile);
        return 8;
    }
    std::vector<unsigned char> chunk(static_cast<size_t>(chunkSize));
    const size_t chunkRead = std::fread(chunk.data(), 1, chunk.size(), chunkFile);
    std::fclose(chunkFile);
    if (chunkRead != chunk.size()) return 8;

    HMODULE module = LoadLibraryA(argv[1]);
    if (!module) {
        std::fprintf(stderr, "LoadLibrary failed err=%u\n", static_cast<unsigned>(GetLastError()));
        return 3;
    }

    auto mainProc = reinterpret_cast<PluginMain>(GetProcAddress(module, "VSTPluginMain"));
    if (!mainProc)
        mainProc = reinterpret_cast<PluginMain>(GetProcAddress(module, "main"));
    if (!mainProc) {
        std::fprintf(stderr, "VSTPluginMain/main export not found\n");
        FreeLibrary(module);
        return 4;
    }

    AEffect* fx = mainProc(host);
    if (!fx || fx->magic != 0x56737450) {
        std::fprintf(stderr, "invalid AEffect/magic\n");
        if (fx && fx->dispatcher) fx->dispatcher(fx, effClose, 0, 0, nullptr, 0.0f);
        FreeLibrary(module);
        return 5;
    }

    char name[128] = {};
    char vendor[128] = {};
    char product[128] = {};
    fx->dispatcher(fx, effGetEffectName, 0, 0, name, 0.0f);
    fx->dispatcher(fx, effGetVendorString, 0, 0, vendor, 0.0f);
    fx->dispatcher(fx, effGetProductString, 0, 0, product, 0.0f);
    std::printf("PLUGIN name=%s vendor=%s product=%s params=%d inputs=%d outputs=%d\n",
                name, vendor, product, fx->numParams, fx->numInputs, fx->numOutputs);

    fx->dispatcher(fx, effOpen, 0, 0, nullptr, 0.0f);
    const VstIntPtr setChunkResult = fx->dispatcher(
        fx, effSetChunk, 1, static_cast<VstIntPtr>(chunk.size()), chunk.data(), 0.0f);
    std::printf("STATE_CHUNK_APPLIED size=%ld result=%ld\n",
                static_cast<long>(chunk.size()), static_cast<long>(setChunkResult));
    fx->dispatcher(fx, effSetSampleRate, 0, 0, nullptr, static_cast<float>(rate));
    fx->dispatcher(fx, effSetBlockSize, 0, 512, nullptr, 0.0f);
    fx->dispatcher(fx, effMainsChanged, 0, 1, nullptr, 0.0f);

    for (int program = 0; program < (fx->numPrograms > 0 ? 1 : 0); ++program) {
        fx->dispatcher(fx, effSetProgram, 0, program, nullptr, 0.0f);
        std::printf("PROGRAM %d\n", program);
        for (int n=note; n<(full ? 128 : (allNotes ? 72 : note+1)); ++n) {
            std::printf("NOTE_BEGIN %d frame=%lld\n", n, static_cast<long long>(gTime.samplePos));
            sendMidi(fx, 0x90, static_cast<unsigned char>(n), static_cast<unsigned char>(velocity));
            process(fx, hold);
            sendMidi(fx, 0x80, static_cast<unsigned char>(n), 0);
            process(fx, hold>8?32:2);
            std::printf("NOTE_END %d\n", n);
        }
    }

    fx->dispatcher(fx, effMainsChanged, 0, 0, nullptr, 0.0f);
    fx->dispatcher(fx, effClose, 0, 0, nullptr, 0.0f);
    FreeLibrary(module);

    int noteOn = 0;
    for (const auto& msg : gOut)
        if ((msg.status & 0xF0) == 0x90 && msg.data2 != 0) ++noteOn;

    std::printf("RESULT events=%zu\n", gOut.size());
    std::printf("SUMMARY note_on=%d\n", noteOn);
    return noteOn > 0 ? 0 : 6;
}
