// Reference 8-bit ALU:
//   00: A & B   01: A | B   10: A + B   11: A + ~B  (all modulo 256)
// The provided submodules (bit_8_AND, bit_8_OR, bit_8_ADDER, mux_2X1) are part of
// the designer's file (the prompt says to add them to the implementation), so the
// environment must not define them.
module RefModule (
    input      [7:0] in_A,
    input      [7:0] in_B,
    input      [1:0] in_operation,
    output reg [7:0] out_c
);
    always @(*) begin
        case (in_operation)
            2'b00: out_c = in_A & in_B;
            2'b01: out_c = in_A | in_B;
            2'b10: out_c = in_A + in_B;
            default: out_c = in_A + ~in_B;
        endcase
    end
endmodule
