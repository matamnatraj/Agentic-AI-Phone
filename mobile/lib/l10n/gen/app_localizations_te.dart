// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Telugu (`te`).
class AppLocalizationsTe extends AppLocalizations {
  AppLocalizationsTe([String locale = 'te']) : super(locale);

  @override
  String get appName => 'అసిస్టెంట్';

  @override
  String get tabHome => 'హోమ్';

  @override
  String get tabAgents => 'ఏజెంట్లు';

  @override
  String get tabActivities => 'కార్యకలాపాలు';

  @override
  String get tabProfile => 'ప్రొఫైల్';

  @override
  String greeting(String name) {
    return 'నమస్తే $name, నేను ఎలా సహాయం చేయగలను?';
  }

  @override
  String get askAnything => 'అడగండి లేదా ఏమి చేయాలో చెప్పండి…';

  @override
  String get suggestions => 'ప్రయత్నించండి';

  @override
  String get suggestPrepareDay => 'రేపటి కోసం నా రోజును సిద్ధం చేయి';

  @override
  String get suggestReminder =>
      'రేపు ఉదయం 9 గంటలకు అమ్మకు ఫోన్ చేయమని గుర్తు చేయి';

  @override
  String get suggestRemember =>
      'నాకు 11 నుండి 5 మధ్య మీటింగ్‌లు ఇష్టమని గుర్తుంచుకో';

  @override
  String get recentConversations => 'ఇటీవలి సంభాషణలు';

  @override
  String get noConversations => 'ఇంకా సంభాషణలు లేవు';

