// Balance controller for the two-wheel robot. Plain C++17: no ESP32 code, no heap, no exceptions.
// The simulation and the robot compile this same file.
#pragma once

#include <cstdint>

namespace balance {

enum class State : int32_t { Disarmed, Armed, Fault };
enum class Fault : int32_t { None, Tilt, StaleImu, NotFinite };

// Units: metres, radians, seconds, volts. Pitch is positive leaning forwards, yaw turning left.
struct Config {
    float wheel_radius = 0.035f;
    float track = 0.16f;  // between the wheels

    float filter_time = 1.0f;  // how slowly the accelerometer is believed
    float speed_filter_time = 0.03f;

    float pitch_p = 80.0f, pitch_d = 6.0f;                      // 250 times a second
    float speed_p = 0.8f, speed_i = 0.4f, top_lean = 0.13963f;  // 50 times a second; 8 degrees
    float position_p = 0.6f, top_speed = 0.15f;                 // 10 times a second
    float yaw_p = 3.0f, yaw_d = 0.3f, top_turn_volts = 2.0f;
    float top_volts = 7.4f;

    float tilt_cutoff = 0.5236f;         // 30 degrees
    uint32_t stale_after_us = 12000;
    float arm_tilt = 0.08727f;           // arm only within 5 degrees of upright...
    uint32_t arm_still_us = 1000000;     // ...for this long
};

struct Sensors {
    uint32_t now_us;  // may wrap round
    uint32_t imu_us;  // when the latest IMU sample was taken
    float accel_forward, accel_up;  // what the accelerometer feels, in any unit
    float pitch_rate;
    float left_wheel, right_wheel;  // encoder angles, relative to the body
};

struct Output {
    float left_volts, right_volts;
    State state;
    Fault fault;
    float distance, pitch, yaw, speed, pitch_rate, yaw_rate;  // the estimates it used
};

class Controller {
public:
    explicit Controller(const Config& config = {}) : config_(config) {}

    // One control step. Call it every 4 ms, also while disarmed.
    Output step(const Sensors& sensors);

    void set_target(float distance, float yaw);
    bool arm();          // false if it is not safe to
    void disarm();
    void clear_fault();  // back to Disarmed. It never arms by itself.

private:
    void estimate(const Sensors& s, bool fresh);
    void control(Output& out);
    void reset_loops();
    void fail(Fault fault);

    Config config_;
    State state_ = State::Disarmed;
    Fault fault_ = Fault::None;

    bool started_ = false;  // an estimate exists
    bool upright_ = false, healthy_ = false;
    uint32_t now_us_ = 0, imu_us_ = 0, upright_since_us_ = 0;
    float distance_ = 0, pitch_ = 0, yaw_ = 0, speed_ = 0, pitch_rate_ = 0, yaw_rate_ = 0;

    float target_distance_ = 0, target_yaw_ = 0;
    uint32_t count_ = 0;
    float wanted_speed_ = 0, wanted_lean_ = 0, lean_sum_ = 0;
};

}  // namespace balance
