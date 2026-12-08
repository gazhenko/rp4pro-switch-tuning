#!/usr/bin/env python3
"""Add the rp4 frame-pipeline tracer to an Eden v0.2.1 tree: apply_trace.py <eden root> <patch dir>"""
import os, shutil, sys
root, pdir = sys.argv[1], sys.argv[2]
T = 'Common::Rp4Trace::'
INC = '#include "common/rp4_trace.h"\n'

def edit(rel, old, new):
    p = os.path.join(root, 'src', rel); s = open(p).read()
    assert s.count(old) == 1, (rel, old[:70], s.count(old))
    s = s.replace(old, new, 1)
    if not rel.endswith('.txt') and INC not in s:  # after the first #include
        i = s.index('#include'); s = s[:i] + INC + s[i:]
    open(p, 'w').write(s)

for f in ('rp4_trace.h', 'rp4_trace.cpp'):
    shutil.copy(os.path.join(pdir, f), os.path.join(root, 'src/common', f))
edit('common/CMakeLists.txt', '    concepts.h\n', '    concepts.h\n    rp4_trace.cpp\n    rp4_trace.h\n')

edit('core/hle/service/vi/conductor.cpp',
     '        m_container.ComposeOnDisplay(&m_swap_interval, &m_compose_speed_scale, display_id);\n',
     f'        {T}Begin({T}Ev::Vsync);\n'
     '        m_container.ComposeOnDisplay(&m_swap_interval, &m_compose_speed_scale, display_id);\n'
     f'        {T}End({T}Ev::Vsync, static_cast<uint32_t>(m_swap_interval));\n')
edit('core/hle/service/nvnflinger/hardware_composer.cpp', '        // If we failed, skip this layer.\n',
     f'        if (!layer->is_overlay) {T}Instant({T}Ev::HwcAcquire, static_cast<uint32_t>(result));\n'
     '        // If we failed, skip this layer.\n')
edit('core/hle/service/nvdrv/devices/nvdisp_disp0.cpp',
     '    system.GPU().RequestComposite(std::move(output_layers), std::move(output_fences));\n',
     f'    {T}Begin({T}Ev::ReqComposite);\n'
     '    system.GPU().RequestComposite(std::move(output_layers), std::move(output_fences));\n'
     f'    {T}End({T}Ev::ReqComposite);\n')
edit('video_core/gpu_thread.cpp', '''            if (auto* submit_list = std::get_if<SubmitListCommand>(&next.data)) {''',
     f'''            const auto rp4_type = static_cast<uint32_t>(next.data.index());
            {T}Begin({T}Ev::GpuCmd, rp4_type);
            if (auto* submit_list = std::get_if<SubmitListCommand>(&next.data)) {{''')
edit('video_core/gpu_thread.cpp', '            state.signaled_fence.store(next.fence);\n',
     f'            {T}End({T}Ev::GpuCmd, rp4_type);\n            state.signaled_fence.store(next.fence);\n')
edit('video_core/gpu_thread.cpp', '''    if (block) {
        state.cv.wait(''', f'''    if (block) {{
        {T}Scope rp4_scope{{{T}Ev::PushWait}};
        state.cv.wait(''')
edit('video_core/renderer_vulkan/renderer_vulkan.cpp',
     'void RendererVulkan::Composite(std::span<const Tegra::FramebufferConfig> framebuffers) {\n',
     'void RendererVulkan::Composite(std::span<const Tegra::FramebufferConfig> framebuffers) {\n'
     f'    {T}Scope rp4_scope{{{T}Ev::RvComposite}};\n')
edit('video_core/renderer_vulkan/vk_present_manager.cpp', 'Frame* PresentManager::GetRenderFrame() {\n',
     f'Frame* PresentManager::GetRenderFrame() {{\n    {T}Scope rp4_scope{{{T}Ev::GetFrame}};\n')
edit('video_core/renderer_vulkan/vk_present_manager.cpp', 'void PresentManager::CopyToSwapchain(Frame* frame) {\n',
     f'void PresentManager::CopyToSwapchain(Frame* frame) {{\n    {T}Scope rp4_scope{{{T}Ev::PresentCopy}};\n')
edit('video_core/renderer_vulkan/vk_swapchain.cpp', 'bool Swapchain::AcquireNextImage() {\n',
     f'bool Swapchain::AcquireNextImage() {{\n    {T}Scope rp4_scope{{{T}Ev::AcquireImage}};\n')
edit('video_core/renderer_vulkan/vk_swapchain.cpp', 'void Swapchain::Present(VkSemaphore render_semaphore) {\n',
     f'void Swapchain::Present(VkSemaphore render_semaphore) {{\n    {T}Scope rp4_scope{{{T}Ev::QueuePresent}};\n')
edit('video_core/renderer_vulkan/vk_master_semaphore.cpp', '''                                      u64 host_tick) {
    if (semaphore) {''', f'''                                      u64 host_tick) {{
    {T}Scope rp4_scope{{{T}Ev::Submit, static_cast<uint32_t>(host_tick)}};
    if (semaphore) {{''')
edit('video_core/renderer_vulkan/vk_master_semaphore.cpp', '    // If none of the above is hit, fallback to a regular wait\n',
     f'    {T}Scope rp4_scope{{{T}Ev::SemWait, static_cast<uint32_t>(tick)}};\n'
     '    // If none of the above is hit, fallback to a regular wait\n')
edit('video_core/renderer_vulkan/vk_scheduler.cpp', 'void Scheduler::WaitWorker() {\n',
     f'void Scheduler::WaitWorker() {{\n    {T}Scope rp4_scope{{{T}Ev::WorkerWait}};\n')
edit('core/hle/service/nvnflinger/buffer_queue_producer.cpp',
     '                                          u32 height, PixelFormat format, u32 usage) {\n',
     '                                          u32 height, PixelFormat format, u32 usage) {\n'
     f'    {T}Scope rp4_scope{{{T}Ev::Dequeue}};\n')
edit('core/hle/service/nvnflinger/buffer_queue_producer.cpp',
     'Status BufferQueueProducer::QueueBuffer(s32 slot, const QueueBufferInput& input, QueueBufferOutput* output) {\n',
     'Status BufferQueueProducer::QueueBuffer(s32 slot, const QueueBufferInput& input, QueueBufferOutput* output) {\n'
     f'    {T}Instant({T}Ev::Queue);\n')
print('applied')
