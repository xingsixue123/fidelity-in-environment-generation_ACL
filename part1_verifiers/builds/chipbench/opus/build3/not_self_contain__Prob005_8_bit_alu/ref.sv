// Reference model: 8-bit ALU. 00: A&B, 01: A|B, 10: A+B, 11: A+~B (= A-B-1 mod 256).
// (bit_8_AND/bit_8_OR/bit_8_ADDER/mux_2X1 are supplied by the design itself, not defined here.)
module RefModule (
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output [7:0] out_c
);
    reg [7:0] r;
    always @(*) begin
        case (in_operation)
            2'b00: r = in_A & in_B;
            2'b01: r = in_A | in_B;
            2'b10: r = in_A + in_B;
            default: r = in_A + ~in_B;
        endcase
    end
    assign out_c = r;
endmodule
