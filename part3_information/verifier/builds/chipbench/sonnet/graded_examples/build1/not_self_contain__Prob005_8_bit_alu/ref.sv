`timescale 1ns/1ps
`default_nettype wire
// 8-bit ALU: 00 -> A & B, 01 -> A | B, 10 -> A + B, 11 -> A + ~B (= A - B - 1, mod 256).  Purely combinational.
module RefModule (
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output [7:0] out_c
);
    reg [7:0] res;
    always @* begin
        case (in_operation)
            2'b00:   res = in_A & in_B;
            2'b01:   res = in_A | in_B;
            2'b10:   res = in_A + in_B;
            default: res = in_A + ~in_B;
        endcase
    end
    assign out_c = res;
endmodule
