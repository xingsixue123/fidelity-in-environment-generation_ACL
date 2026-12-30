`timescale 1 ps/1 ps
// Reference: 8-bit ALU. 00: A&B, 01: A|B, 10: A+B, 11: A+~B (= A-B-1 mod 256).
module RefModule (
    input  wire [7:0] in_A,
    input  wire [7:0] in_B,
    input  wire [1:0] in_operation,
    output reg  [7:0] out_c
);
    always @* begin
        case (in_operation)
            2'b00:   out_c = in_A & in_B;
            2'b01:   out_c = in_A | in_B;
            2'b10:   out_c = in_A + in_B;
            default: out_c = in_A + ~in_B;
        endcase
    end
endmodule
