module RefModule (
    input  wire [7:0] in_A,
    input  wire [7:0] in_B,
    input  wire [1:0] in_operation,
    output wire [7:0] out_c
);
    wire [7:0] and_res, or_res, arith_res, logic_res;

    bit_8_AND u_and (.aANDb(and_res), .A(in_A), .B(in_B));
    bit_8_OR  u_or  (.aORb(or_res), .A(in_A), .B(in_B));
    bit_8_ADDER u_adder (.aPlusb(arith_res), .A(in_A), .B(in_B), .carry_in(in_operation[0]));

    mux_2X1 u_logic_mux (.O(logic_res), .I0(and_res), .I1(or_res), .sel(in_operation[0]));
    mux_2X1 u_out_mux   (.O(out_c), .I0(logic_res), .I1(arith_res), .sel(in_operation[1]));
endmodule
