// The board on the laptop's USB cable. It turns lines of text into commands for the robots, and
// their answers into lines of text. README.md lists all of them.
#include <Arduino.h>
#include <esp_random.h>

#include "config.hpp"
#include "desk.hpp"
#include "radio.hpp"

using namespace radio_link;

namespace {

constexpr int LED = 2;

struct Peer {
    Robot robot;
    const uint8_t* address;
    bool is_known;
    bool is_linked;
    uint32_t heard_ms, session, counter;
};
Peer peers[ROBOTS] = {
    {Robot::TwoWheel, boards::TWO_WHEEL, false, false, 0, 0, 0},
    {Robot::Ballbot, boards::BALLBOT, false, false, 0, 0, 0},
};

Desk desk;
uint32_t session = 0;
uint32_t sent_ms = 0;
char line[64];
size_t length = 0;
bool is_too_long = false;

const char* name_of(State state) {
    switch (state) {
        case State::WaitingForOff: return "waiting";
        case State::Off: return "off";
        case State::Standing: return "standing";
        case State::Driving: return "driving";
        default: return "fault";
    }
}

void print_address() {
    uint8_t a[6];
    radio::own_address(a);
    Serial.printf("transmitter %02X:%02X:%02X:%02X:%02X:%02X\n", a[0], a[1], a[2], a[3], a[4], a[5]);
}

void read_laptop() {
    while (Serial.available()) {
        const char c = static_cast<char>(Serial.read());
        if (c != '\n') {
            if (length < sizeof line - 1) line[length++] = c;
            else is_too_long = true;
            continue;
        }
        line[length] = '\0';
        const bool is_empty = length == 0 || (length == 1 && line[0] == '\r');
        const Reply reply = is_too_long ? Reply::NotUnderstood : desk.read(line, radio::now_ms());
        length = 0;
        is_too_long = false;
        if (is_empty) continue;
        if (reply == Reply::WhoAmI) print_address();
        if (reply == Reply::NotUnderstood) Serial.println("error not understood");
    }
}

void send_commands(uint32_t now) {
    if (now - sent_ms < COMMAND_MS) return;
    sent_ms = now;
    for (Peer& peer : peers) {
        Channel& channel = desk.channel(peer.robot);
        if (!peer.is_known || !channel.is_used()) continue;
        const Packet packet = channel.next(peer.robot, session, now);
        radio::send(peer.address, packet.bytes, packet.size);
    }
}

// status <robot> <state> <lean x> <lean y> <x> <y> <battery> <round trip in ms> <missed commands>
// A dash stands for a number that is not known.
void print_status(const Peer& peer, const Status& status, uint32_t now) {
    Serial.printf("status %d %s ", static_cast<int>(peer.robot), name_of(status.state));
    if (status.is_measured) {
        Serial.printf("%.2f %.2f %.3f %.3f %.2f ", status.lean_x, status.lean_y, status.x, status.y, status.battery);
    } else {
        Serial.print("- - - - - ");
    }
    const int trip = desk.channel(peer.robot).round_trip(status, now);
    if (trip < 0) Serial.print("-");
    else Serial.print(trip);
    Serial.printf(" %u\n", status.missed);
}

void read_robots() {
    radio::Message message;
    while (radio::receive(message)) {
        for (Peer& peer : peers) {
            if (!peer.is_known || memcmp(message.from, peer.address, 6) != 0) continue;
            Header header;
            Status status;
            if (!unpack(message.bytes, message.size, header, status) || header.robot != peer.robot) continue;
            const bool is_old = header.session == peer.session && static_cast<int32_t>(header.counter - peer.counter) <= 0;
            if (peer.is_linked && is_old) continue;
            peer.session = header.session;
            peer.counter = header.counter;
            peer.heard_ms = message.at_ms;
            if (!peer.is_linked) Serial.printf("link %d up\n", static_cast<int>(peer.robot));
            peer.is_linked = true;
            print_status(peer, status, message.at_ms);
        }
    }
}

void watch_links(uint32_t now) {
    bool is_any = false;
    for (Peer& peer : peers) {
        if (peer.is_linked && now - peer.heard_ms >= LOST_MS) {
            peer.is_linked = false;
            Serial.printf("link %d down\n", static_cast<int>(peer.robot));
        }
        is_any = is_any || peer.is_linked;
    }
    digitalWrite(LED, is_any ? HIGH : LOW);
}

}  // namespace

void setup() {
    pinMode(LED, OUTPUT);
    Serial.begin(115200);
    if (!radio::begin(boards::CHANNEL)) {
        Serial.println("error the radio did not start");
        delay(2000);
        ESP.restart();
    }
    session = esp_random();  // truly random once the radio runs
    print_address();
    for (Peer& peer : peers) {
        peer.is_known = radio::add_peer(peer.address, boards::KEY);
        if (!peer.is_known) Serial.printf("error robot %d has no address in boards.hpp\n", static_cast<int>(peer.robot));
    }
    Serial.println("ready");
}

void loop() {
    read_laptop();
    read_robots();
    const uint32_t now = radio::now_ms();
    send_commands(now);
    watch_links(now);
    delay(1);
}
