module RefModule (
    input  wire [7:0] in_A,
    input  wire [7:0] in_B,
    input  wire [1:0] in_operation,
    output wire [7:0] out_c
);
    // 00: A & B, 01: A | B, 10: A + B, 11: A + ~B (= A - B - 1 mod 256)
    wire [7:0] logic_res = in_operation[0] ? (in_A | in_B) : (in_A & in_B);
    wire [7:0] arith_res = in_operation[0] ? (in_A + ~in_B) : (in_A + in_B);
    assign out_c = in_operation[1] ? arith_res : logic_res;
endmodule
