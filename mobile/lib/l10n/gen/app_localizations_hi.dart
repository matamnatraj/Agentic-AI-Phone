// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Hindi (`hi`).
class AppLocalizationsHi extends AppLocalizations {
  AppLocalizationsHi([String locale = 'hi']) : super(locale);

  @override
  String get appName => 'असिस्टेंट';

  @override
  String get tabHome => 'होम';

  @override
  String get tabAgents => 'एजेंट';

  @override
  String get tabActivities => 'गतिविधियाँ';

  @override
  String get tabProfile => 'प्रोफ़ाइल';

  @override
  String greeting(String name) {
    return 'नमस्ते $name, मैं क्या मदद करूँ?';
  }

  @override
  String get askAnything => 'पूछें या बताएँ कि क्या करना है…';

  @override
  String get suggestions => 'आज़माएँ';

  @override
  String get suggestPrepareDay => 'कल के लिए मेरा दिन तैयार करो';

  @override
  String get suggestReminder =>
      'मुझे कल सुबह 9 बजे माँ को फ़ोन करने की याद दिलाना';

  @override
  String get suggestRemember =>
      'याद रखो कि मुझे 11 से 5 बजे के बीच मीटिंग पसंद है';

  @override
  String get recentConversations => 'हाल की बातचीत';

  @override
  String get noConversations => 'अभी कोई बातचीत नहीं';

