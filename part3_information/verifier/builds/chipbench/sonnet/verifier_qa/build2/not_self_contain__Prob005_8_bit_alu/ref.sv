// Reference: 8-bit ALU assembled from the PROVIDED submodules bit_8_AND, bit_8_OR, bit_8_ADDER, mux_2X1.
// The provided modules are supplied by the submission (same names and ports) and are instantiated here.
//   in_operation[0] selects OR/AND and the adder mode (1 = A + ~B), in_operation[1] selects arithmetic over logic.
module RefModule (
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output [7:0] out_c
);
    wire [7:0] w_and, w_or, w_logic, w_arith;
    bit_8_AND   u_and (.aANDb(w_and), .A(in_A), .B(in_B));
    bit_8_OR    u_or  (.aORb(w_or),   .A(in_A), .B(in_B));
    mux_2X1     u_lm  (.O(w_logic),   .I0(w_and), .I1(w_or), .sel(in_operation[0]));
    bit_8_ADDER u_add (.aPlusb(w_arith), .A(in_A), .B(in_B), .carry_in(in_operation[0]));
    mux_2X1     u_om  (.O(out_c),     .I0(w_logic), .I1(w_arith), .sel(in_operation[1]));
endmodule
