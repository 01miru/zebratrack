<?php
/**
 * Plugin Name: ZebraTrack AI Bots
 * Description: Ładuje skrypt ZebraTrack i zgłasza do ZebraTrack wizyty botów AI (GPTBot, ChatGPT-User, ClaudeBot, PerplexityBot…), które nie uruchamiają JavaScriptu.
 * Version: 1.2.0
 * Requires PHP: 7.4
 * Requires at least: 5.6
 * License: GPL-2.0-or-later
 */

if (!defined('ABSPATH')) {
    exit;
}

const ZT_AI_BOTS_OPTION = 'zt_ai_bots_settings';

/*
 * Szybki prefiltr User-Agent. Ostateczną klasyfikację (nazwa, operator, cel) robi backend
 * (apps/tracking/validation.py: AI_BOTS), a nieznane UA odrzuca. Trzymaj obie listy w zgodzie.
 */
const ZT_AI_BOTS_PATTERN = '/GPTBot|OAI-SearchBot|ChatGPT-User|ClaudeBot|Claude-SearchBot|Claude-User|anthropic-ai|PerplexityBot|Perplexity-User|Google-CloudVertexBot|meta-externalagent|meta-externalfetcher|Bytespider|CCBot|Amazonbot|Applebot|DuckAssistBot|MistralAI-User|cohere-ai|cohere-training-data-crawler|YouBot|PhindBot|AI2Bot|Diffbot|Timpibot/i';

/**
 * Domyślne ustawienia z config.php, który panel ZebraTrack dołącza do pobieranego ZIP-a.
 */
function zt_ai_bots_bundled_settings(): array
{
    static $bundled = null;
    if ($bundled === null) {
        $file = __DIR__ . '/config.php';
        $loaded = is_readable($file) ? include $file : [];
        $bundled = is_array($loaded) ? $loaded : [];
    }
    return $bundled;
}

/**
 * Ustawienia wtyczki. Kolejność: stałe w wp-config.php (ZT_AI_BOTS_ENDPOINT, ZT_AI_BOTS_PROJECT_ID,
 * ZT_AI_BOTS_KEY, ZT_AI_BOTS_SCRIPT_URL; pusty ZT_AI_BOTS_SCRIPT_URL wyłącza ładowanie skryptu), potem wartości zapisane w panelu, na końcu config.php z ZIP-a pobranego z ZebraTrack.
 */
function zt_ai_bots_settings(): array
{
    $saved = get_option(ZT_AI_BOTS_OPTION, []);
    $saved = is_array($saved) ? $saved : [];
    $bundled = zt_ai_bots_bundled_settings();
    $constants = [
        'endpoint' => 'ZT_AI_BOTS_ENDPOINT',
        'project_id' => 'ZT_AI_BOTS_PROJECT_ID',
        'ingest_key' => 'ZT_AI_BOTS_KEY',
        'script_url' => 'ZT_AI_BOTS_SCRIPT_URL',
    ];
    $settings = [];
    foreach ($constants as $name => $constant) {
        if (defined($constant)) {
            $settings[$name] = (string) constant($constant);
        } elseif (!empty($saved[$name])) {
            $settings[$name] = (string) $saved[$name];
        } else {
            $settings[$name] = (string) ($bundled[$name] ?? '');
        }
    }
    return $settings;
}

/** Czy bieżące żądanie należy zgłosić. */
function zt_ai_bots_should_report(string $user_agent): bool
{
    if ($user_agent === '' || !preg_match(ZT_AI_BOTS_PATTERN, $user_agent)) {
        return false;
    }
    if (is_admin() || wp_doing_ajax() || wp_doing_cron() || (defined('REST_REQUEST') && REST_REQUEST)) {
        return false;
    }
    return !(defined('WP_CLI') && WP_CLI);
}

/** Origin witryny (protokół://host[:port]) w postaci, jakiej oczekuje backend. */
function zt_ai_bots_site_origin(): string
{
    $parts = wp_parse_url(home_url());
    if (empty($parts['scheme']) || empty($parts['host'])) {
        return '';
    }
    $scheme = strtolower($parts['scheme']);
    $origin = $scheme . '://' . strtolower($parts['host']);
    $port = $parts['port'] ?? null;
    if ($port && !(($scheme === 'https' && $port === 443) || ($scheme === 'http' && $port === 80))) {
        $origin .= ':' . $port;
    }
    return $origin;
}

