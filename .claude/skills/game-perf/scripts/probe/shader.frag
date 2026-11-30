#version 450
layout(location=0) in vec4 v;
layout(location=0) out vec4 o;
layout(set=0, binding=0) uniform sampler2D t[8];
layout(set=0, binding=1) uniform U { vec4 c[64]; };
layout(constant_id=0) const int K = 1;
void main() {
  vec4 a = v;
  for (int i = 0; i < 12; i++) {
    vec4 s = texture(t[(i * K + i) & 7], a.xy + c[(i + K) & 63].xy * 0.01);
    a = a * s + c[(i * 3 + K) & 63];
    if (a.x > 0.3) a.yz = pow(abs(a.yz), vec2(1.1 + float(K) * 0.001));
    else a = sin(a * 1.3 + float(i)) * s.wzyx;
    a = mix(a, normalize(a + 0.01), s.x);
  }
  o = a;
}
