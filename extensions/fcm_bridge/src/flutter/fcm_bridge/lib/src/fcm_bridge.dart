import "dart:async";
import "dart:convert";

import "package:firebase_core/firebase_core.dart";
import "package:firebase_messaging/firebase_messaging.dart";
import "package:flet/flet.dart";
import "package:flutter/widgets.dart";

class FcmBridgeControl extends StatefulWidget {
  final Control control;

  const FcmBridgeControl({super.key, required this.control});

  @override
  State<FcmBridgeControl> createState() => _FcmBridgeControlState();
}

class _FcmBridgeControlState extends State<FcmBridgeControl> {
  FirebaseMessaging? _messaging;
  StreamSubscription<RemoteMessage>? _messageSubscription;
  bool _busy = false;
  bool _unsupported = false;
  String? _initializationError;

  Control get control => widget.control;

  @override
  void initState() {
    super.initState();
    unawaited(_initialize());
  }

  @override
  void didUpdateWidget(covariant FcmBridgeControl oldWidget) {
    super.didUpdateWidget(oldWidget);
    final oldControl = oldWidget.control;
    final restoreRequest = control.getString("restore_request", "")!;
    if (restoreRequest.isNotEmpty &&
        restoreRequest != oldControl.getString("restore_request", "")) {
      unawaited(_restoreToken());
    }
    final removeRequest = control.getString("remove_request", "")!;
    if (removeRequest.isNotEmpty &&
        removeRequest != oldControl.getString("remove_request", "")) {
      unawaited(_removeToken());
    }
  }

  @override
  void dispose() {
    _messageSubscription?.cancel();
    super.dispose();
  }

  Map<String, dynamic> _config() {
    final value = control.getString("firebase_config", "")!;
    final decoded = jsonDecode(value);
    if (decoded is! Map<String, dynamic>) {
      throw const FormatException("Firebase configuration is invalid.");
    }
    return decoded;
  }

  Future<void> _initialize() async {
    try {
      final config = _config();
      final messaging = await _FcmService.initialize(config);
      if (messaging == null) {
        _unsupported = true;
        return;
      }

      _messaging = messaging;
      _unsupported = false;
      _initializationError = null;
      if (control.getString("mode", "button") == "listener") {
        _messageSubscription ??= FirebaseMessaging.onMessage.listen(
          _handleMessage,
          onError: (_) =>
              _emitError("messaging", "Falha ao receber uma notificação."),
        );
        if (control.getString("restore_request", "")!.isNotEmpty) {
          await _restoreToken();
        }
      }
      if (mounted) {
        setState(() {});
      }
    } on FirebaseException {
      _initializationError = "firebase";
      if (control.getString("mode", "button") == "listener" &&
          control.getString("restore_request", "")!.isNotEmpty) {
        _emitError(
          "initialization",
          "Não foi possível iniciar o Firebase Messaging.",
        );
      }
      if (mounted) {
        setState(() {});
      }
    } on FormatException {
      _initializationError = "configuration";
      if (control.getString("mode", "button") == "listener" &&
          control.getString("restore_request", "")!.isNotEmpty) {
        _emitError(
          "initialization",
          "Não foi possível iniciar o Firebase Messaging.",
        );
      }
      if (mounted) {
        setState(() {});
      }
    }
  }

  void _handleMessage(RemoteMessage message) {
    final data = <String, dynamic>{
      "title": message.data["title"] ?? message.notification?.title,
      "body": message.data["body"] ?? message.notification?.body,
    };
    control.triggerEvent("message", jsonEncode(data));
  }

  String _serviceWorkerPath() {
    final encodedConfig = Uri.encodeQueryComponent(jsonEncode(_config()));
    return "/fcm/firebase_messaging_sw.js?firebaseConfig=$encodedConfig";
  }

  Future<void> _restoreToken() async {
    final messaging = _messaging;
    if (messaging == null) {
      if (_initializationError != null) {
        _emitError("restore", "Não foi possível restaurar as notificações.");
      }
      return;
    }
    try {
      final settings = await messaging.getNotificationSettings();
      if (settings.authorizationStatus != AuthorizationStatus.authorized &&
          settings.authorizationStatus != AuthorizationStatus.provisional) {
        return;
      }
      final token = await messaging.getToken(
        vapidKey: control.getString("vapid_key", "")!,
        serviceWorkerScriptPath: _serviceWorkerPath(),
      );
      if (token != null && token.isNotEmpty) {
        control.triggerEvent(
          "restore_token",
          jsonEncode({"state": "granted", "token": token}),
        );
      }
    } on FirebaseException {
      _emitError("restore", "Não foi possível restaurar as notificações.");
    }
  }

