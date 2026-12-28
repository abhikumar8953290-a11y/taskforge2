import os

def w(path, text):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.lstrip("\n"))

SRC = "app/src/main/java/com/yaaddost/app/"

w("settings.gradle.kts", """
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "YaadDost"
include(":app")
""")

w("build.gradle.kts", """
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.24" apply false
    id("com.google.devtools.ksp") version "1.9.24-1.0.20" apply false
}
""")

w("gradle.properties", """
org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
android.useAndroidX=true
kotlin.code.style=official
""")

w("app/build.gradle.kts", """
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.devtools.ksp")
}

android {
    namespace = "com.yaaddost.app"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.yaaddost.app"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "2.0"
    }
    buildTypes {
        release { isMinifyEnabled = false }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true }
    composeOptions { kotlinCompilerExtensionVersion = "1.5.14" }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.1")
    implementation(platform("androidx.compose:compose-bom:2024.06.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.room:room-runtime:2.6.1")
    implementation("androidx.room:room-ktx:2.6.1")
    ksp("androidx.room:room-compiler:2.6.1")
}
""")

w("app/src/main/AndroidManifest.xml", """
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.SCHEDULE_EXACT_ALARM" />
    <uses-permission android:name="android.permission.USE_EXACT_ALARM" />
    <uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />

    <queries>
        <intent><action android:name="android.intent.action.TTS_SERVICE" /></intent>
    </queries>

    <application
        android:allowBackup="true"
        android:label="Yaad Dost"
        android:theme="@android:style/Theme.Material.NoActionBar">

        <activity android:name=".MainActivity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <receiver android:name=".ReminderReceiver" android:exported="false" />
        <receiver android:name=".ActionReceiver" android:exported="false" />

        <receiver android:name=".BootReceiver" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.BOOT_COMPLETED" />
                <action android:name="android.intent.action.MY_PACKAGE_REPLACED" />
            </intent-filter>
        </receiver>

        <service android:name=".SpeakService" android:exported="false" />
    </application>
</manifest>
""")

w(SRC + "Task.kt", """
package com.yaaddost.app

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "tasks")
data class Task(
    @PrimaryKey(autoGenerate = true) val id: Int = 0,
    val title: String,
    val dueAt: Long,
    val done: Boolean = false
)
""")

w(SRC + "TaskDao.kt", """
package com.yaaddost.app

import androidx.room.*
import kotlinx.coroutines.flow.Flow

@Dao
interface TaskDao {
    @Query("SELECT * FROM tasks ORDER BY done ASC, dueAt ASC")
    fun all(): Flow<List<Task>>

    @Query("SELECT * FROM tasks WHERE done = 0 AND dueAt > :now")
    suspend fun upcoming(now: Long): List<Task>

    @Query("SELECT * FROM tasks WHERE id = :id")
    suspend fun get(id: Int): Task?

    @Insert
    suspend fun insert(task: Task): Long

    @Update
    suspend fun update(task: Task)

    @Delete
    suspend fun delete(task: Task)
}
""")

w(SRC + "AppDb.kt", """
package com.yaaddost.app

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase

@Database(entities = [Task::class], version = 1, exportSchema = false)
abstract class AppDb : RoomDatabase() {
    abstract fun taskDao(): TaskDao

    companion object {
        @Volatile private var instance: AppDb? = null
        fun get(context: Context): AppDb =
            instance ?: synchronized(this) {
                instance ?: Room.databaseBuilder(
                    context.applicationContext, AppDb::class.java, "yaaddost.db"
                ).build().also { instance = it }
            }
    }
}
""")

