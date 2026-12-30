`timescale 1ns/1ps
module RefModule(
    input wire [7:0] in_A,
    input wire [7:0] in_B,
    input wire [1:0] in_operation,
    output logic [7:0] out_c);
wire [7:0] a_and_b,a_or_b,arithmetic,logical_value;
bit_8_AND u_and(a_and_b,in_A,in_B);
bit_8_OR u_or(a_or_b,in_A,in_B);
bit_8_ADDER u_add(arithmetic,in_A,in_B,in_operation[0]);
mux_2X1 u_logic(logical_value,a_and_b,a_or_b,in_operation[0]);
mux_2X1 u_result(out_c,logical_value,arithmetic,in_operation[1]);
endmodule
