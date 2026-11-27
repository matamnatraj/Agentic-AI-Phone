import 'package:flutter/material.dart';

import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../widgets/common.dart';
import 'run_screen.dart';

/// "Activities" tab: tasks, reminders and agent history.
class ActivitiesScreen extends StatelessWidget {
  const ActivitiesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return DefaultTabController(
      length: 3,
      child: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
              child: Align(
                alignment: AlignmentDirectional.centerStart,
                child: Text(
                  t.tabActivities,
                  style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
                ),
              ),
            ),
            TabBar(
              tabs: [
                Tab(text: t.tasks),
                Tab(text: t.reminders),
                Tab(text: t.history),
              ],
            ),
            const Expanded(child: TabBarView(children: [_Tasks(), _Reminders(), _History()])),
          ],
        ),
      ),
    );
  }
}

class _Tasks extends StatefulWidget {
  const _Tasks();

  @override
  State<_Tasks> createState() => _TasksState();
}

class _TasksState extends State<_Tasks> {
  Key _key = UniqueKey();

  Future<void> _add() async {
    final t = AppLocalizations.of(context);
    final api = AppScope.read(context).api;
    final controller = TextEditingController();
    final title = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: Text(t.newTask),
        content: TextField(controller: controller, autofocus: true, onSubmitted: (v) => Navigator.pop(c, v)),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c), child: Text(t.cancel)),
          FilledButton(onPressed: () => Navigator.pop(c, controller.text), child: Text(t.save)),
        ],
      ),
    );
    if (title == null || title.trim().isEmpty) return;
    try {
      await api.createTask(title.trim());
      setState(() => _key = UniqueKey());
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final api = AppScope.of(context).api;
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: FloatingActionButton(tooltip: t.newTask, onPressed: _add, child: const Icon(Icons.add)),
      body: AsyncView<List<TaskItem>>(
        key: _key,
        load: () => api.tasks(status: 'all'),
        builder: (context, tasks, reload) {
          if (tasks.isEmpty) return ListView(children: [EmptyState(t.noTasks, icon: Icons.task_alt)]);
          return ListView(
            padding: const EdgeInsets.fromLTRB(8, 8, 8, 88),
            children: [
              for (final task in tasks)
                Dismissible(
                  key: ValueKey(task.id),
                  direction: DismissDirection.endToStart,
                  background: Container(
                    alignment: AlignmentDirectional.centerEnd,
                    padding: const EdgeInsets.symmetric(horizontal: 20),
                    color: Theme.of(context).colorScheme.error,
                    child: const Icon(Icons.delete_outline, color: Colors.white),
                  ),
                  onDismissed: (_) => api.deleteTask(task.id).catchError((Object e) {
                    if (context.mounted) showError(context, e);
                  }),
                  child: CheckboxListTile(
                    value: task.done,
                    controlAffinity: ListTileControlAffinity.leading,
                    title: Text(
                      task.title,
                      style: task.done ? const TextStyle(decoration: TextDecoration.lineThrough) : null,
                    ),
                    subtitle: task.dueAt == null
                        ? null
                        : Text(MaterialLocalizations.of(context).formatMediumDate(task.dueAt!)),
                    secondary: task.source == 'agent' ? const Icon(Icons.auto_awesome, size: 18) : null,
                    onChanged: (v) async {
                      try {
                        await api.setTaskDone(task.id, v ?? false);
                        await reload();
                      } catch (e) {
                        if (context.mounted) showError(context, e);
                      }
                    },
                  ),
                ),
            ],
          );
        },
      ),
    );
  }
}

class _Reminders extends StatelessWidget {
  const _Reminders();

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final api = AppScope.of(context).api;
    final l = MaterialLocalizations.of(context);
    return AsyncView<List<Reminder>>(
      load: api.reminders,
      builder: (context, items, reload) {
        if (items.isEmpty) return ListView(children: [EmptyState(t.noReminders, icon: Icons.alarm_off)]);
        return ListView(
          padding: const EdgeInsets.all(8),
          children: [
            for (final r in items)
              ListTile(
                leading: const Icon(Icons.alarm),
                title: Text(r.text),
                subtitle: Text(
                  '${l.formatMediumDate(r.scheduledAt)} ${l.formatTimeOfDay(TimeOfDay.fromDateTime(r.scheduledAt))}',
                ),
                trailing: IconButton(
                  tooltip: t.cancel,
                  icon: const Icon(Icons.close),
                  onPressed: () async {
                    await api.cancelReminder(r.id);
                    await reload();
                  },
                ),
              ),
          ],
        );
      },
    );
  }
}

class _History extends StatelessWidget {
  const _History();

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final api = AppScope.of(context).api;
    return AsyncView<List<RunSummary>>(
      load: api.runs,
      builder: (context, runs, reload) {
        if (runs.isEmpty) return ListView(children: [EmptyState(t.noHistory, icon: Icons.history)]);
        return ListView(
          padding: const EdgeInsets.all(8),
          children: [
            for (final r in runs)
              ListTile(
                leading: Icon(Icons.circle, size: 12, color: statusColor(context, r.status)),
                title: Text(r.goal, maxLines: 2, overflow: TextOverflow.ellipsis),
                subtitle: Text(
                  '${runStatusLabel(t, r.status)} · ${MaterialLocalizations.of(context).formatMediumDate(r.createdAt)}',
                ),
                onTap: () =>
                    Navigator.of(context)
                        .push(MaterialPageRoute(builder: (_) => RunScreen(runId: r.id)))
                        .then((_) => reload()),
              ),
          ],
        );
      },
    );
  }
}
