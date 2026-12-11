// SPDX-License-Identifier: GPL-3.0-or-later
// rp4-tuning: tiny frame-pipeline tracer. Off unless armed: `adb shell setprop debug.eden.trace 1` records
// debug.eden.trace.secs (default 10) seconds of begin/end events into files/rp4-trace.bin (+ rp4-trace-threads.txt).
// Set the property back to 0 to re-arm.

#pragma once

#include <cstdint>

namespace Common::Rp4Trace {

enum class Ev : uint16_t {
    Vsync = 0,         // emulated vsync: compose on display (B/E)
    HwcAcquire = 1,    // instant, arg = CacheStatus (0 none, 1 acquired new, 2 reused)
    ReqComposite = 2,  // nvdisp Composite -> GPU::RequestComposite (B/E)
    GpuCmd = 3,        // GPU thread command (B/E), arg = command type
    PushWait = 4,      // caller blocked in ThreadManager::PushCommand (B/E)
    RvComposite = 5,   // RendererVulkan::Composite (B/E)
    GetFrame = 6,      // PresentManager::GetRenderFrame (B/E)
    PresentCopy = 7,   // PresentManager::CopyToSwapchain (B/E)
    AcquireImage = 8,  // Swapchain::AcquireNextImage (B/E)
    QueuePresent = 9,  // Swapchain::Present (B/E)
    Submit = 10,       // MasterSemaphore::SubmitQueue (B/E), arg = host tick
    SemWait = 11,      // MasterSemaphore::Wait slow path (B/E), arg = tick
    Dequeue = 12,      // BufferQueueProducer::DequeueBuffer (B/E)
    Queue = 13,        // BufferQueueProducer::QueueBuffer (instant)
    WorkerWait = 14,   // Scheduler::WaitWorker (B/E)
    LayerWait = 15,    // present Layer::ConfigureDraw resource wait (B/E), arg = image_count << 16 | image_index
    Finish = 16,       // Scheduler::Finish (B/E)
    AdaptDraw = 17,    // window_adapt->Draw in BlitScreen::DrawToFrame (B/E)
    AppletCapture = 18,// RenderAppletCaptureLayer (B/E)
    Screenshot = 19,   // RenderScreenshot (B/E)
    CompFlush = 20,    // scheduler.Flush(render_ready) in Composite (B/E)
    RpBegin = 21,      // Scheduler::RequestRenderpass began a new render pass (instant), arg = framebuffer handle
    RpEnd = 22,        // Scheduler::EndRenderPass ended one (instant), arg = reason: 1 framebuffer switch,
                       // 0 other (submit etc.), else caller address relative to &Emit (see CodeOffset)
    RpArea = 23,       // with RpBegin: arg = width | height << 14 | num_images << 28
    ClearOp = 24,      // RasterizerVulkan::Clear (instant), arg bits: 0 no draw yet in this pass, 1 full render
                       // area, 2 color RGBA, 3 depth/stencil, 4 masked color (blit path)
    GpuPassIdx = 25,   // with RpBegin (timestamp profiler, debug.eden.gpuprof=1): arg = query pair index
    GpuPassTime = 26,  // readback: preceded by GpuPassIdx with the index; arg = end - begin in ns
    GpuDispatch = 27,  // compute dispatch timed by the gpuprof (instant, just before its GpuPassIdx), arg = pipeline id
    GpuDispatchDim = 28, // with GpuDispatch: arg = groups x | y << 11 | z << 22 (each clamped to 11/11/10 bits)
};

void Emit(Ev ev, uint16_t phase, uint32_t arg);

/// Android system property as a flag ("1" = true), read each call; `def` when unset or off-Android.
bool PropFlag(const char* name, bool def);

/// Android system property as an integer, read each call; `def` when unset, empty or off-Android.
// uplog: in-order buffer copies issued while a render pass was open [0], and while that pass had draws [1].
inline long up_split[2];
// uplog: which buffer-cache caller synchronized the buffer (set before SynchronizeBuffer), splits counted per caller.
inline int up_site;
inline long up_split_site[16];
long PropInt(const char* name, long def);

/// Code address relative to Emit(), for symbolizing caller addresses (rp4-trace-threads.txt records &Emit).
uint32_t CodeOffset(const void* addr);

inline void Begin(Ev ev, uint32_t arg = 0) { Emit(ev, 0, arg); }
inline void End(Ev ev, uint32_t arg = 0) { Emit(ev, 1, arg); }
inline void Instant(Ev ev, uint32_t arg = 0) { Emit(ev, 2, arg); }

struct Scope {
    Ev ev;
    uint32_t arg;
    explicit Scope(Ev ev_, uint32_t arg_ = 0) : ev{ev_}, arg{arg_} { Begin(ev, arg); }
    ~Scope() { End(ev, arg); }
};

} // namespace Common::Rp4Trace
