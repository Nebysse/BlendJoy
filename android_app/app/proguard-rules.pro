# Keep Kotlinx Serialization models
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt
-keepclassmembers class kotlinx.serialization.json.** {
    *** Companion;
}
-keepclasseswithmembers class kotlinx.serialization.json.** {
    kotlinx.serialization.KSerializer serializer(...);
}
-keep,includedescriptorclasses class com.blenjoy.pad.**$$serializer { *; }
-keepclassmembers class com.blenjoy.pad.** {
    *** Companion;
}
-keepclasseswithmembers class com.blenjoy.pad.** {
    kotlinx.serialization.KSerializer serializer(...);
}
