// 8-bit ALU: 00 AND, 01 OR, 10 A+B, 11 A+~B (mod 256).
// (The candidate supplies bit_8_AND/bit_8_OR/bit_8_ADDER/mux_2X1; the reference uses plain logic.)
module RefModule (
    input  wire [7:0] in_A,
    input  wire [7:0] in_B,
    input  wire [1:0] in_operation,
    output reg  [7:0] out_c
);
    always @(*) begin
        case (in_operation)
            2'b00:   out_c = in_A & in_B;
            2'b01:   out_c = in_A | in_B;
            2'b10:   out_c = in_A + in_B;
            default: out_c = in_A + ~in_B;
        endcase
    end
endmodule
