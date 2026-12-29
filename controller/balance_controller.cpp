#include "balance_controller.hpp"

#include <algorithm>
#include <cmath>

namespace balance {
namespace {

constexpr float PI = 3.14159265f;
constexpr uint32_t SPEED_EVERY = 5, POSITION_EVERY = 25;  // control steps
constexpr float PERIOD = 0.004f;

float limit(float value, float most) { return std::clamp(value, -most, most); }

float wrap(float angle) { return std::remainder(angle, 2 * PI); }

bool all_finite(const Sensors& s) {
    return std::isfinite(s.accel_forward) && std::isfinite(s.accel_up) &&
           std::isfinite(s.pitch_rate) && std::isfinite(s.left_wheel) &&
           std::isfinite(s.right_wheel);
}

}  // namespace

Output Controller::step(const Sensors& s) {
    const bool finite = all_finite(s);
    if (finite) estimate(s, !started_ || s.imu_us != imu_us_);
    // Unsigned subtraction stays right when the clock wraps round.
    const bool stale = !started_ || s.now_us - imu_us_ >= config_.stale_after_us;
    healthy_ = finite && !stale;

    const bool upright = healthy_ && std::fabs(pitch_) <= config_.arm_tilt;
    if (upright && !upright_) upright_since_us_ = s.now_us;
    upright_ = upright;
    now_us_ = s.now_us;

    if (state_ == State::Armed) {
        if (!finite) fail(Fault::NotFinite);
        else if (stale) fail(Fault::StaleImu);
        else if (std::fabs(pitch_) > config_.tilt_cutoff) fail(Fault::Tilt);
    }

    Output out{};  // motors off unless armed
    if (state_ == State::Armed) control(out);
    out.state = state_;
    out.fault = fault_;
    out.distance = distance_;
    out.pitch = pitch_;
    out.yaw = yaw_;
    out.speed = speed_;
    out.pitch_rate = pitch_rate_;
    out.yaw_rate = yaw_rate_;
    return out;
}

// The complementary filter: turn with the gyro, and lean slowly towards the accelerometer.
void Controller::estimate(const Sensors& s, bool fresh) {
    const float felt = std::atan2(-s.accel_forward, s.accel_up);
    const float encoder = config_.wheel_radius * (s.left_wheel + s.right_wheel) / 2;
    const float yaw = config_.wheel_radius * (s.right_wheel - s.left_wheel) / config_.track;
    const float radius = config_.wheel_radius;
    if (!started_) {
        started_ = true;
        pitch_ = felt;
        pitch_rate_ = s.pitch_rate;
        distance_ = encoder + radius * pitch_;
        yaw_ = yaw;
        speed_ = yaw_rate_ = 0;
        imu_us_ = s.imu_us;
        return;
    }
    if (fresh) {
        const float dt = static_cast<float>(s.imu_us - imu_us_) * 1e-6f;
        const float turned = pitch_ + s.pitch_rate * dt;
        pitch_ = turned + dt / (config_.filter_time + dt) * wrap(felt - turned);
        pitch_rate_ = s.pitch_rate;
        imu_us_ = s.imu_us;
    }
    const float dt = static_cast<float>(s.now_us - now_us_) * 1e-6f;
    if (dt <= 0) return;
    // The encoders sit on the body, so its own lean is added to get the distance rolled.
    const float distance = encoder + radius * pitch_;
    const float share = dt / (config_.speed_filter_time + dt);
    speed_ += share * ((distance - distance_) / dt - speed_);
    yaw_rate_ += share * ((yaw - yaw_) / dt - yaw_rate_);
    distance_ = distance;
    yaw_ = yaw;
}

// Position loop -> speed loop -> pitch loop.
void Controller::control(Output& out) {
    const Config& c = config_;
    if (count_ % POSITION_EVERY == 0)
        wanted_speed_ = limit(c.position_p * (target_distance_ - distance_), c.top_speed);
    if (count_ % SPEED_EVERY == 0) {
        const float off = wanted_speed_ - speed_;
        lean_sum_ = limit(lean_sum_ + c.speed_i * off * SPEED_EVERY * PERIOD, c.top_lean);
        wanted_lean_ = limit(c.speed_p * off + lean_sum_, c.top_lean);
    }
    ++count_;
    const float wanted = c.pitch_p * (pitch_ - wanted_lean_) + c.pitch_d * pitch_rate_;
    const float turn = c.yaw_p * wrap(target_yaw_ - yaw_) - c.yaw_d * yaw_rate_;
    if (!std::isfinite(wanted) || !std::isfinite(turn)) {
        fail(Fault::NotFinite);
        return;
    }
    // Balancing comes first. Turning gets only the volts that are left over.
    const float forward = limit(wanted, c.top_volts);
    const float spare = std::min(c.top_turn_volts, c.top_volts - std::fabs(forward));
    out.left_volts = forward - limit(turn, spare);
    out.right_volts = forward + limit(turn, spare);
}

void Controller::set_target(float distance, float yaw) {
    if (!std::isfinite(distance) || !std::isfinite(yaw)) return;
    target_distance_ = distance;
    target_yaw_ = yaw;
}

bool Controller::arm() {
    if (state_ != State::Disarmed || !healthy_ || !upright_) return false;
    if (now_us_ - upright_since_us_ < config_.arm_still_us) return false;
    reset_loops();
    state_ = State::Armed;
    return true;
}

void Controller::disarm() {
    if (state_ == State::Armed) state_ = State::Disarmed;
}

void Controller::clear_fault() {
    if (state_ != State::Fault) return;
    state_ = State::Disarmed;
    fault_ = Fault::None;
}

void Controller::reset_loops() {
    count_ = 0;
    wanted_speed_ = wanted_lean_ = lean_sum_ = 0;
}

void Controller::fail(Fault fault) {
    state_ = State::Fault;
    fault_ = fault;
    reset_loops();
}

}  // namespace balance