w(SRC + "Prefs.kt", """
package com.yaaddost.app

import android.content.Context
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale

object Prefs {
    private fun sp(c: Context) = c.getSharedPreferences("yaaddost", Context.MODE_PRIVATE)

    fun focusMin(c: Context): Int = sp(c).getInt("focusMin", 25)
    fun setFocusMin(c: Context, m: Int) {
        sp(c).edit().putInt("focusMin", m.coerceIn(5, 180)).apply()
    }

    fun points(c: Context): Int = sp(c).getInt("points", 0)
    fun addPoints(c: Context, p: Int) {
        sp(c).edit().putInt("points", (points(c) + p).coerceAtLeast(0)).apply()
    }

    fun streak(c: Context): Int = sp(c).getInt("streak", 0)
    fun best(c: Context): Int = sp(c).getInt("best", 0)

    private fun dayKey(daysAgo: Int): String {
        val cal = Calendar.getInstance().apply { add(Calendar.DAY_OF_YEAR, -daysAgo) }
        return SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date(cal.timeInMillis))
    }

    fun markDoneToday(c: Context) {
        val last = sp(c).getString("lastDay", "") ?: ""
        if (last == dayKey(0)) return
        val newStreak = if (last == dayKey(1)) streak(c) + 1 else 1
        sp(c).edit()
            .putInt("streak", newStreak)
            .putInt("best", maxOf(best(c), newStreak))
            .putString("lastDay", dayKey(0))
            .apply()
    }

    fun liveStreak(c: Context): Int {
        val last = sp(c).getString("lastDay", "") ?: ""
        return if (last == dayKey(0) || last == dayKey(1)) streak(c) else 0
    }
}
""")

w(SRC + "Guide.kt", """
package com.yaaddost.app

object Guide {
    const val NAG_GAP_MS = 5 * 60 * 1000L
    const val NAG_MAX = 6

    fun soon(t: String) = listOf(
        "Dus minute mein $t shuru karna hai. Tayyar ho jao.",
        "Thoda time hai. $t ke liye taiyari kar lo."
    ).random()

    fun due(t: String) = listOf(
        "Ab tumhara kaam hai: $t. Jao, abhi shuru karo. Shuru karke Started dabao.",
        "Chalo, ab $t ka time hai. Jaake kaam pe lag jao."
    ).random()

    fun nag(t: String, n: Int) = when {
        n >= 4 -> "Abhi bhi $t nahi hua. Ab uth jao aur shuru karo."
        n >= 2 -> "Maine pehle bhi bola tha. $t pending hai. Sirf paanch minute karo."
        else -> "Hey, $t shuru hua kya? Started dabao."
    }

    fun started(t: String, min: Int) = "Badhiya! $t shuru. $min minute ka focus timer chalu hai."

    fun half(t: String) = "Aadha time ho gaya. $t mein laga raho."

    fun finished(t: String, min: Int) =
        "$min minute poore. $t ke liye shabaash! Break lo. Kaam ho gaya ho to Done dabao."

    fun done(t: String, pts: Int, streak: Int) =
        "Wah! $t ho gaya. $pts points mile. Streak $streak din ki ho gayi."

    fun snoozed(t: String) = "Theek hai, paanch minute baad phir yaad dilaunga: $t."
}
""")

w(SRC + "Scheduler.kt", """
package com.yaaddost.app

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build

object Scheduler {
    const val NUDGE_MS = 10 * 60 * 1000L

    private fun pending(ctx: Context, task: Task, kind: String, code: Int, nag: Int = 0): PendingIntent {
        val i = Intent(ctx, ReminderReceiver::class.java)
            .putExtra("id", task.id)
            .putExtra("title", task.title)
            .putExtra("kind", kind)
            .putExtra("nag", nag)
        return PendingIntent.getBroadcast(
            ctx, code, i,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun setAt(ctx: Context, whenMs: Long, pi: PendingIntent) {
        val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        if (Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms()) {
            am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, whenMs, pi)
        } else {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, whenMs, pi)
        }
    }

    fun schedule(ctx: Context, task: Task) {
        val now = System.currentTimeMillis()
        if (task.dueAt - NUDGE_MS > now)
            setAt(ctx, task.dueAt - NUDGE_MS, pending(ctx, task, "soon", task.id * 10))
        if (task.dueAt > now)
            setAt(ctx, task.dueAt, pending(ctx, task, "now", task.id * 10 + 1))
    }

    fun nag(ctx: Context, task: Task, count: Int) {
        setAt(ctx, System.currentTimeMillis() + Guide.NAG_GAP_MS,
            pending(ctx, task, "nag", task.id * 10 + 2, count))
    }

    fun focus(ctx: Context, task: Task) {
        val total = Prefs.focusMin(ctx) * 60 * 1000L
        val now = System.currentTimeMillis()
        setAt(ctx, now + total / 2, pending(ctx, task, "half", task.id * 10 + 3))
        setAt(ctx, now + total, pending(ctx, task, "end", task.id * 10 + 4))
    }

    fun cancelNags(ctx: Context, task: Task) {
        val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        am.cancel(pending(ctx, task, "nag", task.id * 10 + 2))
    }

    fun cancelFocus(ctx: Context, task: Task) {
        val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        am.cancel(pending(ctx, task, "half", task.id * 10 + 3))
        am.cancel(pending(ctx, task, "end", task.id * 10 + 4))
    }

    fun cancel(ctx: Context, task: Task) {
        val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        am.cancel(pending(ctx, task, "soon", task.id * 10))
        am.cancel(pending(ctx, task, "now", task.id * 10 + 1))
        cancelNags(ctx, task)
        cancelFocus(ctx, task)
    }
}
""")

