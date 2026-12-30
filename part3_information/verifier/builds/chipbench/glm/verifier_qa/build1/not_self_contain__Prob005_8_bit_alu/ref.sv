module RefModule(input [7:0] in_A,input [7:0] in_B,input [1:0] in_operation,output logic [7:0] out_c);
  wire [7:0] and_result,or_result,add_result,sub_result;
  Ref_bit_8_AND u_and(.A(in_A),.B(in_B),.aANDb(and_result));
  Ref_bit_8_OR u_or(.A(in_A),.B(in_B),.aORb(or_result));
  Ref_bit_8_ADDER u_add(.A(in_A),.B(in_B),.carry_in(1'b0),.aPlusb(add_result));
  Ref_bit_8_ADDER u_sub(.A(in_A),.B(in_B),.carry_in(1'b1),.aPlusb(sub_result));
  always @(*) case(in_operation)
    2'b00: out_c=and_result; 2'b01: out_c=or_result;
    2'b10: out_c=add_result; default: out_c=sub_result;
  endcase
endmodule

module Ref_bit_8_AND(output logic [7:0] aANDb,input [7:0] A,input [7:0] B); always @(*) aANDb=A&B; endmodule
module Ref_bit_8_OR(output logic [7:0] aORb,input [7:0] A,input [7:0] B); always @(*) aORb=A|B; endmodule
module Ref_bit_8_ADDER(output logic [7:0] aPlusb,input [7:0] A,input [7:0] B,input carry_in);
  logic [7:0] BB; always @(*) begin BB=carry_in?~B:B; aPlusb=A+BB; end
endmodule
