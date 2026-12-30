// 8-bit ALU built from the provided submodules (bit_8_AND, bit_8_OR, bit_8_ADDER, mux_2X1 - supplied by the submission).
//   in_operation: 00 A&B, 01 A|B, 10 A+B, 11 A+~B (A-B-1 mod 256)
module RefModule (
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output [7:0] out_c
);
    wire [7:0] and_res, or_res, add_res, logic_res;

    bit_8_AND   u_and   (.aANDb(and_res), .A(in_A), .B(in_B));
    bit_8_OR    u_or    (.aORb(or_res),   .A(in_A), .B(in_B));
    bit_8_ADDER u_add   (.aPlusb(add_res), .A(in_A), .B(in_B), .carry_in(in_operation[0]));
    mux_2X1     u_mlog  (.O(logic_res), .I0(and_res),   .I1(or_res),  .sel(in_operation[0]));
    mux_2X1     u_mout  (.O(out_c),     .I0(logic_res), .I1(add_res), .sel(in_operation[1]));
endmodule
