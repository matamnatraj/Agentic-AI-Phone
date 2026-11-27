import 'package:flutter_tts/flutter_tts.dart';
import 'package:speech_to_text/speech_to_text.dart';

/// Voice input and output (DPR Screen 2). The microphone is only active while the
/// voice screen is open and the user has started listening; there is no hidden listening.
abstract class VoiceService {
  Future<bool> init();
  Future<void> listen({required String languageCode, required void Function(String text, bool isFinal) onResult});
  Future<void> stopListening();
  Future<void> speak(String text, {required String languageCode});
  Future<void> stopSpeaking();
  bool get isListening;
}

/// Maps the app language to a speech locale. Telugu and Hindi quality depends on the
/// device's speech engine and must be tested on real devices (DPR section 4).
String speechLocale(String languageCode) => const {
      'en': 'en-IN',
      'hi': 'hi-IN',
      'te': 'te-IN',
      'es': 'es-ES',
      'fr': 'fr-FR',
      'ar': 'ar-SA',
    }[languageCode] ??
    'en-US';

class DeviceVoiceService implements VoiceService {
  final _stt = SpeechToText();
  final _tts = FlutterTts();
  bool _ready = false;

  @override
  bool get isListening => _stt.isListening;

  @override
  Future<bool> init() async {
    if (_ready) return true;
    _ready = await _stt.initialize();
    return _ready;
  }

  @override
  Future<void> listen({required String languageCode, required void Function(String text, bool isFinal) onResult}) async {
    if (!await init()) return;
    await _stt.listen(
      onResult: (r) => onResult(r.recognizedWords, r.finalResult),
      listenOptions: SpeechListenOptions(
        localeId: speechLocale(languageCode),
        partialResults: true,
        listenFor: const Duration(seconds: 30),
        pauseFor: const Duration(seconds: 3),
      ),
    );
  }

  @override
  Future<void> stopListening() => _stt.stop();

  @override
  Future<void> speak(String text, {required String languageCode}) async {
    await _tts.setLanguage(speechLocale(languageCode));
    await _tts.speak(text);
  }

  @override
  Future<void> stopSpeaking() async {
    await _tts.stop();
  }
}
