<?php
/**
 * ZebraTrack AI Bots — moduł dla PrestaShop od 1.7.6 do 9.x.
 *
 * Ładuje skrypt ZebraTrack i zgłasza do ZebraTrack wizyty botów AI (GPTBot, ChatGPT-User, ClaudeBot,
 * PerplexityBot…), które nie uruchamiają JavaScriptu.
 *
 * @license GPL-2.0-or-later
 */
if (!defined('_PS_VERSION_')) {
    exit;
}

// PrestaShop 1.7.6 ładuje cały plik przed install(), także na PHP 5.6 i 7.0.
// Zachowaj składnię PHP 5.6, aby instalator mógł wyświetlić wymagania modułu.
class Zebratrackaibots extends Module
{
    const CONFIG_KEYS = [
        'endpoint' => 'ZT_AI_BOTS_ENDPOINT',
        'project_id' => 'ZT_AI_BOTS_PROJECT_ID',
        'ingest_key' => 'ZT_AI_BOTS_KEY',
        'script_url' => 'ZT_AI_BOTS_SCRIPT_URL',
    ];

    /*
     * Szybki prefiltr User-Agent. Ostateczną klasyfikację (nazwa, operator, cel) robi backend
     * (apps/tracking/validation.py: AI_BOTS), a nieznane UA odrzuca. Trzymaj listy w zgodzie
     * z wtyczką WordPress.
     */
    const BOTS_PATTERN = '/GPTBot|OAI-SearchBot|ChatGPT-User|ClaudeBot|Claude-SearchBot|Claude-User|anthropic-ai|PerplexityBot|Perplexity-User|Google-CloudVertexBot|meta-externalagent|meta-externalfetcher|Bytespider|CCBot|Amazonbot|Applebot|DuckAssistBot|MistralAI-User|cohere-ai|cohere-training-data-crawler|YouBot|PhindBot|AI2Bot|Diffbot|Timpibot/i';

    /*
     * Stub API trackera (kolejka window._ztq do czasu załadowania skryptu). Trzymaj w zgodzie z SCRIPT_STUB
     * w apps/tracking/helpers.py.
     */
    const SCRIPT_STUB = 'window._ztq=window._ztq||[];["Consent","Purchase","AddToCart"].forEach(function(n){var f="zebraTrack"+n;window[f]=window[f]||function(o){window._ztq.push([n.toLowerCase(),o])};});';

    public function __construct()
    {
        $this->name = 'zebratrackaibots';
        $this->tab = 'analytics_stats';
        $this->version = '1.0.2';
        $this->author = 'ZebraTrack';
        $this->need_instance = 0;
        $this->bootstrap = true;
        $this->ps_versions_compliancy = ['min' => '1.7.6.0', 'max' => '9.99.99'];
        parent::__construct();

        $this->displayName = 'ZebraTrack AI Bots';
        $this->description = 'Ładuje skrypt ZebraTrack i zgłasza wizyty botów AI, które nie uruchamiają JavaScriptu.';
    }

    public function install()
    {
        if (PHP_VERSION_ID < 70100) {
            $this->_errors[] = 'ZebraTrack AI Bots wymaga PHP 7.1 lub nowszego.';

            return false;
        }

        return parent::install()
            && $this->registerHook('displayHeader')
            && $this->registerHook('actionDispatcherBefore');
    }

    public function uninstall()
    {
        foreach (self::CONFIG_KEYS as $key) {
            Configuration::deleteByName($key);
        }

        return parent::uninstall();
    }

    /* ── Ustawienia ── */

    /** Domyślne ustawienia z config.php, który panel ZebraTrack dołącza do pobieranego ZIP-a. */
    private function bundledSettings()
    {
        $file = __DIR__ . '/config.php';
        $loaded = is_readable($file) ? include $file : [];

        return is_array($loaded) ? $loaded : [];
    }

    /**
     * Ustawienia modułu. Kolejność: stałe (ZT_AI_BOTS_ENDPOINT, ZT_AI_BOTS_PROJECT_ID, ZT_AI_BOTS_KEY,
     * ZT_AI_BOTS_SCRIPT_URL; pusty ZT_AI_BOTS_SCRIPT_URL wyłącza ładowanie skryptu), potem wartości
     * zapisane w panelu modułu, na końcu config.php z ZIP-a pobranego z ZebraTrack.
     */
    private function settings()
    {
        $bundled = $this->bundledSettings();
        $settings = [];
        foreach (self::CONFIG_KEYS as $name => $constant) {
            $saved = (string) Configuration::get($constant);
            if (defined($constant)) {
                $settings[$name] = (string) constant($constant);
            } elseif ($saved !== '') {
                $settings[$name] = $saved;
            } else {
                $settings[$name] = isset($bundled[$name]) ? (string) $bundled[$name] : '';
            }
        }

        return $settings;
    }

    private function sanitize($name, $value)
    {
        $value = trim($value);
        switch ($name) {
            case 'endpoint':
            case 'script_url':
                return preg_match('#^https://[^\s<>"\']+$#i', $value) ? $value : '';
            case 'project_id':
                return preg_replace('/\D/', '', $value);
            default:
                return preg_replace('/[^A-Za-z0-9_-]/', '', $value);
        }
    }

