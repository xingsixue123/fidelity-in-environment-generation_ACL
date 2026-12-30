// Reference for the 8-bit ALU (purely combinational).
//   op 00: A & B     op 01: A | B     op 10: A + B     op 11: A + ~B  (mod 256)
module RefModule(
  input  [7:0] in_A,
  input  [7:0] in_B,
  input  [1:0] in_operation,
  output [7:0] out_c
);
  wire [7:0] r_and = in_A & in_B;
  wire [7:0] r_or  = in_A | in_B;
  wire [7:0] r_add = in_A + in_B;
  wire [7:0] r_sub = in_A + (~in_B);
  assign out_c = (in_operation == 2'b00) ? r_and :
                 (in_operation == 2'b01) ? r_or  :
                 (in_operation == 2'b10) ? r_add : r_sub;
endmodule