  Future<void> _removeToken() async {
    final messaging = _messaging;
    if (messaging == null) {
      return;
    }
    try {
      await messaging.deleteToken();
    } on FirebaseException {
      _emitError("remove", "Não foi possível remover o token deste navegador.");
    }
  }

  void _onTap() {
    if (_busy) {
      return;
    }
    if (control.getBool("enabled", false)!) {
      control.triggerEvent("disable");
      return;
    }

    final messaging = _messaging;
    if (messaging == null) {
      if (_unsupported) {
        _emitError("unsupported", "Este navegador não oferece suporte a push.");
        return;
      }
      _emitError(
        "initialization",
        _initializationError == null
            ? "Aguarde a inicialização das notificações e tente novamente."
            : "Não foi possível iniciar o Firebase Messaging.",
      );
      return;
    }

    setState(() => _busy = true);
    final permissionRequest = messaging.requestPermission();
    unawaited(_finishEnable(permissionRequest, messaging));
  }

  Future<void> _finishEnable(
    Future<NotificationSettings> permissionRequest,
    FirebaseMessaging messaging,
  ) async {
    try {
      final settings = await permissionRequest;
      if (settings.authorizationStatus != AuthorizationStatus.authorized &&
          settings.authorizationStatus != AuthorizationStatus.provisional) {
        control.triggerEvent(
          "token",
          jsonEncode({
            "state": settings.authorizationStatus == AuthorizationStatus.denied
                ? "denied"
                : "unavailable",
            "token": "",
          }),
        );
        return;
      }
      final token = await messaging.getToken(
        vapidKey: control.getString("vapid_key", "")!,
        serviceWorkerScriptPath: _serviceWorkerPath(),
      );
      control.triggerEvent(
        "token",
        jsonEncode({
          "state": token == null || token.isEmpty ? "unavailable" : "granted",
          "token": token ?? "",
        }),
      );
    } on FirebaseException {
      _emitError("permission", "Não foi possível ativar as notificações.");
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  void _emitError(String code, String message) {
    control.triggerEvent(
      "error",
      jsonEncode({"code": code, "message": message}),
    );
  }

  @override
  Widget build(BuildContext context) {
    final child = control.getString("mode", "button") == "listener"
        ? const SizedBox.shrink()
        : GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: _busy ? null : _onTap,
            child: Container(
              height: 48,
              padding: const EdgeInsets.symmetric(horizontal: 14),
              alignment: Alignment.centerLeft,
              child: Text(
                _busy
                    ? "Aguarde..."
                    : control.getBool("enabled", false)!
                    ? "Desativar notificações"
                    : "Ativar notificações",
                style: const TextStyle(color: Color(0xFF302720), fontSize: 14),
              ),
            ),
          );
    return LayoutControl(control: control, child: child);
  }
}

class _FcmService {
  static Future<FirebaseMessaging?>? _initialization;

  static Future<FirebaseMessaging?> initialize(
    Map<String, dynamic> config,
  ) async {
    _initialization ??= _initialize(config);
    return _initialization!;
  }

  static Future<FirebaseMessaging?> _initialize(
    Map<String, dynamic> config,
  ) async {
    for (final key in ["apiKey", "appId", "messagingSenderId", "projectId"]) {
      final value = config[key];
      if (value is! String || value.isEmpty) {
        throw FormatException("Missing Firebase configuration field: $key");
      }
    }
    final options = FirebaseOptions(
      apiKey: config["apiKey"] as String? ?? "",
      authDomain: config["authDomain"] as String?,
      appId: config["appId"] as String? ?? "",
      messagingSenderId: config["messagingSenderId"] as String? ?? "",
      projectId: config["projectId"] as String? ?? "",
      storageBucket: config["storageBucket"] as String?,
      measurementId: config["measurementId"] as String?,
    );
    if (!Firebase.apps.any((app) => app.name == "[DEFAULT]")) {
      await Firebase.initializeApp(options: options);
    }
    final messaging = FirebaseMessaging.instance;
    return await messaging.isSupported() ? messaging : null;
  }
}
