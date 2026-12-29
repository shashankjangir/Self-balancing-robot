// Lets Python call the controller. The caller owns the memory, so there is no heap here either.
#include <new>

#include "balance_controller.hpp"

using balance::Controller;

#ifdef _WIN32
#define EXPORT extern "C" __declspec(dllexport)
#else
#define EXPORT extern "C"
#endif

EXPORT int32_t balance_size() { return sizeof(Controller); }

EXPORT void balance_init(void* memory, float arm_tilt, uint32_t arm_still_us) {
    balance::Config config;
    config.arm_tilt = arm_tilt;
    config.arm_still_us = arm_still_us;
    new (memory) Controller(config);
}

EXPORT void balance_step(Controller* c, const balance::Sensors* in, balance::Output* out) {
    *out = c->step(*in);
}

EXPORT void balance_target(Controller* c, float distance, float yaw) { c->set_target(distance, yaw); }
EXPORT int32_t balance_arm(Controller* c) { return c->arm(); }
EXPORT void balance_disarm(Controller* c) { c->disarm(); }
EXPORT void balance_clear_fault(Controller* c) { c->clear_fault(); }
