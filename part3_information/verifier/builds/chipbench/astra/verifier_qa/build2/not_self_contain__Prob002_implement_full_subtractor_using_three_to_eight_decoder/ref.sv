`timescale 1ns/1ps
module RefModule(
    input wire A,
    input wire B,
    input wire Ci,
    output logic D,
    output logic Co);
wire [7:0] decoded_n;
decoder_38 decoder(.E(1'b1),.A0(Ci),.A1(B),.A2(A),
 .Y0n(decoded_n[0]),.Y1n(decoded_n[1]),.Y2n(decoded_n[2]),.Y3n(decoded_n[3]),
 .Y4n(decoded_n[4]),.Y5n(decoded_n[5]),.Y6n(decoded_n[6]),.Y7n(decoded_n[7]));
assign D=~(decoded_n[1]&decoded_n[2]&decoded_n[4]&decoded_n[7]);
assign Co=~(decoded_n[1]&decoded_n[2]&decoded_n[3]&decoded_n[7]);
endmodule
