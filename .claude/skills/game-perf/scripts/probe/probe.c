#define _GNU_SOURCE
#include <malloc.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <vulkan/vulkan.h>

static VkDevice dev;
static VkPipelineLayout layout;
static uint32_t *code;
static size_t code_size;
static int count, threads, base, release;
static VkPipeline *pipes;
static double *ms;

static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
static int cmp(const void *a, const void *b) { double x = *(double *)a, y = *(double *)b; return x < y ? -1 : x > y; }
static long anon(void) {
  FILE *f = fopen("/proc/self/status", "r"); char b[256]; long a = 0;
  while (fgets(b, sizeof b, f)) if (!strncmp(b, "RssAnon:", 8)) a = atol(b + 8);
  fclose(f); return a;
}
static void need(VkResult r, const char *what) { if (r) { fprintf(stderr, "%s failed: %d\n", what, r); exit(1); } }

static void *work(void *arg) {
  for (int i = (int)(long)arg; i < count; i += threads) {
    int k = base + i;
    VkSpecializationMapEntry e = {0, 0, 4};
    VkSpecializationInfo s = {1, &e, 4, &k};
    VkShaderModuleCreateInfo m = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, 0, 0, code_size, code};
    VkPipelineShaderStageCreateInfo st = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, &m, 0, VK_SHADER_STAGE_FRAGMENT_BIT, 0, "main", &s};
    VkGraphicsPipelineLibraryCreateInfoEXT g = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_LIBRARY_CREATE_INFO_EXT, 0, VK_GRAPHICS_PIPELINE_LIBRARY_FRAGMENT_SHADER_BIT_EXT};
    VkPipelineRenderingCreateInfo r = {VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO, &g};
    VkPipelineMultisampleStateCreateInfo ms_state = {VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO, 0, 0, 1};
    VkPipelineDepthStencilStateCreateInfo ds = {VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO};
    VkGraphicsPipelineCreateInfo ci = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO, &r, VK_PIPELINE_CREATE_LIBRARY_BIT_KHR, 1, &st};
    ci.pMultisampleState = &ms_state; ci.pDepthStencilState = &ds; ci.layout = layout;
    double t0 = now();
    need(vkCreateGraphicsPipelines(dev, 0, 1, &ci, 0, &pipes[i]), "pipeline");
    ms[i] = now() - t0;
    if (release) { vkDestroyPipeline(dev, pipes[i], 0); pipes[i] = 0; }
  }
  return 0;
}

int main(int argc, char **argv) {
  count = atoi(argv[1]); threads = atoi(argv[2]); base = atoi(argv[3]); release = atoi(argv[5]);
  int hold = argc > 6 ? atoi(argv[6]) : 0;
  FILE *f = fopen(argv[4], "rb"); fseek(f, 0, SEEK_END); code_size = ftell(f); rewind(f);
  code = malloc(code_size); fread(code, 1, code_size, f); fclose(f);
  pipes = calloc(count, sizeof *pipes); ms = calloc(count, sizeof *ms);
  VkApplicationInfo ai = {VK_STRUCTURE_TYPE_APPLICATION_INFO, 0, "probe", 1, "probe", 1, VK_API_VERSION_1_3};
  VkInstanceCreateInfo ii = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, 0, 0, &ai};
  VkInstance inst; need(vkCreateInstance(&ii, 0, &inst), "instance");
  uint32_t n = 8; VkPhysicalDevice all[8], pd = 0; vkEnumeratePhysicalDevices(inst, &n, all);
  for (uint32_t i = 0; i < n; i++) { VkPhysicalDeviceProperties p; vkGetPhysicalDeviceProperties(all[i], &p); if (p.vendorID == 0x10de) pd = all[i]; }
  if (!pd) { fprintf(stderr, "no NVIDIA GPU\n"); return 2; }
  VkPhysicalDeviceGraphicsPipelineLibraryFeaturesEXT gl = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_GRAPHICS_PIPELINE_LIBRARY_FEATURES_EXT, 0, 1};
  VkPhysicalDeviceVulkan13Features v13 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES, &gl}; v13.dynamicRendering = 1;
  VkPhysicalDeviceMaintenance5FeaturesKHR m5 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MAINTENANCE_5_FEATURES_KHR, &v13, 1};
  VkPhysicalDeviceFeatures2 ft = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &m5}; ft.features.shaderSampledImageArrayDynamicIndexing = 1;
  const char *ext[] = {"VK_KHR_pipeline_library", "VK_EXT_graphics_pipeline_library", "VK_KHR_maintenance5"};
  float q = 1; VkDeviceQueueCreateInfo qi = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, 0, 0, 0, 1, &q};
  VkDeviceCreateInfo di = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, &ft, 0, 1, &qi, 0, 0, 3, ext};
  need(vkCreateDevice(pd, &di, 0, &dev), "device");
  VkDescriptorSetLayoutBinding b[] = {{0, VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, 8, VK_SHADER_STAGE_FRAGMENT_BIT}, {1, VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER, 1, VK_SHADER_STAGE_FRAGMENT_BIT}};
  VkDescriptorSetLayoutCreateInfo si = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, 0, 0, 2, b};
  VkDescriptorSetLayout set; need(vkCreateDescriptorSetLayout(dev, &si, 0, &set), "set layout");
  VkPipelineLayoutCreateInfo li = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, 0, 0, 1, &set};
  need(vkCreatePipelineLayout(dev, &li, 0, &layout), "layout");
  long r0 = anon(); pthread_t t[64];
  for (long i = 0; i < threads; i++) pthread_create(&t[i], 0, work, (void *)i);
  for (int i = 0; i < threads; i++) pthread_join(t[i], 0);
  long r1 = anon();
  qsort(ms, count, sizeof *ms, cmp);
  printf("{\"held_mb\": %.1f, \"median_ms\": %.3f, \"p99_ms\": %.3f}\n", (r1 - r0) / 1024.0, ms[count / 2], ms[count * 99 / 100]);
  fflush(stdout);
  if (hold) sleep(hold);
  return 0;
}
