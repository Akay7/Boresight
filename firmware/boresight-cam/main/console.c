/*
 * Emulator build only: the buttons, operated from the serial console.
 *
 *   press     the trigger goes down, as if its pin were pulled low
 *   release   the trigger comes back up
 *   click     press, hold past the debounce, release
 *             each takes a side button's name instead: `press a`
 *   setup     restart into setup mode: a board's trigger held at boot,
 *             which the console cannot do since it starts after that
 *
 * Each command sets the level the button task reads in place of the pin,
 * so the debouncer, the press/release logic and the send path are the
 * real ones. Only reading the pin is replaced.
 */
#include <stdio.h>
#include <string.h>

#include "boresight_cam.h"
#include "driver/uart.h"
#include "driver/uart_vfs.h"
#include "esp_log.h"
#include "esp_system.h"
#include "freertos/task.h"
#include "sdkconfig.h"

static const char *TAG = "console";

/* Whether `line` is `command`, alone or with a side button's name after it.
 * `button` gets the name, or NULL for the trigger. */
static bool is_command(const char *line, const char *command, const char **button)
{
    size_t length = strlen(command);
    if (strncmp(line, command, length) != 0) {
        return false;
    }
    if (line[length] == '\0') {
        *button = NULL;
        return true;
    }
    *button = line + length + 1;
    return line[length] == ' ';
}

static void set_button(const char *button, bool pressed)
{
    const char *name = button == NULL ? "trigger" : button;
    if (buttons_inject(button, pressed)) {
        ESP_LOGI(TAG, "%s %s", name, pressed ? "pressed" : "released");
    } else {
        ESP_LOGW(TAG, "no side button \"%s\"", name);
    }
}

static void console_task(void *arg)
{
    (void)arg;
    char line[64];
    for (;;) {
        if (fgets(line, sizeof line, stdin) == NULL) {
            clearerr(stdin);
            vTaskDelay(pdMS_TO_TICKS(20));
            continue;
        }
        line[strcspn(line, "\r\n")] = '\0';
        const char *button;
        if (is_command(line, "press", &button)) {
            set_button(button, true);
        } else if (is_command(line, "release", &button)) {
            set_button(button, false);
        } else if (is_command(line, "click", &button)) {
            set_button(button, true);
            vTaskDelay(pdMS_TO_TICKS(CONFIG_BORESIGHT_DEBOUNCE_MS * 5));
            set_button(button, false);
        } else if (strcmp(line, "setup") == 0) {
            if (settings_request_setup() == ESP_OK) {
                ESP_LOGI(TAG, "restarting into setup mode");
                vTaskDelay(pdMS_TO_TICKS(100)); /* let the line out */
                boresight_restart();
            }
            ESP_LOGE(TAG, "could not ask for setup mode");
        } else if (line[0] != '\0') {
            ESP_LOGW(TAG, "unknown command \"%s\": press, release, click (alone, or with a or b) or setup",
                     line);
        }
    }
}

void console_start(void)
{
    /* With the driver installed, reads from stdin block until a line
     * arrives instead of returning whatever partial input is there. */
    uart_driver_install(CONFIG_ESP_CONSOLE_UART_NUM, 256, 0, 0, NULL, 0);
    uart_vfs_dev_use_driver(CONFIG_ESP_CONSOLE_UART_NUM);
    setvbuf(stdin, NULL, _IONBF, 0);
    xTaskCreate(console_task, "console", 3072, NULL, 3, NULL);
    ESP_LOGI(TAG, "console commands: press, release, click (alone, or with a or b), setup");
}
