#include "radio.hpp"

#include <cstring>

#include <esp_event.h>
#include <esp_idf_version.h>
#include <esp_mac.h>
#include <esp_netif.h>
#include <esp_now.h>
#include <esp_timer.h>
#include <esp_wifi.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <nvs_flash.h>

namespace radio {
namespace {

QueueHandle_t arrived = nullptr;

// Runs in the Wi-Fi task, which must not wait: it only copies the message for later.
void keep(const uint8_t* from, const uint8_t* bytes, int size) {
    if (!from || !bytes || size <= 0 || size > static_cast<int>(LONGEST)) return;
    Message message;
    std::memcpy(message.from, from, sizeof message.from);
    std::memcpy(message.bytes, bytes, static_cast<size_t>(size));
    message.size = static_cast<size_t>(size);
    message.at_ms = now_ms();
    xQueueSend(arrived, &message, 0);  // when the queue is full, the program is stuck anyway
}

#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 0, 0)
void on_receive(const esp_now_recv_info_t* info, const uint8_t* bytes, int size) {
    if (info) keep(info->src_addr, bytes, size);
}
#else
void on_receive(const uint8_t* from, const uint8_t* bytes, int size) { keep(from, bytes, size); }
#endif

bool is_all_zero(const uint8_t* bytes, size_t size) {
    for (size_t i = 0; i < size; i++) {
        if (bytes[i]) return false;
    }
    return true;
}

// These two may have been started already.
bool is_fine(esp_err_t result) { return result == ESP_OK || result == ESP_ERR_INVALID_STATE; }

}  // namespace

uint32_t now_ms() { return static_cast<uint32_t>(esp_timer_get_time() / 1000); }

bool begin(uint8_t channel) {
    arrived = xQueueCreate(16, sizeof(Message));
    if (!arrived) return false;
    if (nvs_flash_init() != ESP_OK) {
        // The settings memory is full or from another version. Nothing of ours is in it.
        if (nvs_flash_erase() != ESP_OK || nvs_flash_init() != ESP_OK) return false;
    }
    if (!is_fine(esp_netif_init()) || !is_fine(esp_event_loop_create_default())) return false;
    wifi_init_config_t config = WIFI_INIT_CONFIG_DEFAULT();
    return esp_wifi_init(&config) == ESP_OK
        && esp_wifi_set_storage(WIFI_STORAGE_RAM) == ESP_OK
        && esp_wifi_set_mode(WIFI_MODE_STA) == ESP_OK
        && esp_wifi_start() == ESP_OK
        && esp_wifi_set_ps(WIFI_PS_NONE) == ESP_OK  // saving power would delay messages
        && esp_wifi_set_channel(channel, WIFI_SECOND_CHAN_NONE) == ESP_OK
        && esp_now_init() == ESP_OK
        && esp_now_register_recv_cb(on_receive) == ESP_OK;
}

void own_address(uint8_t address[6]) { esp_read_mac(address, ESP_MAC_WIFI_STA); }

bool add_peer(const uint8_t address[6], const uint8_t* key) {
    if (is_all_zero(address, 6)) return false;
    esp_now_peer_info_t peer = {};
    std::memcpy(peer.peer_addr, address, 6);
    peer.channel = 0;  // the one that the radio is on
    peer.ifidx = WIFI_IF_STA;
    peer.encrypt = key && !is_all_zero(key, ESP_NOW_KEY_LEN);
    if (peer.encrypt) {
        std::memcpy(peer.lmk, key, ESP_NOW_KEY_LEN);
        if (esp_now_set_pmk(key) != ESP_OK) return false;
    }
    return esp_now_add_peer(&peer) == ESP_OK;
}

bool send(const uint8_t address[6], const uint8_t* bytes, size_t size) {
    return esp_now_send(address, bytes, size) == ESP_OK;
}

bool receive(Message& message) { return arrived && xQueueReceive(arrived, &message, 0) == pdTRUE; }

}  // namespace radio
