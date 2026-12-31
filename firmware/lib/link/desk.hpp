// The transmitter's side: lines of text from the laptop become commands for the robots.
// Plain C++17, like link.hpp.
#pragma once

#include <cstdlib>
#include <cstring>

#include "link.hpp"

namespace radio_link {

// Splits a line at its spaces. The line is changed.
class Words {
public:
    static constexpr int MOST = 5;

    explicit Words(char* line) {
        for (char* word = std::strtok(line, " \t\r\n"); word; word = std::strtok(nullptr, " \t\r\n")) {
            if (count_ == MOST) {
                count_ = MOST + 1;  // too many: no command is this long
                return;
            }
            words_[count_++] = word;
        }
    }
    int count() const { return count_; }
    bool is(int i, const char* text) const { return i < count_ && std::strcmp(words_[i], text) == 0; }

    bool number(int i, float& value) const {
        if (i >= count_) return false;
        char* end = nullptr;
        value = std::strtof(words_[i], &end);
        return end != words_[i] && *end == '\0' && std::isfinite(value);
    }

private:
    char* words_[MOST] = {};
    int count_ = 0;
};

// What the laptop wants from one robot, and what came back.
class Channel {
public:
    void set(const Command& command, uint32_t now_ms) {
        command_ = command;
        set_ms_ = now_ms;
        is_used_ = true;
    }

    // Nothing is sent before the laptop has said something. A transmitter that restarts in the middle
    // of a drive then stays quiet, and the robot stands, instead of being told to switch off.
    bool is_used() const { return is_used_; }

    // The next message. When the laptop goes quiet the stick counts as let go.
    Packet next(Robot robot, uint32_t session, uint32_t now_ms) {
        Command command = command_;
        if (command.mode == Mode::Drive && now_ms - set_ms_ >= LOST_MS) command = {Mode::Stand, 0, 0};
        counter_++;
        sent_ms_[counter_ % REMEMBERED] = now_ms;
        return pack({robot, session, counter_}, command);
    }

    // How long a command took to get there and its answer to get back, or -1 when that is not known.
    int round_trip(const Status& status, uint32_t now_ms) const {
        const uint32_t ago = counter_ - status.answers;
        if (status.answers == 0 || ago >= REMEMBERED) return -1;
        const int32_t took = static_cast<int32_t>(now_ms - sent_ms_[status.answers % REMEMBERED] - status.held_ms);
        return took < 0 ? 0 : took;
    }

private:
    static constexpr uint32_t REMEMBERED = 32;
    Command command_;
    uint32_t set_ms_ = 0, counter_ = 0;
    uint32_t sent_ms_[REMEMBERED] = {};
    bool is_used_ = false;
};

enum class Reply { Done, WhoAmI, NotUnderstood };

// Every line the laptop may send:
//   drive <robot> <right> <forward>   follow the stick, each number from -1 to 1
//   stand <robot>                     balance on the spot
//   off <robot>                       motors off: it falls
//   off                               the same for every robot
//   who                               tell the transmitter's address
class Desk {
public:
    Reply read(char* line, uint32_t now_ms) {
        const Words words(line);
        if (words.count() == 1 && words.is(0, "who")) return Reply::WhoAmI;
        if (words.count() == 1 && words.is(0, "off")) {
            for (Channel& channel : channels_) channel.set({}, now_ms);
            return Reply::Done;
        }
        float robot = 0;
        if (!words.number(1, robot)) return Reply::NotUnderstood;
        if (robot != 1.0f && robot != 2.0f) return Reply::NotUnderstood;
        Command command;
        if (words.count() == 2 && words.is(0, "stand")) {
            command.mode = Mode::Stand;
        } else if (words.count() == 4 && words.is(0, "drive")) {
            command.mode = Mode::Drive;
            if (!words.number(2, command.right) || !words.number(3, command.forward)) return Reply::NotUnderstood;
            if (std::fabs(command.right) > 1 || std::fabs(command.forward) > 1) return Reply::NotUnderstood;
        } else if (!(words.count() == 2 && words.is(0, "off"))) {
            return Reply::NotUnderstood;
        }
        channel(static_cast<Robot>(static_cast<int>(robot))).set(command, now_ms);
        return Reply::Done;
    }

    Channel& channel(Robot robot) { return channels_[static_cast<int>(robot) - 1]; }

private:
    Channel channels_[ROBOTS];
};

}  // namespace radio_link
