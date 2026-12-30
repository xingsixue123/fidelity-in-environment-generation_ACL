`timescale 1ns/1ps

module RefModule(
    input [7:0] in_A,
    input [7:0] in_B,
    input [1:0] in_operation,
    output [7:0] out_c
);
    wire [7:0] and_result, or_result, add_result, sub_result, logic_mux, arith_mux;

    bit_8_AND u_and(.aANDb(and_result), .A(in_A), .B(in_B));
    bit_8_OR u_or(.aORb(or_result), .A(in_A), .B(in_B));
    bit_8_ADDER u_add(.aPlusb(add_result), .A(in_A), .B(in_B), .carry_in(1'b0));
    bit_8_ADDER u_sub(.aPlusb(sub_result), .A(in_A), .B(in_B), .carry_in(1'b1));
    mux_2X1 u_logic(.O(logic_mux), .I0(and_result), .I1(or_result), .sel(in_operation[0]));
    mux_2X1 u_arith(.O(arith_mux), .I0(add_result), .I1(sub_result), .sel(in_operation[0]));
    mux_2X1 u_out(.O(out_c), .I0(logic_mux), .I1(arith_mux), .sel(in_operation[1]));
endmodule
