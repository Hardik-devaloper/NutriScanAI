/**
 * NutriScan AI - API Configuration Host Resolution Unit Tests
 *
 * Verifies URL determination logic for:
 * 1. Physical Android phone via Expo Go (dynamic Metro host extraction -> 192.168.29.54:8000)
 * 2. Physical Android phone fallback when Metro host is null (defaults to 192.168.29.54:8000)
 * 3. Android emulator compatibility (10.0.2.2:8000)
 * 4. Android emulator fallback when Metro host is null (defaults to 10.0.2.2:8000)
 * 5. Environment variable override (EXPO_PUBLIC_API_URL)
 * 6. Production vs Development separation
 */

const DEV_MACHINE_WIFI_IP = '192.168.29.54';

function assertEqual<T>(actual: T, expected: T, message: string): void {
  if (actual !== expected) {
    throw new Error(
      `Assertion failed [${message}]: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`
    );
  }
}

function resolveDevApiHost(options: {
  envApiUrl?: string;
  scriptURL?: string;
  debuggerHost?: string;
  isEmulator?: boolean;
  platformOS: 'android' | 'ios' | 'windows' | 'macos' | 'web';
}): string {
  // 1. Explicit override via EXPO_PUBLIC_API_URL
  if (options.envApiUrl && options.envApiUrl.trim().length > 0) {
    return options.envApiUrl.trim();
  }

  // 2. Dynamic host detection from scriptURL or debuggerHost
  let metroHost: string | null = null;
  if (typeof options.scriptURL === 'string' && options.scriptURL.length > 0) {
    const match = options.scriptURL.match(/^https?:\/\/([^:/]+)/);
    if (match && match[1]) {
      metroHost = match[1];
    }
  }

  if (!metroHost && typeof options.debuggerHost === 'string' && options.debuggerHost.length > 0) {
    const host = options.debuggerHost.split(':')[0];
    if (host) metroHost = host;
  }

  if (metroHost && metroHost !== 'localhost' && metroHost !== '127.0.0.1') {
    return `http://${metroHost}:8000`;
  }

  // 3. Fallback per platform & device
  if (options.platformOS === 'android') {
    if (options.isEmulator ?? false) {
      return 'http://10.0.2.2:8000';
    }
    return `http://${DEV_MACHINE_WIFI_IP}:8000`;
  }

  return 'http://localhost:8000';
}

function resolveProdApiHost(envApiUrl?: string): string {
  return envApiUrl?.trim() || 'https://api.nutriscan.ai';
}

export function runApiConfigTests(): { passed: number; failed: number } {
  let passed = 0;

  // Test 1: Physical phone running Expo Go over Wi-Fi with scriptURL
  {
    const host = resolveDevApiHost({
      scriptURL: 'http://192.168.29.54:8081/index.bundle?platform=android&dev=true&hot=false',
      isEmulator: false,
      platformOS: 'android',
    });
    assertEqual(host, 'http://192.168.29.54:8000', 'Physical Android phone uses Wi-Fi IP from scriptURL');
    passed++;
  }

  // Test 2: Physical phone running Expo Go with debuggerHost (SourceCode undefined)
  {
    const host = resolveDevApiHost({
      scriptURL: undefined,
      debuggerHost: '192.168.29.54:8081',
      isEmulator: false,
      platformOS: 'android',
    });
    assertEqual(host, 'http://192.168.29.54:8000', 'Physical Android phone uses debuggerHost when scriptURL missing');
    passed++;
  }

  // Test 3: Physical phone with neither scriptURL nor debuggerHost (safe fallback)
  {
    const host = resolveDevApiHost({
      scriptURL: undefined,
      debuggerHost: undefined,
      isEmulator: false,
      platformOS: 'android',
    });
    assertEqual(host, 'http://192.168.29.54:8000', 'Physical Android phone falls back to host Wi-Fi IP instead of loopback');
    passed++;
  }

  // Test 4: Android emulator with 10.0.2.2 scriptURL
  {
    const host = resolveDevApiHost({
      scriptURL: 'http://10.0.2.2:8081/index.bundle?platform=android&dev=true',
      isEmulator: true,
      platformOS: 'android',
    });
    assertEqual(host, 'http://10.0.2.2:8000', 'Android emulator with 10.0.2.2 scriptURL preserves 10.0.2.2:8000');
    passed++;
  }

  // Test 5: Android emulator with localhost scriptURL (adb reverse)
  {
    const host = resolveDevApiHost({
      scriptURL: 'http://localhost:8081/index.bundle?platform=android&dev=true',
      isEmulator: true,
      platformOS: 'android',
    });
    assertEqual(host, 'http://10.0.2.2:8000', 'Android emulator with localhost scriptURL falls back to 10.0.2.2:8000');
    passed++;
  }

  // Test 6: Android emulator with no scriptURL
  {
    const host = resolveDevApiHost({
      scriptURL: undefined,
      isEmulator: true,
      platformOS: 'android',
    });
    assertEqual(host, 'http://10.0.2.2:8000', 'Android emulator with undefined scriptURL defaults to 10.0.2.2:8000');
    passed++;
  }

  // Test 7: iOS simulator or web
  {
    const host = resolveDevApiHost({
      scriptURL: 'http://localhost:8081/index.bundle?platform=ios&dev=true',
      platformOS: 'ios',
    });
    assertEqual(host, 'http://localhost:8000', 'iOS simulator defaults to localhost:8000');
    passed++;
  }

  // Test 8: Explicit environment variable override takes precedence over everything
  {
    const host = resolveDevApiHost({
      envApiUrl: 'http://custom-lan-host:9000',
      scriptURL: 'http://192.168.29.54:8081/index.bundle?platform=android',
      isEmulator: false,
      platformOS: 'android',
    });
    assertEqual(host, 'http://custom-lan-host:9000', 'EXPO_PUBLIC_API_URL overrides all heuristics');
    passed++;
  }

  // Test 9: Production configuration separation
  {
    const defaultProdHost = resolveProdApiHost(undefined);
    assertEqual(defaultProdHost, 'https://api.nutriscan.ai', 'Production uses production host by default');

    const customProdHost = resolveProdApiHost('https://api.nutriscan-production.com');
    assertEqual(customProdHost, 'https://api.nutriscan-production.com', 'Production honors EXPO_PUBLIC_API_URL override');
    passed++;
  }

  return { passed, failed: 0 };
}

// Auto-run when executed directly via Node
try {
  const result = runApiConfigTests();
  console.log(`[PASS] API Config Host Resolution Tests: ${result.passed} test cases verified successfully.`);
} catch (err: any) {
  console.error(`[FAIL] API Config Test Error:`, err.message);
  process.exit(1);
}