    public function getContent()
    {
        $output = '';
        if (Tools::isSubmit('submitZebratrackaibots')) {
            foreach (self::CONFIG_KEYS as $name => $constant) {
                Configuration::updateValue($constant, $this->sanitize($name, (string) Tools::getValue($name)));
            }
            $output .= $this->displayConfirmation('Zapisano ustawienia.');
        }
        $intro = $this->bundledSettings()
            ? 'Moduł pobrany z panelu ZebraTrack jest już skonfigurowany. Zmieniaj pola tylko, gdy chcesz nadpisać jego ustawienia.'
            : 'Wartości skopiujesz ze strony projektu w panelu ZebraTrack.';

        return $output . '<div class="alert alert-info">' . $intro . '</div>' . $this->renderForm();
    }

    private function renderForm()
    {
        $inputs = [
            ['name' => 'endpoint', 'label' => 'Endpoint (https://…/collect/bot)', 'type' => 'text'],
            ['name' => 'project_id', 'label' => 'ID projektu', 'type' => 'text'],
            ['name' => 'ingest_key', 'label' => 'Klucz serwerowy', 'type' => 'password'],
            ['name' => 'script_url', 'label' => 'Adres skryptu JS (https://…/collect/zebratrack/<klucz>.js)', 'type' => 'text'],
        ];
        $helper = new HelperForm();
        $helper->module = $this;
        $helper->submit_action = 'submitZebratrackaibots';
        $helper->currentIndex = $this->context->link->getAdminLink('AdminModules', false)
            . '&configure=' . $this->name . '&tab_module=' . $this->tab . '&module_name=' . $this->name;
        $helper->token = Tools::getAdminTokenLite('AdminModules');
        $helper->fields_value = $this->settings();

        return $helper->generateForm([[
            'form' => [
                'legend' => ['title' => 'Ustawienia ZebraTrack'],
                'input' => $inputs,
                'submit' => ['title' => 'Zapisz'],
            ],
        ]]);
    }

    /* ── Skrypt JS ── */

    /** Wstawia w <head> stub API i tag skryptu zebratrack.js projektu. */
    public function hookDisplayHeader()
    {
        $url = $this->settings()['script_url'];
        if ($url === '') {
            return '';
        }

        return '<script>' . self::SCRIPT_STUB . '</script>' . "\n"
            . '<script async src="' . htmlspecialchars($url, ENT_QUOTES, 'UTF-8') . '"></script>' . "\n";
    }

    /* ── Boty AI ── */

    /** Rejestruje zgłoszenie wizyty bota AI na froncie sklepu (wysyłka po zakończeniu żądania). */
    public function hookActionDispatcherBefore(array $params)
    {
        if (!isset($params['controller_type']) || $params['controller_type'] !== Dispatcher::FC_FRONT) {
            return;
        }
        $userAgent = isset($_SERVER['HTTP_USER_AGENT']) ? (string) $_SERVER['HTTP_USER_AGENT'] : '';
        if ($userAgent === '' || !preg_match(self::BOTS_PATTERN, $userAgent)) {
            return;
        }
        $settings = $this->settings();
        $origin = rtrim((string) Tools::getShopDomainSsl(true), '/');
        if ($settings['endpoint'] === '' || $settings['project_id'] === '' || $settings['ingest_key'] === '' || $origin === '') {
            return;
        }

        $path = isset($_SERVER['REQUEST_URI']) ? (string) $_SERVER['REQUEST_URI'] : '/';
        $ip = isset($_SERVER['REMOTE_ADDR']) ? (string) $_SERVER['REMOTE_ADDR'] : '';
        $body = [
            'project_id' => $settings['project_id'],
            'ingest_key' => $settings['ingest_key'],
            'url' => $origin . '/' . ltrim($path, '/'),
            // Pseudonimowa sesja dnia: surowe IP nie opuszcza serwera.
            'session_id' => substr(hash('sha256', $ip . '|' . $userAgent . '|' . gmdate('Y-m-d') . '|' . _COOKIE_KEY_), 0, 32),
            'user_agent' => substr($userAgent, 0, 1024),
        ];
        register_shutdown_function([$this, 'sendReport'], $settings['endpoint'], $origin, $body);
    }

    /** Wysyła zgłoszenie po zakończeniu obsługi żądania (odpowiedź trafia do bota wcześniej, o ile to możliwe). */
    public function sendReport($endpoint, $origin, array $body)
    {
        $finished = false;
        if (function_exists('fastcgi_finish_request')) {
            $finished = fastcgi_finish_request();
        } elseif (function_exists('litespeed_finish_request')) {
            $finished = litespeed_finish_request();
        }
        $body['status_code'] = (string) (http_response_code() ?: 200);

        $curl = curl_init($endpoint);
        if ($curl === false) {
            return;
        }
        curl_setopt_array($curl, [
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => http_build_query($body),
            CURLOPT_HTTPHEADER => ['Origin: ' . $origin],
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_FOLLOWLOCATION => false,
            CURLOPT_CONNECTTIMEOUT => 1,
            CURLOPT_TIMEOUT => $finished ? 3 : 1,
        ]);
        curl_exec($curl);
        curl_close($curl);
    }
}
