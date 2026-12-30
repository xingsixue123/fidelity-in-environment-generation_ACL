module Ref_bit_8_AND (
    output logic [7:0] aANDb,
    input  logic [7:0] A,
    input  logic [7:0] B
);
    assign aANDb = A & B;
endmodule

module Ref_bit_8_OR (
    output logic [7:0] aORb,
    input  logic [7:0] A,
    input  logic [7:0] B
);
    assign aORb = A | B;
endmodule

module Ref_bit_8_ADDER (
    output logic [7:0] aPlusb,
    input  logic [7:0] A,
    input  logic [7:0] B,
    input  logic       carry_in
);
    assign aPlusb = A + (carry_in ? ~B : B);
endmodule

module Ref_mux_2X1 (
    output logic [7:0] O,
    input  logic [7:0] I0,
    input  logic [7:0] I1,
    input  logic       sel
);
    assign O = sel ? I1 : I0;
endmodule

module RefModule (
    input  logic [7:0] in_A,
    input  logic [7:0] in_B,
    input  logic [1:0] in_operation,
    output logic [7:0] out_c
);
    logic [7:0] res_and, res_or, res_logic, res_arith;

    Ref_bit_8_AND   u_and   (.aANDb(res_and),    .A(in_A), .B(in_B));
    Ref_bit_8_OR    u_or    (.aORb(res_or),      .A(in_A), .B(in_B));
    Ref_mux_2X1     u_mux_l (.O(res_logic),      .I0(res_and), .I1(res_or), .sel(in_operation[0]));
    Ref_bit_8_ADDER u_add   (.aPlusb(res_arith), .A(in_A), .B(in_B), .carry_in(in_operation[0]));
    Ref_mux_2X1     u_mux_o (.O(out_c),          .I0(res_logic), .I1(res_arith), .sel(in_operation[1]));
endmodule
