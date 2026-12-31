// The addresses of your boards and the key they share.
// Copy this file to boards.hpp and fill that one in. Git ignores boards.hpp, so the key stays yours.
#pragma once

#include <cstdint>

namespace boards {

// Every program prints its own address when it starts. All zeros means: not known yet.
constexpr uint8_t TRANSMITTER[6] = {0, 0, 0, 0, 0, 0};
constexpr uint8_t TWO_WHEEL[6] = {0, 0, 0, 0, 0, 0};
constexpr uint8_t BALLBOT[6] = {0, 0, 0, 0, 0, 0};

// 16 numbers of your own, the same on every board. README.md shows how to make them.
// All zeros means: do not encrypt.
constexpr uint8_t KEY[16] = {0};

// 1 to 13, the same on every board. If messages get lost, try one that your Wi-Fi does not use.
constexpr uint8_t CHANNEL = 1;

}  // namespace boards
