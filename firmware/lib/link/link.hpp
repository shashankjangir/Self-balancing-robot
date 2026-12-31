// The messages between the laptop's transmitter and the robots, and the rules for obeying them.
// Plain C++17: no ESP32 code, no heap, no exceptions. test_link.py runs this same file on a PC.
#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>

namespace radio_link {

constexpr uint32_t LOST_MS = 300;    // without a command for this long, the signal counts as lost
constexpr uint32_t COMMAND_MS = 20;  // the transmitter sends a command this often
constexpr uint32_t STATUS_MS = 50;   // and a robot answers this often

enum class Robot : uint8_t { TwoWheel = 1, Ballbot = 2 };
constexpr int ROBOTS = 2;

// What the driver wants. Stand balances on the spot; Off lets the robot fall.
enum class Mode : uint8_t { Off, Stand, Drive };

struct Command {
    Mode mode = Mode::Off;
    float right = 0, forward = 0;  // the stick, from -1 to 1. Zero unless the mode is Drive
};

enum class State : uint8_t { WaitingForOff, Off, Standing, Driving, Fault };

struct Status {
    State state = State::WaitingForOff;
    bool is_measured = false;       // false: there are no sensors yet, and the numbers mean nothing
    float lean_x = 0, lean_y = 0;   // degrees. The two-wheel robot leans along x only
    float x = 0, y = 0;             // m
    float battery = 0;              // V
    uint16_t missed = 0;            // commands that never arrived
    uint32_t answers = 0;           // the counter of the latest command that did
    uint16_t held_ms = 0;           // how long ago that was
};

// Every message starts with these, and ends with a check value over everything before it.
struct Header {
    Robot robot = Robot::TwoWheel;
    uint32_t session = 0;  // a random number from when the sender started
    uint32_t counter = 0;  // goes up by one with every message
};

constexpr size_t LONGEST = 48;  // bytes. ESP-NOW allows 250

struct Packet {
    uint8_t bytes[LONGEST];
    size_t size = 0;
};

namespace detail {

constexpr uint16_t MARK = 0xBA1A;
constexpr uint8_t VERSION = 1;  // raise it whenever the layout changes
enum class Kind : uint8_t { Command = 1, Status = 2 };

// CRC-16/CCITT-FALSE
inline uint16_t check_value(const uint8_t* data, size_t size) {
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < size; i++) {
        crc ^= static_cast<uint16_t>(data[i] << 8);
        for (int bit = 0; bit < 8; bit++) {
            crc = static_cast<uint16_t>(crc & 0x8000 ? (crc << 1) ^ 0x1021 : crc << 1);
        }
    }
    return crc;
}

// Numbers are written byte by byte, smallest first, so that every computer reads them the same.
class Writer {
public:
    explicit Writer(Packet& packet) : packet_(packet) { packet_.size = 0; }

    void put(uint32_t value, int count) {
        for (int i = 0; i < count; i++) packet_.bytes[packet_.size++] = static_cast<uint8_t>(value >> (8 * i));
    }
    // A real number as a whole number of steps, kept within what fits.
    void put(float value, float step, int count) {
        const float most = count == 2 ? 32767.0f : 2.0e9f;
        float steps = std::isfinite(value) ? value / step : 0.0f;
        steps = steps > most ? most : steps < -most ? -most : steps;
        put(static_cast<uint32_t>(static_cast<int32_t>(std::lround(steps))), count);
    }

private:
    Packet& packet_;
};

class Reader {
public:
    explicit Reader(const uint8_t* bytes) : next_(bytes) {}

    uint32_t take(int count) {
        uint32_t value = 0;
        for (int i = 0; i < count; i++) value |= static_cast<uint32_t>(*next_++) << (8 * i);
        return value;
    }
    float take(float step, int count) {
        const uint32_t raw = take(count);
        const int32_t steps = count == 2 ? static_cast<int16_t>(raw) : static_cast<int32_t>(raw);
        return static_cast<float>(steps) * step;
    }

private:
    const uint8_t* next_;
};

constexpr size_t HEADER_SIZE = 2 + 1 + 1 + 1 + 4 + 4;
constexpr size_t COMMAND_SIZE = HEADER_SIZE + 1 + 2 + 2 + 2;
constexpr size_t STATUS_SIZE = HEADER_SIZE + 1 + 1 + 2 + 2 + 4 + 4 + 2 + 2 + 4 + 2 + 2;
static_assert(STATUS_SIZE <= LONGEST, "make LONGEST bigger");

inline Writer begin(Packet& packet, Kind kind, const Header& header) {
    Writer out(packet);
    out.put(MARK, 2);
    out.put(VERSION, 1);
    out.put(static_cast<uint32_t>(kind), 1);
    out.put(static_cast<uint32_t>(header.robot), 1);
    out.put(header.session, 4);
    out.put(header.counter, 4);
    return out;
}

// Checks everything about a message except what it says.
inline bool open(const uint8_t* bytes, size_t size, Kind kind, size_t right_size, Header& header) {
    if (size != right_size) return false;
    Reader end(bytes + size - 2);
    if (end.take(2) != check_value(bytes, size - 2)) return false;
    Reader in(bytes);
    if (in.take(2) != MARK || in.take(1) != VERSION || in.take(1) != static_cast<uint32_t>(kind)) return false;
    const uint32_t robot = in.take(1);
    if (robot < 1 || robot > ROBOTS) return false;
    header.robot = static_cast<Robot>(robot);
    header.session = in.take(4);
    header.counter = in.take(4);
    return true;
}

}  // namespace detail