/** Wysyła zgłoszenie po zakończeniu obsługi żądania (hook shutdown). */
function zt_ai_bots_report(): void
{
    $user_agent = isset($_SERVER['HTTP_USER_AGENT']) ? (string) $_SERVER['HTTP_USER_AGENT'] : '';
    if (!zt_ai_bots_should_report($user_agent)) {
        return;
    }
    $settings = zt_ai_bots_settings();
    $origin = zt_ai_bots_site_origin();
    if ($settings['endpoint'] === '' || $settings['project_id'] === '' || $settings['ingest_key'] === '' || $origin === '') {
        return;
    }

    $status = http_response_code();
    $path = isset($_SERVER['REQUEST_URI']) ? (string) $_SERVER['REQUEST_URI'] : '/';
    $ip = isset($_SERVER['REMOTE_ADDR']) ? (string) $_SERVER['REMOTE_ADDR'] : '';
    $body = [
        'project_id' => $settings['project_id'],
        'ingest_key' => $settings['ingest_key'],
        'url' => $origin . '/' . ltrim($path, '/'),
        // Pseudonimowa sesja dnia: surowe IP nie opuszcza serwera.
        'session_id' => substr(hash('sha256', $ip . '|' . $user_agent . '|' . gmdate('Y-m-d') . '|' . wp_salt('auth')), 0, 32),
        'user_agent' => substr($user_agent, 0, 1024),
        'status_code' => (string) ($status ?: 200),
    ];

    // Odpowiedź trafia do bota przed wysyłką zgłoszenia, więc można poczekać na backend.
    $finished = false;
    if (function_exists('fastcgi_finish_request')) {
        $finished = fastcgi_finish_request();
    } elseif (function_exists('litespeed_finish_request')) {
        $finished = litespeed_finish_request();
    }

    wp_remote_post($settings['endpoint'], [
        'headers' => ['Origin' => $origin],
        'body' => $body,
        'timeout' => $finished ? 3 : 1,
        'blocking' => $finished,
        'redirection' => 0,
    ]);
}
add_action('shutdown', 'zt_ai_bots_report', 0);

/* ── Skrypt JS ── */

/*
 * Stub API trackera (kolejka window._ztq do czasu załadowania skryptu). Trzymaj w zgodzie z SCRIPT_STUB
 * w apps/tracking/helpers.py.
 */
const ZT_AI_BOTS_SCRIPT_STUB = 'window._ztq=window._ztq||[];["Consent","Purchase","AddToCart"].forEach(function(n){var f="zebraTrack"+n;window[f]=window[f]||function(o){window._ztq.push([n.toLowerCase(),o])};});';

/** Wstawia w <head> stub API i tag skryptu zebratrack.js projektu. */
function zt_ai_bots_print_script(): void
{
    if (is_admin() || is_feed() || is_customize_preview()) {
        return;
    }
    $url = zt_ai_bots_settings()['script_url'];
    if ($url === '') {
        return;
    }
    echo '<script>' . ZT_AI_BOTS_SCRIPT_STUB . '</script>' . "\n";
    echo '<script async src="' . esc_url($url) . '"></script>' . "\n";
}
add_action('wp_head', 'zt_ai_bots_print_script', 1);

/* ── Panel ustawień ── */

function zt_ai_bots_sanitize($input): array
{
    $input = is_array($input) ? $input : [];
    $endpoint = esc_url_raw(trim((string) ($input['endpoint'] ?? '')), ['https']);
    $project_id = preg_replace('/\D/', '', (string) ($input['project_id'] ?? ''));
    $key = preg_replace('/[^A-Za-z0-9_-]/', '', (string) ($input['ingest_key'] ?? ''));
    $script_url = esc_url_raw(trim((string) ($input['script_url'] ?? '')), ['https']);
    return ['endpoint' => $endpoint, 'project_id' => $project_id, 'ingest_key' => $key, 'script_url' => $script_url];
}

function zt_ai_bots_admin_init(): void
{
    register_setting('zt_ai_bots', ZT_AI_BOTS_OPTION, ['sanitize_callback' => 'zt_ai_bots_sanitize']);
    add_settings_section('zt_ai_bots_main', '', '__return_false', 'zt_ai_bots');
    $fields = [
        'endpoint' => 'Endpoint (https://…/collect/bot)',
        'project_id' => 'ID projektu',
        'ingest_key' => 'Klucz serwerowy',
        'script_url' => 'Adres skryptu JS (https://…/collect/zebratrack/<klucz>.js)',
    ];
    foreach ($fields as $name => $label) {
        add_settings_field($name, $label, 'zt_ai_bots_field', 'zt_ai_bots', 'zt_ai_bots_main', ['name' => $name]);
    }
}
add_action('admin_init', 'zt_ai_bots_admin_init');

function zt_ai_bots_field(array $args): void
{
    $settings = zt_ai_bots_settings();
    $name = $args['name'];
    $type = $name === 'ingest_key' ? 'password' : 'text';
    printf(
        '<input type="%s" class="regular-text" name="%s[%s]" value="%s" autocomplete="off">',
        esc_attr($type),
        esc_attr(ZT_AI_BOTS_OPTION),
        esc_attr($name),
        esc_attr($settings[$name])
    );
}

function zt_ai_bots_admin_menu(): void
{
    add_options_page('ZebraTrack AI Bots', 'ZebraTrack AI Bots', 'manage_options', 'zt_ai_bots', 'zt_ai_bots_page');
}
add_action('admin_menu', 'zt_ai_bots_admin_menu');

function zt_ai_bots_page(): void
{
    if (!current_user_can('manage_options')) {
        return;
    }
    echo '<div class="wrap"><h1>ZebraTrack AI Bots</h1>';
    if (zt_ai_bots_bundled_settings()) {
        echo '<p>Wtyczka pobrana z panelu ZebraTrack jest już skonfigurowana. Zmieniaj pola tylko, gdy chcesz nadpisać jej ustawienia.</p>';
    } else {
        echo '<p>Wartości skopiujesz ze strony projektu w panelu ZebraTrack (sekcja „Boty AI”).</p>';
    }
    echo '<form method="post" action="options.php">';
    settings_fields('zt_ai_bots');
    do_settings_sections('zt_ai_bots');
    submit_button();
    echo '</form></div>';
}