w(SRC + "ReminderReceiver.kt", """
package com.yaaddost.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class ReminderReceiver : BroadcastReceiver() {
    companion object {
        const val CHANNEL = "reminders_v2"

        fun ensureChannel(ctx: Context) {
            if (Build.VERSION.SDK_INT < 26) return
            val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            val ch = NotificationChannel(CHANNEL, "Reminders", NotificationManager.IMPORTANCE_HIGH)
            ch.enableVibration(true)
            ch.lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
            nm.createNotificationChannel(ch)
        }
    }

    override fun onReceive(context: Context, intent: Intent) {
        val id = intent.getIntExtra("id", 0)
        val title = intent.getStringExtra("title") ?: return
        val kind = intent.getStringExtra("kind") ?: "now"
        val nagCount = intent.getIntExtra("nag", 0)

        val pr = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            try {
                val task = AppDb.get(context).taskDao().get(id)
                if (task == null || task.done) return@launch

                val text = when (kind) {
                    "soon" -> Guide.soon(title)
                    "nag" -> Guide.nag(title, nagCount)
                    "half" -> Guide.half(title)
                    "end" -> Guide.finished(title, Prefs.focusMin(context))
                    else -> Guide.due(title)
                }
                show(context, task, text, kind)
                if ((kind == "now" || kind == "nag") && nagCount < Guide.NAG_MAX) {
                    Scheduler.nag(context, task, nagCount + 1)
                }
                runCatching {
                    context.startService(
                        Intent(context, SpeakService::class.java).putExtra("text", text)
                    )
                }
            } finally {
                pr.finish()
            }
        }
    }

    private fun action(ctx: Context, task: Task, act: String, label: String, req: Int): NotificationCompat.Action {
        val i = Intent(ctx, ActionReceiver::class.java)
            .putExtra("id", task.id).putExtra("title", task.title).putExtra("act", act)
        val pi = PendingIntent.getBroadcast(
            ctx, task.id * 10 + req, i,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        return NotificationCompat.Action(0, label, pi)
    }

    private fun show(ctx: Context, task: Task, text: String, kind: String) {
        ensureChannel(ctx)
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val open = PendingIntent.getActivity(
            ctx, 0, Intent(ctx, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE
        )
        val b = NotificationCompat.Builder(ctx, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_popup_reminder)
            .setContentTitle(task.title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setDefaults(NotificationCompat.DEFAULT_ALL)
            .setCategory(NotificationCompat.CATEGORY_REMINDER)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setContentIntent(open)
        if (kind != "soon") {
            b.addAction(action(ctx, task, "start", "Started", 5))
            b.addAction(action(ctx, task, "snooze", "Snooze", 6))
        }
        b.addAction(action(ctx, task, "done", "Done", 7))
        nm.notify(task.id, b.build())
    }
}
""")