inline Packet pack(const Header& header, const Command& command) {
    Packet packet;
    detail::Writer out = detail::begin(packet, detail::Kind::Command, header);
    out.put(static_cast<uint32_t>(command.mode), 1);
    out.put(command.right, 0.001f, 2);
    out.put(command.forward, 0.001f, 2);
    out.put(detail::check_value(packet.bytes, packet.size), 2);
    return packet;
}

inline Packet pack(const Header& header, const Status& status) {
    Packet packet;
    detail::Writer out = detail::begin(packet, detail::Kind::Status, header);
    out.put(static_cast<uint32_t>(status.state), 1);
    out.put(status.is_measured ? 1u : 0u, 1);
    out.put(status.lean_x, 0.01f, 2);
    out.put(status.lean_y, 0.01f, 2);
    out.put(status.x, 0.001f, 4);
    out.put(status.y, 0.001f, 4);
    out.put(status.battery, 0.001f, 2);
    out.put(status.missed, 2);
    out.put(status.answers, 4);
    out.put(status.held_ms, 2);
    out.put(detail::check_value(packet.bytes, packet.size), 2);
    return packet;
}

// Both return false, and change nothing that matters, when the message is damaged or not ours.
inline bool unpack(const uint8_t* bytes, size_t size, Header& header, Command& command) {
    if (!detail::open(bytes, size, detail::Kind::Command, detail::COMMAND_SIZE, header)) return false;
    detail::Reader in(bytes + detail::HEADER_SIZE);
    const uint32_t mode = in.take(1);
    if (mode > static_cast<uint32_t>(Mode::Drive)) return false;
    command = Command{};
    command.mode = static_cast<Mode>(mode);
    const float right = in.take(0.001f, 2), forward = in.take(0.001f, 2);
    if (command.mode == Mode::Drive) {
        // The longest push is 1 in any direction.
        const float length = std::sqrt(right * right + forward * forward);
        const float scale = length > 1.0f ? 1.0f / length : 1.0f;
        command.right = right * scale;
        command.forward = forward * scale;
    }
    return true;
}

inline bool unpack(const uint8_t* bytes, size_t size, Header& header, Status& status) {
    if (!detail::open(bytes, size, detail::Kind::Status, detail::STATUS_SIZE, header)) return false;
    detail::Reader in(bytes + detail::HEADER_SIZE);
    const uint32_t state = in.take(1);
    if (state > static_cast<uint32_t>(State::Fault)) return false;
    status.state = static_cast<State>(state);
    status.is_measured = in.take(1) != 0;
    status.lean_x = in.take(0.01f, 2);
    status.lean_y = in.take(0.01f, 2);
    status.x = in.take(0.001f, 4);
    status.y = in.take(0.001f, 4);
    status.battery = in.take(0.001f, 2);
    status.missed = static_cast<uint16_t>(in.take(2));
    status.answers = in.take(4);
    status.held_ms = static_cast<uint16_t>(in.take(2));
    return true;
}

// What a robot does with the commands it hears. Call hear() for every message and now() in every
// control step. Times are in ms and may wrap round.
class Obedience {
public:
    explicit Obedience(Robot robot) : robot_(robot) {}

    // Returns whether the message was accepted.
    bool hear(const uint8_t* bytes, size_t size, uint32_t now_ms) {
        Header header;
        Command command;
        if (!unpack(bytes, size, header, command) || header.robot != robot_) return false;
        const bool is_first = !has_heard_;
        if (!is_first && header.session == session_) {
            const int32_t ahead = static_cast<int32_t>(header.counter - counter_);
            if (ahead <= 0) return false;  // old, or heard before
            missed_ = static_cast<uint16_t>(missed_ + (ahead - 1));
        } else if (is_linked(now_ms)) {
            return false;  // a second transmitter. The first one keeps the robot until it goes quiet
        }
        has_heard_ = true;
        session_ = header.session;
        counter_ = header.counter;
        heard_ms_ = now_ms;
        command_ = command;
        // A robot that was just switched on must hear Off once. Otherwise it would jump up by itself
        // when the dashboard was already driving.
        if (command.mode == Mode::Off) is_released_ = true;
        return true;
    }

    bool is_linked(uint32_t now_ms) const { return has_heard_ && now_ms - heard_ms_ < LOST_MS; }

    // What to do in this control step. When the signal is lost the robot stands: its motors must keep
    // working, or it would fall.
    Command now(uint32_t now_ms) const {
        if (!is_released_) return {};
        if (command_.mode == Mode::Drive && !is_linked(now_ms)) return {Mode::Stand, 0, 0};
        return command_;
    }

    State state(uint32_t now_ms) const {
        if (!is_released_) return State::WaitingForOff;
        switch (now(now_ms).mode) {
            case Mode::Stand: return State::Standing;
            case Mode::Drive: return State::Driving;
            default: return State::Off;
        }
    }

    // The part of a status that tells about the link.
    void report(Status& status, uint32_t now_ms) const {
        const uint32_t held = now_ms - heard_ms_;
        status.state = state(now_ms);
        status.missed = missed_;
        status.answers = has_heard_ ? counter_ : 0;
        status.held_ms = static_cast<uint16_t>(held > 65535 ? 65535 : held);
    }

private:
    Robot robot_;
    bool has_heard_ = false, is_released_ = false;
    uint32_t session_ = 0, counter_ = 0, heard_ms_ = 0;
    uint16_t missed_ = 0;
    Command command_;
};

}  // namespace radio_link