  @override
  String pendingApprovals(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count పనులు మీ ఆమోదం కోసం వేచి ఉన్నాయి',
      one: '1 పని మీ ఆమోదం కోసం వేచి ఉంది',
    );
    return '$_temp0';
  }

  @override
  String get review => 'చూడండి';

  @override
  String get send => 'పంపు';

  @override
  String get speak => 'మాట్లాడండి';

  @override
  String get listening => 'వింటున్నాను…';

  @override
  String get tapToSpeak => 'మైక్రోఫోన్ నొక్కి మాట్లాడండి';

  @override
  String get micPermission =>
      'ఈ స్క్రీన్ తెరిచి ఉన్నప్పుడు మాత్రమే మైక్రోఫోన్ ఉపయోగించబడుతుంది. నేపథ్యంలో ఏదీ రికార్డ్ చేయబడదు.';

  @override
  String get voiceUnavailable => 'ఈ పరికరంలో స్వర గుర్తింపు అందుబాటులో లేదు.';

  @override
  String get stop => 'ఆపు';

  @override
  String get cancel => 'రద్దు';

  @override
  String get approve => 'ఆమోదించు';

  @override
  String get reject => 'తిరస్కరించు';

  @override
  String get approveAll => 'అన్నీ ఆమోదించు';

  @override
  String get whyThis => 'ఎందుకు';

  @override
  String get riskLow => 'తక్కువ ప్రమాదం';

  @override
  String get riskMedium => 'నిర్ధారణ అవసరం';

  @override
  String get riskHigh => 'అధిక ప్రమాదం – జాగ్రత్తగా చూడండి';

  @override
  String get riskCritical => 'అనుమతి లేదు';

  @override
  String get plan => 'ప్రణాళిక';

  @override
  String get steps => 'దశలు';

  @override
  String get result => 'ఫలితం';

  @override
  String get cancelTask => 'పనిని రద్దు చేయి';

  @override
  String get statusPlanning => 'ప్రణాళిక';

  @override
  String get statusAwaiting => 'మీ కోసం వేచి ఉంది';

  @override
  String get statusExecuting => 'పని జరుగుతోంది';

  @override
  String get statusCompleted => 'పూర్తయింది';

  @override
  String get statusFailed => 'విఫలమైంది';

  @override
  String get statusCancelled => 'రద్దయింది';

  @override
  String get tasks => 'పనులు';

  @override
  String get reminders => 'రిమైండర్లు';

  @override
  String get history => 'చరిత్ర';

  @override
  String get newTask => 'కొత్త పని';

  @override
  String get noTasks => 'చేయాల్సినవి ఏమీ లేవు!';

  @override
  String get noReminders => 'రిమైండర్లు లేవు';

  @override
  String get noHistory => 'ఇంకా ఏజెంట్ పనులు లేవు';

  @override
  String get capabilities => 'నేను ఏమి చేయగలను';

  @override
  String get integrations => 'కనెక్ట్ చేసిన సేవలు';

  @override
  String get connect => 'కనెక్ట్ చేయి';

  @override
  String get disconnect => 'డిస్‌కనెక్ట్';

  @override
  String get connected => 'కనెక్ట్ అయింది';

  @override
  String get demoData => 'డెమో డేటా';

  @override
  String get notConnected => 'కనెక్ట్ కాలేదు';

  @override
  String needsPlan(String plan) {
    return '$plan అవసరం';
  }

  @override
  String get onDevice => 'షేర్ బటన్ ద్వారా పనిచేస్తుంది';

  @override
  String get memory => 'జ్ఞాపకం';

  @override
  String get memoryHint =>
      'మీరు గుర్తుంచుకోమని చెప్పిన విషయాలు. వీటిని ఎప్పుడైనా మార్చవచ్చు లేదా తొలగించవచ్చు.';

  @override
  String get memoryEnabled => 'జ్ఞాపకాన్ని ఉపయోగించు';

  @override
  String get addMemory => 'గుర్తుంచుకోవడానికి ఏదైనా జోడించు';

  @override
  String get clearMemory => 'మొత్తం జ్ఞాపకం తొలగించు';

  @override
  String get noMemory => 'ఇంకా ఏమీ సేవ్ కాలేదు';

  @override
  String get settings => 'సెట్టింగ్‌లు';

  @override
  String get language => 'భాష';

  @override
  String get timezone => 'సమయ మండలం';

  @override
  String get displayName => 'పేరు';

  @override
  String get subscription => 'సభ్యత్వం';

  @override
  String get upgrade => 'అప్‌గ్రేడ్';

  @override
  String get restorePurchases => 'కొనుగోళ్లను పునరుద్ధరించు';

  @override
  String perMonth(int price) {
    return '₹$price/నెల';
  }

  @override
  String get currentPlan => 'ప్రస్తుత ప్లాన్';

  @override
  String get usageThisMonth => 'ఈ నెల';

  @override
  String messagesUsed(int used, int limit) {
    return '$limitలో $used సందేశాలు';
  }

  @override
  String runsUsed(int used, int limit) {
    return '$limitలో $used ఏజెంట్ పనులు';
  }

  @override
  String get privacy => 'గోప్యత & డేటా';

  @override
  String get exportData => 'నా డేటాను ఎగుమతి చేయి';

  @override
  String get exportCopied => 'మీ డేటా JSONగా క్లిప్‌బోర్డ్‌కు కాపీ చేయబడింది.';

  @override
  String get clearHistory => 'సంభాషణ చరిత్రను తొలగించు';

  @override
  String get deleteAccount => 'ఖాతాను తొలగించు';

  @override
  String get deleteAccountConfirm =>
      'ఇది మీ ఖాతా, సంభాషణలు, జ్ఞాపకం మరియు పనులను శాశ్వతంగా తొలగిస్తుంది మరియు Googleను డిస్‌కనెక్ట్ చేస్తుంది. దీన్ని రద్దు చేయలేరు.';

  @override
  String get delete => 'తొలగించు';

  @override
  String get signOut => 'సైన్ అవుట్';

  @override
  String get signIn => 'సైన్ ఇన్';

  @override
  String get signInGoogle => 'Googleతో కొనసాగించు';

  @override
  String get signInApple => 'Appleతో కొనసాగించు';

  @override
  String get signInEmail => 'ఈమెయిల్‌తో కొనసాగించు';

  @override
  String get email => 'ఈమెయిల్';

  @override
  String get password => 'పాస్‌వర్డ్';

  @override
  String get devSignIn => 'డెవలప్‌మెంట్ సైన్-ఇన్';

  @override
  String get devSignInHint =>
      'డెవ్ బిల్డ్‌లు టెస్ట్ గుర్తింపుతో సైన్ ఇన్ అవుతాయి. ప్రొడక్షన్‌లో Google, Apple లేదా ఈమెయిల్.';

  @override
  String get tagline => 'మీ ఫోన్. మీ AI. మీ వ్యక్తిగత ఏజెంట్.';

  @override
  String get shareWhatsApp => 'WhatsAppలో షేర్ చేయి';

  @override
  String get copy => 'కాపీ';

  @override
  String get retry => 'మళ్ళీ ప్రయత్నించు';

  @override
  String get somethingWrong => 'ఏదో తప్పు జరిగింది';

  @override
  String get quotaReached => 'మీ ప్లాన్ ఈ నెల పరిమితిని చేరుకున్నారు.';

  @override
  String get save => 'సేవ్';

  @override
  String get edit => 'మార్చు';
}
