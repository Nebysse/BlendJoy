package com.blenjoy.pad.presentation.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

object DualSenseColors {
    val DeepVoid = Color(0xFF070A10)
    val ChassisDark = Color(0xFF101520)
    val ChassisSurface = Color(0xFF182030)
    val ChassisElevated = Color(0xFF222D42)
    val BorderSubtle = Color(0xFF2D3A54)
    val TextPrimary = Color(0xFFF0F4FC)
    val TextSecondary = Color(0xFF93A3BF)

    // Classic PlayStation DualSense accents
    val PsBlue = Color(0xFF00B8FF)
    val TriangleTeal = Color(0xFF39E6B0)
    val CircleCoral = Color(0xFFFF5E6C)
    val CrossBlue = Color(0xFF4CA8FF)
    val SquarePink = Color(0xFFE076FF)

    val BlenderOrange = Color(0xFFFF7A1A)
    val RecordRed = Color(0xFFFF3344)
    val ConnectedGreen = Color(0xFF2DE085)
}

private val BlenJoyColorScheme = darkColorScheme(
    primary = DualSenseColors.PsBlue,
    onPrimary = DualSenseColors.DeepVoid,
    secondary = DualSenseColors.BlenderOrange,
    onSecondary = DualSenseColors.DeepVoid,
    background = DualSenseColors.DeepVoid,
    onBackground = DualSenseColors.TextPrimary,
    surface = DualSenseColors.ChassisDark,
    onSurface = DualSenseColors.TextPrimary,
    surfaceVariant = DualSenseColors.ChassisSurface,
    onSurfaceVariant = DualSenseColors.TextSecondary,
    outline = DualSenseColors.BorderSubtle,
    error = DualSenseColors.RecordRed,
)

@Composable
fun BlenJoyTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = BlenJoyColorScheme,
        content = content,
    )
}
