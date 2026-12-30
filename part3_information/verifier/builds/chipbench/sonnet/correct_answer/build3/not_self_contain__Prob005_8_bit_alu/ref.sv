// Reference model of the 8-bit ALU (plain behavioural description; the candidate carries its own
// bit_8_AND / bit_8_OR / bit_8_ADDER / mux_2X1 modules).
module RefModule (
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output reg [7:0] out_c
);
    always @* begin
        case (in_operation)
            2'b00:   out_c = in_A & in_B;                 // A AND B
            2'b01:   out_c = in_A | in_B;                 // A OR B
            2'b10:   out_c = in_A + in_B;                 // A + B   (mod 256)
            2'b11:   out_c = in_A + (~in_B);              // A + ~B = A - B - 1 (mod 256)
            default: out_c = 8'hxx;
        endcase
    end
endmodule
