plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

val serverDir = rootProject.file("../server")
val sharedPython = layout.buildDirectory.dir("shared-python")

android {
    namespace = "com.darkzveller.oasisnotes"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.darkzveller.oasisnotes"
        minSdk = 26
        targetSdk = 35
        versionCode = 4
        versionName = "1.3"
        // arm64-v8a : téléphones ; x86_64 : émulateur sur PC
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    // La même interface que la version web, sans copie à maintenir
    sourceSets.getByName("main").assets.srcDir(serverDir.resolve("frontend"))
}

chaquopy {
    defaultConfig {
        version = "3.12"
        pip { install("-r", serverDir.resolve("requirements.txt").path) }
    }
    sourceSets.getByName("main") { srcDir(sharedPython) }
}

// Seul le code de server/backend entre dans l'APK : jamais les scripts de test,
// les captures .har ni les pages OASIS enregistrées, qui sont personnels.
val syncSharedPython by tasks.registering(Sync::class) {
    from(serverDir.resolve("backend")) {
        include("*.py")
        into("backend")
    }
    into(sharedPython)
}
tasks.matching { it.name.matches(Regex("merge.*PythonSources")) }.configureEach {
    dependsOn(syncSharedPython)
}