w(SRC + "ActionReceiver.kt", """
package com.yaaddost.app

import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class ActionReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val id = intent.getIntExtra("id", 0)
        val title = intent.getStringExtra("title") ?: return
        val act = intent.getStringExtra("act") ?: return
        val pr = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            try {
                val dao = AppDb.get(context).taskDao()
                val task = dao.get(id) ?: return@launch
                if (task.done) return@launch
                val nm = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
                Scheduler.cancelNags(context, task)
                nm.cancel(id)
                when (act) {
                    "start" -> {
                        Scheduler.focus(context, task)
                        speak(context, Guide.started(title, Prefs.focusMin(context)))
                    }
                    "snooze" -> {
                        Scheduler.nag(context, task, 1)
                        speak(context, Guide.snoozed(title))
                    }
                    "done" -> {
                        Scheduler.cancel(context, task)
                        dao.update(task.copy(done = true))
                        Prefs.addPoints(context, 10)
                        Prefs.markDoneToday(context)
                        speak(context, Guide.done(title, 10, Prefs.streak(context)))
                    }
                }
            } finally {
                pr.finish()
            }
        }
    }

    private fun speak(ctx: Context, text: String) {
        runCatching {
            ctx.startService(Intent(ctx, SpeakService::class.java).putExtra("text", text))
        }
    }
}
""")

w(SRC + "BootReceiver.kt", """
package com.yaaddost.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val a = intent.action
        if (a != Intent.ACTION_BOOT_COMPLETED && a != Intent.ACTION_MY_PACKAGE_REPLACED) return
        val pr = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            try {
                AppDb.get(context).taskDao().upcoming(System.currentTimeMillis()).forEach {
                    Scheduler.schedule(context, it)
                }
            } finally {
                pr.finish()
            }
        }
    }
}
""")

w(SRC + "SpeakService.kt", """
package com.yaaddost.app

import android.app.Service
import android.content.Intent
import android.os.IBinder
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import java.util.Locale

class SpeakService : Service(), TextToSpeech.OnInitListener {
    private var tts: TextToSpeech? = null
    private var pending: String? = null
    private var ready = false

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        pending = intent?.getStringExtra("text")
        if (tts == null) tts = TextToSpeech(this, this)
        else if (ready) speakNow()
        return START_NOT_STICKY
    }

    override fun onInit(status: Int) {
        if (status != TextToSpeech.SUCCESS) { stopSelf(); return }
        val t = tts ?: return
        val r = t.setLanguage(Locale("hi", "IN"))
        if (r == TextToSpeech.LANG_MISSING_DATA || r == TextToSpeech.LANG_NOT_SUPPORTED) {
            t.setLanguage(Locale("en", "IN"))
        }
        t.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(utteranceId: String?) {}
            override fun onDone(utteranceId: String?) { stopSelf() }
            @Deprecated("Deprecated in Java")
            override fun onError(utteranceId: String?) { stopSelf() }
        })
        ready = true
        speakNow()
    }

    private fun speakNow() {
        val text = pending ?: return
        tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "reminder")
    }

    override fun onDestroy() {
        tts?.stop()
        tts?.shutdown()
        super.onDestroy()
    }
}
""")

