// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire A,
    input wire B,
    input wire Ci,
    output logic D,
    output logic Co);
assign D=A^B^Ci; assign Co=(!A && (B||Ci)) || (B&&Ci);
endmodule
