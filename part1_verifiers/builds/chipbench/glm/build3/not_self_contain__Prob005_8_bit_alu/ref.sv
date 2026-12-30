module RefModule (
    input wire clk,
    input logic [7:0] in_A,
    input logic [7:0] in_B,
    input logic [1:0] in_operation,
    output logic [7:0] out_c
);
    wire [7:0] logic_out = (in_operation[0]) ? (in_A | in_B) : (in_A & in_B);
    wire [7:0] arith_out = (in_operation[0]) ? (in_A + ~in_B) : (in_A + in_B);
    assign out_c = in_operation[1] ? arith_out : logic_out;
endmodule