  @override
  String pendingApprovals(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count काम आपकी मंज़ूरी का इंतज़ार कर रहे हैं',
      one: '1 काम आपकी मंज़ूरी का इंतज़ार कर रहा है',
    );
    return '$_temp0';
  }

  @override
  String get review => 'देखें';

  @override
  String get send => 'भेजें';

  @override
  String get speak => 'बोलें';

  @override
  String get listening => 'सुन रहा हूँ…';

  @override
  String get tapToSpeak => 'माइक्रोफ़ोन दबाकर बोलें';

  @override
  String get micPermission =>
      'माइक्रोफ़ोन केवल तब इस्तेमाल होता है जब यह स्क्रीन खुली हो। पृष्ठभूमि में कुछ भी रिकॉर्ड नहीं होता।';

  @override
  String get voiceUnavailable => 'इस डिवाइस पर आवाज़ पहचान उपलब्ध नहीं है।';

  @override
  String get stop => 'रोकें';

  @override
  String get cancel => 'रद्द करें';

  @override
  String get approve => 'मंज़ूर करें';

  @override
  String get reject => 'अस्वीकार करें';

  @override
  String get approveAll => 'सभी मंज़ूर करें';

  @override
  String get whyThis => 'क्यों';

  @override
  String get riskLow => 'कम जोखिम';

  @override
  String get riskMedium => 'पुष्टि ज़रूरी';

  @override
  String get riskHigh => 'अधिक जोखिम – ध्यान से देखें';

  @override
  String get riskCritical => 'अनुमति नहीं';

  @override
  String get plan => 'योजना';

  @override
  String get steps => 'चरण';

  @override
  String get result => 'परिणाम';

  @override
  String get cancelTask => 'काम रद्द करें';

  @override
  String get statusPlanning => 'योजना बन रही है';

  @override
  String get statusAwaiting => 'आपका इंतज़ार';

  @override
  String get statusExecuting => 'काम जारी';

  @override
  String get statusCompleted => 'पूरा';

  @override
  String get statusFailed => 'विफल';

  @override
  String get statusCancelled => 'रद्द';

  @override
  String get tasks => 'काम';

  @override
  String get reminders => 'रिमाइंडर';

  @override
  String get history => 'इतिहास';

  @override
  String get newTask => 'नया काम';

  @override
  String get noTasks => 'कोई काम बाकी नहीं। बढ़िया!';

  @override
  String get noReminders => 'कोई रिमाइंडर नहीं';

  @override
  String get noHistory => 'अभी कोई एजेंट काम नहीं';

  @override
  String get capabilities => 'मैं क्या कर सकता हूँ';

  @override
  String get integrations => 'जुड़ी सेवाएँ';

  @override
  String get connect => 'जोड़ें';

  @override
  String get disconnect => 'हटाएँ';

  @override
  String get connected => 'जुड़ा हुआ';

  @override
  String get demoData => 'डेमो डेटा';

  @override
  String get notConnected => 'नहीं जुड़ा';

  @override
  String needsPlan(String plan) {
    return '$plan चाहिए';
  }

  @override
  String get onDevice => 'शेयर बटन से काम करता है';

  @override
  String get memory => 'याददाश्त';

  @override
  String get memoryHint =>
      'जो बातें आपने याद रखने को कहीं। आप इन्हें कभी भी बदल या मिटा सकते हैं।';

  @override
  String get memoryEnabled => 'याददाश्त इस्तेमाल करें';

  @override
  String get addMemory => 'याद रखने के लिए कुछ जोड़ें';

  @override
  String get clearMemory => 'सारी याददाश्त मिटाएँ';

  @override
  String get noMemory => 'अभी कुछ सहेजा नहीं गया';

  @override
  String get settings => 'सेटिंग्स';

  @override
  String get language => 'भाषा';

  @override
  String get timezone => 'समय क्षेत्र';

  @override
  String get displayName => 'नाम';

  @override
  String get subscription => 'सदस्यता';

  @override
  String get upgrade => 'अपग्रेड करें';

  @override
  String get restorePurchases => 'खरीदारी बहाल करें';

  @override
  String perMonth(int price) {
    return '₹$price/महीना';
  }

  @override
  String get currentPlan => 'मौजूदा योजना';

  @override
  String get usageThisMonth => 'इस महीने';

  @override
  String messagesUsed(int used, int limit) {
    return '$limit में से $used संदेश';
  }

  @override
  String runsUsed(int used, int limit) {
    return '$limit में से $used एजेंट काम';
  }

  @override
  String get privacy => 'निजता और डेटा';

  @override
  String get exportData => 'मेरा डेटा निर्यात करें';

  @override
  String get exportCopied =>
      'आपका डेटा JSON के रूप में क्लिपबोर्ड पर कॉपी हो गया।';

  @override
  String get clearHistory => 'बातचीत का इतिहास मिटाएँ';

  @override
  String get deleteAccount => 'खाता हटाएँ';

  @override
  String get deleteAccountConfirm =>
      'इससे आपका खाता, बातचीत, याददाश्त और काम हमेशा के लिए मिट जाएँगे और Google डिस्कनेक्ट हो जाएगा। इसे वापस नहीं किया जा सकता।';

  @override
  String get delete => 'मिटाएँ';

  @override
  String get signOut => 'साइन आउट';

  @override
  String get signIn => 'साइन इन';

  @override
  String get signInGoogle => 'Google से जारी रखें';

  @override
  String get signInApple => 'Apple से जारी रखें';

  @override
  String get signInEmail => 'ईमेल से जारी रखें';

  @override
  String get email => 'ईमेल';

  @override
  String get password => 'पासवर्ड';

  @override
  String get devSignIn => 'डेवलपमेंट साइन-इन';

  @override
  String get devSignInHint =>
      'डेव बिल्ड टेस्ट पहचान से साइन इन करते हैं। प्रोडक्शन में Google, Apple या ईमेल।';

  @override
  String get tagline => 'आपका फ़ोन। आपका AI। आपका निजी एजेंट।';

  @override
  String get shareWhatsApp => 'WhatsApp पर शेयर करें';

  @override
  String get copy => 'कॉपी';

  @override
  String get retry => 'फिर कोशिश करें';

  @override
  String get somethingWrong => 'कुछ गलत हो गया';

  @override
  String get quotaReached => 'आपकी योजना की इस महीने की सीमा पूरी हो गई।';

  @override
  String get save => 'सहेजें';

  @override
  String get edit => 'बदलें';
}
