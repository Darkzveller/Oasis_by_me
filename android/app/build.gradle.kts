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
        versionCode = 7
        versionName = "1.6"
        // Téléphones 64 bits. Ajouter "x86_64" pour un émulateur sur PC.
        ndk { abiFilters += "arm64-v8a" }
    }

    // Même clé que les versions déjà installées : Android l'exige pour les mettre à jour
    buildTypes.getByName("release") { signingConfig = signingConfigs.getByName("debug") }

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
