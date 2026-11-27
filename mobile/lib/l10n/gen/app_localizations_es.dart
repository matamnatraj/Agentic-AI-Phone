// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Spanish Castilian (`es`).
class AppLocalizationsEs extends AppLocalizations {
  AppLocalizationsEs([String locale = 'es']) : super(locale);

  @override
  String get appName => 'Asistente';

  @override
  String get tabHome => 'Inicio';

  @override
  String get tabAgents => 'Agentes';

  @override
  String get tabActivities => 'Actividad';

  @override
  String get tabProfile => 'Perfil';

  @override
  String greeting(String name) {
    return 'Hola $name, ¿en qué te ayudo?';
  }

  @override
  String get askAnything => 'Pregunta o dime qué hacer…';

  @override
  String get suggestions => 'Prueba';

  @override
  String get suggestPrepareDay => 'Prepara mi día de mañana';

  @override
  String get suggestReminder => 'Recuérdame llamar a mamá mañana a las 9';

  @override
  String get suggestRemember =>
      'Recuerda que prefiero reuniones entre las 11 y las 5';

  @override
  String get recentConversations => 'Conversaciones recientes';

  @override
  String get noConversations => 'Aún no hay conversaciones';

  @override
  String pendingApprovals(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count acciones esperan tu aprobación',
      one: '1 acción espera tu aprobación',
    );
    return '$_temp0';
  }

  @override
  String get review => 'Revisar';

  @override
  String get send => 'Enviar';

  @override
  String get speak => 'Hablar';

  @override
  String get listening => 'Escuchando…';

  @override
  String get tapToSpeak => 'Toca el micrófono y habla';

  @override
  String get micPermission =>
      'El micrófono solo se usa mientras esta pantalla está abierta. No se graba nada en segundo plano.';

  @override
  String get voiceUnavailable =>
      'El reconocimiento de voz no está disponible en este dispositivo.';

  @override
  String get stop => 'Detener';

  @override
  String get cancel => 'Cancelar';

  @override
  String get approve => 'Aprobar';

  @override
  String get reject => 'Rechazar';

  @override
  String get approveAll => 'Aprobar todo';

  @override
  String get whyThis => 'Por qué';

  @override
  String get riskLow => 'Riesgo bajo';

  @override
  String get riskMedium => 'Requiere confirmación';

  @override
  String get riskHigh => 'Riesgo alto: revisa con cuidado';

  @override
  String get riskCritical => 'No permitido';

  @override
  String get plan => 'Plan';

  @override
  String get steps => 'Pasos';

  @override
  String get result => 'Resultado';

  @override
  String get cancelTask => 'Cancelar tarea';

  @override
  String get statusPlanning => 'Planificando';

  @override
  String get statusAwaiting => 'Esperándote';

  @override
  String get statusExecuting => 'Trabajando';

  @override
  String get statusCompleted => 'Hecho';

  @override
  String get statusFailed => 'Falló';

  @override
  String get statusCancelled => 'Cancelado';

  @override
  String get tasks => 'Tareas';

  @override
  String get reminders => 'Recordatorios';

  @override
  String get history => 'Historial';

  @override
  String get newTask => 'Nueva tarea';

  @override
  String get noTasks => 'Nada pendiente. ¡Genial!';

  @override
  String get noReminders => 'No hay recordatorios';

  @override
  String get noHistory => 'Aún no hay tareas del agente';

  @override
  String get capabilities => 'Lo que puedo hacer';

  @override
  String get integrations => 'Servicios conectados';

  @override
  String get connect => 'Conectar';

  @override
  String get disconnect => 'Desconectar';

  @override
  String get connected => 'Conectado';

  @override
  String get demoData => 'Datos de demostración';

  @override
  String get notConnected => 'No conectado';

  @override
  String needsPlan(String plan) {
    return 'Requiere $plan';
  }

  @override
  String get onDevice => 'Funciona con el botón de compartir';

  @override
  String get memory => 'Memoria';

  @override
  String get memoryHint =>
      'Lo que me pediste recordar. Puedes editarlo o borrarlo cuando quieras.';

  @override
  String get memoryEnabled => 'Usar memoria';

  @override
  String get addMemory => 'Añadir algo para recordar';

  @override
  String get clearMemory => 'Borrar toda la memoria';

  @override
  String get noMemory => 'Nada guardado todavía';

  @override
  String get settings => 'Ajustes';

  @override
  String get language => 'Idioma';

  @override
  String get timezone => 'Zona horaria';

  @override
  String get displayName => 'Nombre';

  @override
  String get subscription => 'Suscripción';

  @override
  String get upgrade => 'Mejorar plan';

  @override
  String get restorePurchases => 'Restaurar compras';

  @override
  String perMonth(int price) {
    return '₹$price/mes';
  }

  @override
  String get currentPlan => 'Plan actual';

  @override
  String get usageThisMonth => 'Este mes';

  @override
  String messagesUsed(int used, int limit) {
    return '$used de $limit mensajes';
  }

  @override
  String runsUsed(int used, int limit) {
    return '$used de $limit tareas del agente';
  }

  @override
  String get privacy => 'Privacidad y datos';

  @override
  String get exportData => 'Exportar mis datos';

  @override
  String get exportCopied => 'Tus datos se copiaron al portapapeles en JSON.';

  @override
  String get clearHistory => 'Borrar historial de conversaciones';

  @override
  String get deleteAccount => 'Eliminar cuenta';

  @override
  String get deleteAccountConfirm =>
      'Esto elimina para siempre tu cuenta, conversaciones, memoria y tareas, y desconecta Google. No se puede deshacer.';

  @override
  String get delete => 'Eliminar';

  @override
  String get signOut => 'Cerrar sesión';

  @override
  String get signIn => 'Iniciar sesión';

  @override
  String get signInGoogle => 'Continuar con Google';

  @override
  String get signInApple => 'Continuar con Apple';

  @override
  String get signInEmail => 'Continuar con correo';

  @override
  String get email => 'Correo';

  @override
  String get password => 'Contraseña';

  @override
  String get devSignIn => 'Inicio de sesión de desarrollo';

  @override
  String get devSignInHint =>
      'Las versiones de desarrollo usan una identidad de prueba. En producción: Google, Apple o correo.';

  @override
  String get tagline => 'Tu teléfono. Tu IA. Tu agente personal.';

  @override
  String get shareWhatsApp => 'Compartir en WhatsApp';

  @override
  String get copy => 'Copiar';

  @override
  String get retry => 'Reintentar';

  @override
  String get somethingWrong => 'Algo salió mal';

  @override
  String get quotaReached => 'Has alcanzado el límite mensual de tu plan.';

  @override
  String get save => 'Guardar';

  @override
  String get edit => 'Editar';
}
