// The receiver in a robot. For now it is only the link: it hears commands, obeys the safety rules
// and answers. It does not balance and it never turns a motor. drive() marks where that will go.
#include <Arduino.h>
#include <esp_random.h>

#include "config.hpp"
#include "link.hpp"
#include "radio.hpp"

using namespace radio_link;

namespace {

constexpr Robot ME = Robot::ROBOT;  // from platformio.ini

constexpr int LED = 2;
// The inputs of the motor drivers, provisional until the wiring is planned. Low on every one means
// that no motor turns. A driver should also have its own resistors to ground, because these pins
// float until this program starts.
constexpr int MOTOR_PINS[] = {25, 26, 27, 33};

Obedience obedience(ME);
uint32_t session = 0, counter = 0;
uint32_t answered_ms = 0, printed_ms = 0;
bool is_paired = false;

void motors_off() {
    for (const int pin : MOTOR_PINS) digitalWrite(pin, LOW);
}

// One control step. The balance controller will be called here, 250 times a second:
//   Off    motors off
//   Stand  balance on the spot
//   Drive  balance, and move the target by right and forward times the top speed
void drive(const Command& command) {
    (void)command;
    motors_off();
}

void listen() {
    radio::Message message;
    while (radio::receive(message)) {
        if (memcmp(message.from, boards::TRANSMITTER, 6) != 0) continue;
        obedience.hear(message.bytes, message.size, message.at_ms);
    }
}

void answer(uint32_t now) {
    if (!is_paired || now - answered_ms < STATUS_MS) return;
    answered_ms = now;
    Status status;  // is_measured stays false: there are no sensors yet
    obedience.report(status, now);
    const Packet packet = pack({ME, session, ++counter}, status);
    radio::send(boards::TRANSMITTER, packet.bytes, packet.size);
}

// Slow blinking: no signal. On: linked. Fast blinking: the motors would be working.
void show(uint32_t now) {
    const State state = obedience.state(now);
    const bool is_working = state == State::Standing || state == State::Driving;
    const bool is_on = is_working ? now / 100 % 2 == 0 : obedience.is_linked(now) || now / 1000 % 2 == 0;
    digitalWrite(LED, is_on ? HIGH : LOW);
}

void print(uint32_t now) {
    if (now - printed_ms < 200) return;
    printed_ms = now;
    static const char* const NAMES[] = {"waiting for off", "off", "standing", "driving", "fault"};
    const Command command = obedience.now(now);
    Serial.printf("%-7s %-15s right %+.2f forward %+.2f\n", obedience.is_linked(now) ? "linked" : "alone",
                  NAMES[static_cast<int>(obedience.state(now))], command.right, command.forward);
}

}  // namespace

void setup() {
    // First of all, before anything can go wrong.
    for (const int pin : MOTOR_PINS) {
        digitalWrite(pin, LOW);
        pinMode(pin, OUTPUT);
    }
    motors_off();
    pinMode(LED, OUTPUT);
    Serial.begin(115200);
    if (!radio::begin(boards::CHANNEL)) {
        Serial.println("the radio did not start");
        delay(2000);
        ESP.restart();
    }
    session = esp_random();
    uint8_t a[6];
    radio::own_address(a);
    Serial.printf("robot %d %02X:%02X:%02X:%02X:%02X:%02X\n", static_cast<int>(ME), a[0], a[1], a[2], a[3], a[4], a[5]);
    is_paired = radio::add_peer(boards::TRANSMITTER, boards::KEY);
    if (!is_paired) Serial.println("the transmitter has no address in boards.hpp");
}

void loop() {
    listen();
    const uint32_t now = radio::now_ms();
    drive(obedience.now(now));
    answer(now);
    show(now);
    print(now);
    delay(1);
}