w(SRC + "TimeParser.kt", r"""
package com.yaaddost.app

import java.util.Calendar

object TimeParser {
    data class Result(val title: String, val whenMs: Long)

    fun parse(raw: String): Result {
        var text = raw.map { if (it in '०'..'९') '0' + (it - '०') else it }.joinToString("")
        text = text.replace(Regex("(?i)(aadhe ghante|half an hour|आधे घंटे)"), "30 minute")
        val low = text.lowercase()
        val now = Calendar.getInstance()
        val cal = Calendar.getInstance()
        var found = false

        Regex("(\\d+)\\s*(minute|min|मिनट)\\S*").find(low)?.let {
            cal.add(Calendar.MINUTE, it.groupValues[1].toInt())
            text = text.replace(it.value, "", ignoreCase = true)
            found = true
        }
        Regex("(\\d+)\\s*(hour|hr|ghante|ghanta|घंटे|घंटा)\\S*").find(low)?.let {
            cal.add(Calendar.HOUR_OF_DAY, it.groupValues[1].toInt())
            text = text.replace(it.value, "", ignoreCase = true)
            found = true
        }

        if (!found) {
            val day = when {
                low.contains("parso") || low.contains("परसों") -> 2
                Regex("\\b(kal|tomorrow)\\b").containsMatchIn(low) || low.contains("कल ") -> 1
                else -> 0
            }
            val m = Regex("(\\d{1,2})(?:[:.](\\d{2}))?\\s*(a\\.m\\.|p\\.m\\.|am|pm|baje|बजे)?")
                .findAll(low).firstOrNull { it.groupValues[2].isNotEmpty() || it.groupValues[3].isNotEmpty() }
            var hour = -1
            var minute = 0
            if (m != null) {
                hour = m.groupValues[1].toInt()
                minute = m.groupValues[2].toIntOrNull() ?: 0
                val mark = m.groupValues[3].replace(".", "")
                val morning = listOf("subah", "सुबह", "morning").any { low.contains(it) }
                val late = listOf("shaam", "शाम", "raat", "रात", "evening", "night", "dopahar", "दोपहर").any { low.contains(it) }
                if (mark == "pm" && hour < 12) hour += 12
                else if (mark == "am" && hour == 12) hour = 0
                else if (mark != "am" && mark != "pm") {
                    if (late && hour < 12) hour += 12
                    else if (!morning && hour in 1..6) hour += 12
                }
                text = text.replace(m.value, "", ignoreCase = true)
            } else if (day > 0) {
                hour = 9
            }
            if (hour >= 0) {
                cal.set(Calendar.HOUR_OF_DAY, hour.coerceIn(0, 23))
                cal.set(Calendar.MINUTE, minute.coerceIn(0, 59))
                cal.set(Calendar.SECOND, 0)
                cal.add(Calendar.DAY_OF_YEAR, day)
                if (day == 0 && cal.timeInMillis <= now.timeInMillis) cal.add(Calendar.DAY_OF_YEAR, 1)
                found = true
            }
        }
        if (!found) cal.add(Calendar.HOUR_OF_DAY, 1)

        var title = text
        listOf("kal", "parso", "tomorrow", "subah", "shaam", "raat", "dopahar", "baad", "mein",
            "कल", "परसों", "सुबह", "शाम", "रात", "दोपहर", "बाद", "में").forEach {
            title = title.replace(Regex("(?i)(^|\\s)" + it + "(?=\\s|$)"), " ")
        }
        title = title.trim().replace(Regex("\\s+"), " ")
        return Result(title.ifBlank { raw.trim() }, cal.timeInMillis)
    }
}
""")

