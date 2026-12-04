package com.itsjustajack.creativehelper.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

// A calm palette in the spirit of Now in Android: soft purple with a warm accent, no harsh reds.
private val Light = lightColorScheme(
    primary = Color(0xFF5B4B8A),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFE8DEFF),
    onPrimaryContainer = Color(0xFF1A0A47),
    secondary = Color(0xFF7D5260),
    secondaryContainer = Color(0xFFFFD9E2),
    onSecondaryContainer = Color(0xFF31101D),
    tertiary = Color(0xFF6B5E2F),
    tertiaryContainer = Color(0xFFF5E2A7),
    onTertiaryContainer = Color(0xFF231B00),
    background = Color(0xFFFFFBFF),
    surface = Color(0xFFFFFBFF),
    surfaceVariant = Color(0xFFE7E0EB),
    onSurfaceVariant = Color(0xFF49454E),
    // Plain messages use the calm tertiary colours, never a red error colour.
    error = Color(0xFF6B5E2F),
)

private val Dark = darkColorScheme(
    primary = Color(0xFFCDBDFF),
    onPrimary = Color(0xFF2C1A5F),
    primaryContainer = Color(0xFF433377),
    onPrimaryContainer = Color(0xFFE8DEFF),
    secondary = Color(0xFFEFB8C8),
    secondaryContainer = Color(0xFF633B48),
    tertiary = Color(0xFFD8C68D),
    tertiaryContainer = Color(0xFF524619),
    onTertiaryContainer = Color(0xFFF5E2A7),
    background = Color(0xFF1C1B1E),
    surface = Color(0xFF1C1B1E),
    error = Color(0xFFD8C68D),
)

private val Type = Typography(
    headlineMedium = TextStyle(fontSize = 28.sp, lineHeight = 36.sp, fontWeight = FontWeight.SemiBold),
    titleLarge = TextStyle(fontSize = 22.sp, lineHeight = 28.sp, fontWeight = FontWeight.SemiBold),
    titleMedium = TextStyle(fontSize = 18.sp, lineHeight = 24.sp, fontWeight = FontWeight.Medium),
    bodyLarge = TextStyle(fontSize = 18.sp, lineHeight = 26.sp),
    bodyMedium = TextStyle(fontSize = 16.sp, lineHeight = 22.sp),
    labelLarge = TextStyle(fontSize = 18.sp, lineHeight = 24.sp, fontWeight = FontWeight.Medium),
)

@Composable
fun CreativeHelperTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) Dark else Light,
        typography = Type,
        content = content,
    )
}
