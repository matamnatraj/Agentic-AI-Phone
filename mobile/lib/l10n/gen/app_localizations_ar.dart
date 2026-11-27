// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Arabic (`ar`).
class AppLocalizationsAr extends AppLocalizations {
  AppLocalizationsAr([String locale = 'ar']) : super(locale);

  @override
  String get appName => 'المساعد';

  @override
  String get tabHome => 'الرئيسية';

  @override
  String get tabAgents => 'الوكلاء';

  @override
  String get tabActivities => 'الأنشطة';

  @override
  String get tabProfile => 'الملف الشخصي';

  @override
  String greeting(String name) {
    return 'مرحبًا $name، كيف يمكنني المساعدة؟';
  }

  @override
  String get askAnything => 'اسأل أو أخبرني بما أفعل…';

  @override
  String get suggestions => 'جرّب';

  @override
  String get suggestPrepareDay => 'جهّز يومي لغد';

  @override
  String get suggestReminder => 'ذكّرني بالاتصال بأمي غدًا الساعة 9 صباحًا';

  @override
  String get suggestRemember => 'تذكّر أنني أفضّل الاجتماعات بين 11 و5 مساءً';

  @override
  String get recentConversations => 'المحادثات الأخيرة';

  @override
  String get noConversations => 'لا توجد محادثات بعد';

  @override
  String pendingApprovals(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count إجراءات بانتظار موافقتك',
      one: 'إجراء واحد بانتظار موافقتك',
    );
    return '$_temp0';
  }

  @override
  String get review => 'مراجعة';

  @override
  String get send => 'إرسال';

  @override
  String get speak => 'تحدّث';

  @override
  String get listening => 'أستمع…';

  @override
  String get tapToSpeak => 'اضغط على الميكروفون وتحدّث';

  @override
  String get micPermission =>
      'يُستخدم الميكروفون فقط أثناء فتح هذه الشاشة. لا يُسجَّل أي شيء في الخلفية.';

  @override
  String get voiceUnavailable => 'التعرّف على الكلام غير متاح على هذا الجهاز.';

  @override
  String get stop => 'إيقاف';

  @override
  String get cancel => 'إلغاء';

  @override
  String get approve => 'موافقة';

  @override
  String get reject => 'رفض';

  @override
  String get approveAll => 'الموافقة على الكل';

  @override
  String get whyThis => 'السبب';

  @override
  String get riskLow => 'خطر منخفض';

  @override
  String get riskMedium => 'يتطلب تأكيدًا';

  @override
  String get riskHigh => 'خطر مرتفع – راجع بعناية';

  @override
  String get riskCritical => 'غير مسموح';

  @override
  String get plan => 'الخطة';

  @override
  String get steps => 'الخطوات';

  @override
  String get result => 'النتيجة';

  @override
  String get cancelTask => 'إلغاء المهمة';

  @override
  String get statusPlanning => 'جارٍ التخطيط';

  @override
  String get statusAwaiting => 'بانتظارك';

  @override
  String get statusExecuting => 'قيد التنفيذ';

  @override
  String get statusCompleted => 'تم';

  @override
  String get statusFailed => 'فشل';

  @override
  String get statusCancelled => 'أُلغي';

  @override
  String get tasks => 'المهام';

  @override
  String get reminders => 'التذكيرات';

  @override
  String get history => 'السجل';

  @override
  String get newTask => 'مهمة جديدة';

  @override
  String get noTasks => 'لا شيء للقيام به. رائع!';

  @override
  String get noReminders => 'لا توجد تذكيرات';

  @override
  String get noHistory => 'لا توجد مهام للوكيل بعد';

  @override
  String get capabilities => 'ما يمكنني فعله';

  @override
  String get integrations => 'الخدمات المتصلة';

  @override
  String get connect => 'ربط';

  @override
  String get disconnect => 'فصل';

  @override
  String get connected => 'متصل';

  @override
  String get demoData => 'بيانات تجريبية';

  @override
  String get notConnected => 'غير متصل';

  @override
  String needsPlan(String plan) {
    return 'يتطلب $plan';
  }

  @override
  String get onDevice => 'يعمل من زر المشاركة';

  @override
  String get memory => 'الذاكرة';

  @override
  String get memoryHint =>
      'أشياء طلبت مني تذكّرها. يمكنك تعديلها أو حذفها في أي وقت.';

  @override
  String get memoryEnabled => 'استخدام الذاكرة';

  @override
  String get addMemory => 'أضف شيئًا لأتذكره';

  @override
  String get clearMemory => 'حذف كل الذاكرة';

  @override
  String get noMemory => 'لم يُحفظ شيء بعد';

  @override
  String get settings => 'الإعدادات';

  @override
  String get language => 'اللغة';

  @override
  String get timezone => 'المنطقة الزمنية';

  @override
  String get displayName => 'الاسم';

  @override
  String get subscription => 'الاشتراك';

  @override
  String get upgrade => 'ترقية';

  @override
  String get restorePurchases => 'استعادة المشتريات';

  @override
  String perMonth(int price) {
    return '₹$price/شهريًا';
  }

  @override
  String get currentPlan => 'الخطة الحالية';

  @override
  String get usageThisMonth => 'هذا الشهر';

  @override
  String messagesUsed(int used, int limit) {
    return '$used من $limit رسالة';
  }

  @override
  String runsUsed(int used, int limit) {
    return '$used من $limit مهمة للوكيل';
  }

  @override
  String get privacy => 'الخصوصية والبيانات';

  @override
  String get exportData => 'تصدير بياناتي';

  @override
  String get exportCopied => 'نُسخت بياناتك إلى الحافظة بصيغة JSON.';

  @override
  String get clearHistory => 'مسح سجل المحادثات';

  @override
  String get deleteAccount => 'حذف الحساب';

  @override
  String get deleteAccountConfirm =>
      'سيؤدي هذا إلى حذف حسابك ومحادثاتك وذاكرتك ومهامك نهائيًا وفصل Google. لا يمكن التراجع عن ذلك.';

  @override
  String get delete => 'حذف';

  @override
  String get signOut => 'تسجيل الخروج';

  @override
  String get signIn => 'تسجيل الدخول';

  @override
  String get signInGoogle => 'المتابعة باستخدام Google';

  @override
  String get signInApple => 'المتابعة باستخدام Apple';

  @override
  String get signInEmail => 'المتابعة بالبريد الإلكتروني';

  @override
  String get email => 'البريد الإلكتروني';

  @override
  String get password => 'كلمة المرور';

  @override
  String get devSignIn => 'تسجيل دخول التطوير';

  @override
  String get devSignInHint =>
      'تسجّل نسخ التطوير الدخول بهوية تجريبية. في الإنتاج: Google أو Apple أو البريد.';

  @override
  String get tagline => 'هاتفك. ذكاؤك الاصطناعي. وكيلك الشخصي.';

  @override
  String get shareWhatsApp => 'مشاركة على واتساب';

  @override
  String get copy => 'نسخ';

  @override
  String get retry => 'إعادة المحاولة';

  @override
  String get somethingWrong => 'حدث خطأ ما';

  @override
  String get quotaReached => 'لقد بلغت الحد الشهري لخطتك.';

  @override
  String get save => 'حفظ';

  @override
  String get edit => 'تعديل';
}