w(SRC + "MainActivity.kt", """
package com.yaaddost.app

import android.Manifest
import android.app.Activity
import android.app.NotificationManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.speech.RecognizerIntent
import android.text.format.DateFormat
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.util.Date

class MainActivity : ComponentActivity() {
    private var tick by mutableStateOf(0)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ReminderReceiver.ensureChannel(this)
        setContent { MaterialTheme(colorScheme = darkColorScheme()) { Surface { Screen() } } }
    }

    override fun onResume() {
        super.onResume()
        tick++
    }

    private fun speak(text: String) {
        runCatching {
            startService(Intent(this, SpeakService::class.java).putExtra("text", text))
        }
    }

    private fun open(i: Intent) {
        try {
            startActivity(i)
        } catch (e: Exception) {
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                Uri.parse("package:$packageName")))
        }
    }

    private suspend fun addTask(text: String) {
        val p = TimeParser.parse(text)
        val task = Task(title = p.title, dueAt = p.whenMs)
        val id = AppDb.get(this).taskDao().insert(task).toInt()
        Scheduler.schedule(this, task.copy(id = id))
        val time = DateFormat.format("dd MMM, hh:mm a", Date(p.whenMs)).toString()
        Toast.makeText(this, "${p.title}: $time", Toast.LENGTH_LONG).show()
    }

    private suspend fun toggle(t: Task) {
        val dao = AppDb.get(this).taskDao()
        dao.update(t.copy(done = !t.done))
        if (!t.done) {
            Scheduler.cancel(this, t)
            (getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager).cancel(t.id)
            Prefs.addPoints(this, 10)
            Prefs.markDoneToday(this)
            speak(Guide.done(t.title, 10, Prefs.streak(this)))
        } else {
            Prefs.addPoints(this, -10)
            Scheduler.schedule(this, t.copy(done = false))
        }
        tick++
    }

    @Composable
    fun Screen() {
        val dao = remember { AppDb.get(this).taskDao() }
        val tasks by dao.all().collectAsState(initial = emptyList())
        val scope = rememberCoroutineScope()
        var input by remember { mutableStateOf("") }
        var focus by remember { mutableStateOf(Prefs.focusMin(this)) }

        val perm = rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()) { }
        val voice = rememberLauncherForActivityResult(
            ActivityResultContracts.StartActivityForResult()) { r ->
            val said = r.data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull()
            if (r.resultCode == Activity.RESULT_OK && !said.isNullOrBlank()) {
                scope.launch { addTask(said) }
            }
        }

        LaunchedEffect(Unit) {
            if (Build.VERSION.SDK_INT >= 33) perm.launch(Manifest.permission.POST_NOTIFICATIONS)
            val next = withContext(Dispatchers.IO) { dao.all().first() }.firstOrNull { !it.done }
            if (next != null) speak("Tumhara agla kaam hai: ${next.title}. Jao, use poora karo.")
        }

        Column(Modifier.fillMaxSize().statusBarsPadding().padding(16.dp)) {
            Text("Yaad Dost", style = MaterialTheme.typography.headlineMedium)
            key(tick) {
                Text("Points: ${Prefs.points(this@MainActivity)}   Streak: ${Prefs.liveStreak(this@MainActivity)}   Best: ${Prefs.best(this@MainActivity)}")
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Focus: $focus min", Modifier.weight(1f))
                OutlinedButton(onClick = {
                    Prefs.setFocusMin(this@MainActivity, focus - 5)
                    focus = Prefs.focusMin(this@MainActivity)
                }) { Text("-5") }
                Spacer(Modifier.width(8.dp))
                OutlinedButton(onClick = {
                    Prefs.setFocusMin(this@MainActivity, focus + 5)
                    focus = Prefs.focusMin(this@MainActivity)
                }) { Text("+5") }
            }
            OutlinedTextField(value = input, onValueChange = { input = it },
                modifier = Modifier.fillMaxWidth(),
                label = { Text("Kya karna hai? Time ke saath") })
            Row {
                Button(onClick = {
                    val t = input
                    if (t.isNotBlank()) { input = ""; scope.launch { addTask(t) } }
                }) { Text("Add") }
                Spacer(Modifier.width(8.dp))
                Button(onClick = {
                    try {
                        voice.launch(Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                            .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                            .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN"))
                    } catch (e: Exception) {
                        Toast.makeText(this@MainActivity, "Voice input nahi mila", Toast.LENGTH_LONG).show()
                    }
                }) { Text("Bol ke add karo") }
            }
            Row {
                TextButton(onClick = {
                    open(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                        .putExtra(Settings.EXTRA_APP_PACKAGE, packageName))
                }) { Text("Notification") }
                TextButton(onClick = {
                    open(Intent().setComponent(ComponentName("com.miui.securitycenter",
                        "com.miui.permcenter.autostart.AutoStartManagementActivity")))
                }) { Text("Autostart") }
                TextButton(onClick = {
                    open(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.parse("package:$packageName")))
                }) { Text("Battery") }
            }
            LazyColumn {
                items(tasks, key = { it.id }) { t ->
                    Card(Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
                        Row(Modifier.padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = t.done, onCheckedChange = { scope.launch { toggle(t) } })
                            Column(Modifier.weight(1f)) {
                                Text(t.title)
                                Text(DateFormat.format("dd MMM, hh:mm a", Date(t.dueAt)).toString(),
                                    style = MaterialTheme.typography.bodySmall)
                            }
                            TextButton(onClick = {
                                scope.launch {
                                    Scheduler.cancel(this@MainActivity, t)
                                    dao.delete(t)
                                }
                            }) { Text("Hatao") }
                        }
                    }
                }
            }
        }
    }
}
""")

print("All files created")
