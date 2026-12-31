// ESP-NOW in four functions. Uses only ESP-IDF calls, so it also builds without Arduino.
#pragma once

#include <cstddef>
#include <cstdint>

namespace radio {

constexpr size_t LONGEST = 64;  // bytes. Longer messages are dropped

struct Message {
    uint8_t from[6];
    uint8_t bytes[LONGEST];
    size_t size;
    uint32_t at_ms;  // when it arrived
};

uint32_t now_ms();

// Starts the radio on this channel (1 to 13). Returns false when that fails.
bool begin(uint8_t channel);
void own_address(uint8_t address[6]);

// Allows sending to this board. A key of 16 numbers encrypts what the two boards say to each other;
// both need the same key. A null pointer, or all zeros, means no encryption.
bool add_peer(const uint8_t address[6], const uint8_t* key);

// Returns false when the message could not be queued. True does not mean that it arrived.
bool send(const uint8_t address[6], const uint8_t* bytes, size_t size);

// Takes the oldest message that has arrived. Returns false when there is none.
bool receive(Message& message);

}  // namespace radio
