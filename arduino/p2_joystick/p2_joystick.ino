// Arduino Uno + joystick shield: send one decimal input bitmap every 20 ms.
// Check your shield's pin labels before changing these assignments.
const byte X_PIN = A0, Y_PIN = A1;
const byte BUTTONS[4] = {2, 3, 4, 5};
const int LOW_LIMIT = 350, HIGH_LIMIT = 674;
// Set true if your joystick moves the opposite way.
const bool INVERT_X = false, INVERT_Y = false;
void setup() {
  Serial.begin(115200);
  for (byte i = 0; i < 4; ++i) pinMode(BUTTONS[i], INPUT_PULLUP);
}
void loop() {
  int x = analogRead(X_PIN), y = analogRead(Y_PIN);
  if (INVERT_X) x = 1023 - x;
  if (INVERT_Y) y = 1023 - y;
  byte mask = 0;
  if (y < LOW_LIMIT) mask |= 1;       // up
  if (y > HIGH_LIMIT) mask |= 2;      // down / block
  if (x < LOW_LIMIT) mask |= 4;       // left
  if (x > HIGH_LIMIT) mask |= 8;      // right
  for (byte i = 0; i < 4; ++i)
    if (digitalRead(BUTTONS[i]) == LOW) mask |= (16 << i);
  Serial.print("P2,"); Serial.println(mask);
  delay(20);
}
