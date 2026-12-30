module Ref_bit_8_AND (
    output [7:0] aANDb,
    input  [7:0] A,
    input  [7:0] B
);
    assign aANDb = A & B;
endmodule

module Ref_bit_8_OR (
    output [7:0] aORb,
    input  [7:0] A,
    input  [7:0] B
);
    assign aORb = A | B;
endmodule

module Ref_bit_8_ADDER (
    output [7:0] aPlusb,
    input  [7:0] A,
    input  [7:0] B,
    input        carry_in
);
    wire [7:0] BB = carry_in ? ~B : B;
    assign aPlusb = A + BB;
endmodule

module Ref_mux_2X1 (
    output [7:0] O,
    input  [7:0] I0,
    input  [7:0] I1,
    input        sel
);
    assign O = sel ? I1 : I0;
endmodule

module RefModule (
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output [7:0] out_c
);

    wire [7:0] w_and, w_or, w_add, w_logic;

    Ref_bit_8_AND   u_and   (.aANDb(w_and),  .A(in_A), .B(in_B));
    Ref_bit_8_OR    u_or    (.aORb(w_or),    .A(in_A), .B(in_B));
    Ref_bit_8_ADDER u_add   (.aPlusb(w_add), .A(in_A), .B(in_B), .carry_in(in_operation[0]));
    Ref_mux_2X1     u_mux_l (.O(w_logic),    .I0(w_and),   .I1(w_or),  .sel(in_operation[0]));
    Ref_mux_2X1     u_mux_f (.O(out_c),      .I0(w_logic), .I1(w_add), .sel(in_operation[1]));

endmodule
