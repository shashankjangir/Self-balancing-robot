// Tests of the messages and the rules for obeying them. Run by test_link.py.
#include <cstdio>
#include <string>

#include "lib/link/desk.hpp"

using namespace radio_link;

static int failures = 0;
#define CHECK(what) \
    do { \
        if (!(what)) { \
            std::printf("line %d: %s\n", __LINE__, #what); \
            failures++; \
        } \
    } while (0)

static bool near(float a, float b, float by) { return std::fabs(a - b) <= by; }

static bool tell(Obedience& robot, Command command, uint32_t counter, uint32_t now, uint32_t session = 7,
                 Robot to = Robot::Ballbot) {
    const Packet packet = pack({to, session, counter}, command);
    return robot.hear(packet.bytes, packet.size, now);
}

static Reply say(Desk& desk, std::string line, uint32_t now) { return desk.read(&line[0], now); }

static Command sent(Desk& desk, Robot robot, uint32_t now) {
    const Packet packet = desk.channel(robot).next(robot, 7, now);
    Header header;
    Command command;
    CHECK(unpack(packet.bytes, packet.size, header, command));
    return command;
}

static void messages() {
    CHECK(detail::check_value(reinterpret_cast<const uint8_t*>("123456789"), 9) == 0x29B1);  // the published check

    Header header;
    Command command;
    const Packet packet = pack({Robot::Ballbot, 0xDEADBEEF, 42}, Command{Mode::Drive, -0.25f, 0.5f});
    CHECK(packet.size == detail::COMMAND_SIZE);
    CHECK(unpack(packet.bytes, packet.size, header, command));
    CHECK(header.robot == Robot::Ballbot && header.session == 0xDEADBEEF && header.counter == 42);
    CHECK(command.mode == Mode::Drive && near(command.right, -0.25f, 0.001f) && near(command.forward, 0.5f, 0.001f));

    Status status, back;
    status.state = State::Driving;
    status.is_measured = true;
    status.lean_x = -12.34f;
    status.lean_y = 5.0f;
    status.x = -3.217f;
    status.y = 41.5f;
    status.battery = 11.1f;
    status.missed = 9;
    status.answers = 123456789;
    status.held_ms = 17;
    const Packet answer = pack({Robot::TwoWheel, 1, 2}, status);
    CHECK(answer.size == detail::STATUS_SIZE);
    CHECK(unpack(answer.bytes, answer.size, header, back));
    CHECK(back.state == State::Driving && back.is_measured && near(back.lean_x, -12.34f, 0.006f));
    CHECK(near(back.lean_y, 5, 0.006f) && near(back.x, -3.217f, 0.001f) && near(back.y, 41.5f, 0.001f));
    CHECK(near(back.battery, 11.1f, 0.001f) && back.missed == 9 && back.answers == 123456789 && back.held_ms == 17);
    CHECK(!unpack(answer.bytes, answer.size, header, command));  // a status is not a command
    CHECK(!unpack(packet.bytes, packet.size, header, back));

    // One or two flipped bits anywhere are noticed, and so is a missing or an extra byte.
    for (size_t i = 0; i < packet.size * 8; i++) {
        for (size_t j = i; j < packet.size * 8; j++) {
            Packet broken = packet;
            broken.bytes[i / 8] ^= static_cast<uint8_t>(1 << (i % 8));
            if (j != i) broken.bytes[j / 8] ^= static_cast<uint8_t>(1 << (j % 8));
            CHECK(!unpack(broken.bytes, broken.size, header, command));
        }
    }
    CHECK(!unpack(packet.bytes, packet.size - 1, header, command));
    CHECK(!unpack(packet.bytes, packet.size + 1, header, command));
    CHECK(!unpack(packet.bytes, 0, header, command));

    // Numbers that make no sense become 0, and a push is never longer than 1.
    const Packet strange = pack({Robot::Ballbot, 1, 1}, Command{Mode::Drive, NAN, INFINITY});
    CHECK(unpack(strange.bytes, strange.size, header, command) && command.right == 0 && command.forward == 0);
    const Packet corner = pack({Robot::Ballbot, 1, 1}, Command{Mode::Drive, 1, -1});
    CHECK(unpack(corner.bytes, corner.size, header, command));
    CHECK(near(command.right, 0.7071f, 0.002f) && near(command.forward, -0.7071f, 0.002f));
    const Packet still = pack({Robot::Ballbot, 1, 1}, Command{Mode::Stand, 1, 1});
    CHECK(unpack(still.bytes, still.size, header, command) && command.right == 0 && command.forward == 0);
}

static void obeying() {
    const Command off{}, stand{Mode::Stand, 0, 0}, drive{Mode::Drive, 0, 1};

    Obedience robot(Robot::Ballbot);
    CHECK(robot.state(0) == State::WaitingForOff && robot.now(0).mode == Mode::Off);
    // Just switched on while the dashboard is already driving: it stays down until it hears Off.
    CHECK(tell(robot, drive, 1, 100));
    CHECK(robot.now(100).mode == Mode::Off && robot.state(100) == State::WaitingForOff);
    CHECK(tell(robot, off, 2, 120) && robot.state(120) == State::Off);
    CHECK(tell(robot, drive, 3, 140) && robot.now(140).mode == Mode::Drive && robot.now(140).forward == 1);

    // Repeated, older and foreign messages change nothing.
    CHECK(!tell(robot, off, 3, 150));
    CHECK(!tell(robot, off, 2, 150));
    CHECK(!tell(robot, off, 9, 150, 7, Robot::TwoWheel));
    CHECK(!tell(robot, off, 9, 150, 8));  // another transmitter, while the first is still there
    CHECK(robot.now(150).mode == Mode::Drive);

    // A lost signal: it stands, for as long as it takes. It does not fall and it does not drive on.
    CHECK(robot.now(140 + LOST_MS - 1).mode == Mode::Drive);
    CHECK(robot.now(140 + LOST_MS).mode == Mode::Stand && robot.now(140 + LOST_MS).forward == 0);
    CHECK(robot.now(1000000).mode == Mode::Stand && robot.state(1000000) == State::Standing);

    // A restarted transmitter is accepted after the silence, whatever its counter says.
    CHECK(tell(robot, stand, 1, 2000, 99) && robot.now(2000).mode == Mode::Stand);
    CHECK(!tell(robot, off, 4, 2010, 7));  // and the old one no longer is
    CHECK(tell(robot, off, 2, 2020, 99) && robot.now(2020).mode == Mode::Off);
    CHECK(robot.now(9999999).mode == Mode::Off);  // Off stays off when the signal is lost

    // Missed commands are counted, and reported with the latest that arrived.
    CHECK(tell(robot, stand, 6, 2040, 99));
    Status status;
    robot.report(status, 2055);
    CHECK(status.missed == 3 && status.answers == 6 && status.held_ms == 15 && status.state == State::Standing);

    // Clocks and counters may wrap round.
    Obedience late(Robot::Ballbot);
    CHECK(tell(late, off, 0xFFFFFFFE, 0xFFFFFFF0));
    CHECK(tell(late, drive, 0xFFFFFFFF, 0xFFFFFFFA));
    CHECK(tell(late, drive, 0, 10) && late.is_linked(20) && late.now(20).mode == Mode::Drive);
    CHECK(late.now(10 + LOST_MS).mode == Mode::Stand);
}

static void typing() {
    Desk desk;
    CHECK(!desk.channel(Robot::TwoWheel).is_used());
    CHECK(say(desk, "who\r\n", 0) == Reply::WhoAmI);
    for (const char* bad : {"", "   ", "drive", "drive 1", "drive 1 0.5", "drive 3 0 0", "drive 1 x 0", "drive 1 0 nan",
                            "drive 1 0 1.5", "drive 1 0 0 0", "drive 1 0 0 0 0 0 0", "drive 1.5 0 0", "stand", "stand 0",
                            "stand 1 2", "off 1 2", "Off 1", "fly 1", "drive 1 0.5abc 0"}) {
        CHECK(say(desk, bad, 0) == Reply::NotUnderstood);
    }
    CHECK(!desk.channel(Robot::TwoWheel).is_used() && !desk.channel(Robot::Ballbot).is_used());

    CHECK(say(desk, "drive 2 -0.5 0.25\n", 1000) == Reply::Done);
    CHECK(desk.channel(Robot::Ballbot).is_used() && !desk.channel(Robot::TwoWheel).is_used());
    Command command = sent(desk, Robot::Ballbot, 1010);
    CHECK(command.mode == Mode::Drive && near(command.right, -0.5f, 0.001f) && near(command.forward, 0.25f, 0.001f));
    // The laptop hangs: the stick is let go, but the robot is not switched off.
    CHECK(sent(desk, Robot::Ballbot, 1000 + LOST_MS).mode == Mode::Stand);

    CHECK(say(desk, "stand 1", 2000) == Reply::Done && sent(desk, Robot::TwoWheel, 90000).mode == Mode::Stand);
    CHECK(say(desk, "off 1", 2100) == Reply::Done && sent(desk, Robot::TwoWheel, 2100).mode == Mode::Off);
    CHECK(sent(desk, Robot::Ballbot, 2100).mode == Mode::Stand);
    CHECK(say(desk, "off", 2200) == Reply::Done && sent(desk, Robot::Ballbot, 2200).mode == Mode::Off);
}

static void together() {
    // A minute of driving over a bad link: every third message is lost.
    Desk desk;
    Obedience robot(Robot::TwoWheel);
    Channel& channel = desk.channel(Robot::TwoWheel);
    say(desk, "off 1", 0);
    uint32_t now = 0;
    int driving = 0, steps = 0;
    for (int i = 0; i < 3000; i++, now += COMMAND_MS) {
        if (i == 5) say(desk, "stand 1", now);
        if (i > 10) say(desk, "drive 1 0 1", now);
        const Packet packet = channel.next(Robot::TwoWheel, 7, now);
        if (i % 3) CHECK(robot.hear(packet.bytes, packet.size, now + 2));
        if (i > 20) {
            steps++;
            driving += robot.now(now + 2).mode == Mode::Drive;
        }
    }
    CHECK(driving == steps);
    Status status;
    robot.report(status, now);
    CHECK(status.missed >= 998 && status.missed <= 1000);
    // The latest command left at now - 20, arrived 2 ms later and waited 18 ms; the answer takes 3 ms.
    CHECK(status.held_ms == 18 && channel.round_trip(status, now + 3) == 5);
    status.answers = 0;
    CHECK(channel.round_trip(status, now) == -1);
}

int main() {
    messages();
    obeying();
    typing();
    together();
    std::printf(failures ? "%d checks failed\n" : "ok\n", failures);
    return failures != 0;
}
