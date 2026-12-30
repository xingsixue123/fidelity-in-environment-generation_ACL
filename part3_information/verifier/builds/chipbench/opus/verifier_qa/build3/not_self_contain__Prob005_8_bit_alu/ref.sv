// Reference: 8-bit ALU built from the provided submodules (bit_8_AND, bit_8_OR,
// bit_8_ADDER, mux_2X1), which the submission must define as instructed.
module RefModule (
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output [7:0] out_c
);
    wire [7:0] and_r, or_r, logic_r, arith_r;
    bit_8_AND   u_and  (.aANDb(and_r), .A(in_A), .B(in_B));
    bit_8_OR    u_or   (.aORb(or_r), .A(in_A), .B(in_B));
    bit_8_ADDER u_add  (.aPlusb(arith_r), .A(in_A), .B(in_B), .carry_in(in_operation[0]));
    mux_2X1     u_mlog (.O(logic_r), .I0(and_r), .I1(or_r), .sel(in_operation[0]));
    mux_2X1     u_mout (.O(out_c), .I0(logic_r), .I1(arith_r), .sel(in_operation[1]));
endmodule
