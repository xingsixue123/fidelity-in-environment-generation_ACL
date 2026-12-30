module RefModule(in_A,in_B,in_operation,out_c);
input [7:0] in_A;input [7:0] in_B;input [1:0] in_operation;
output [7:0] out_c;
wire [7:0] and_result,or_result,add_result,mux_result;
bit_8_AND ref_and(.aANDb(and_result),.A(in_A),.B(in_B));
bit_8_OR ref_or(.aORb(or_result),.A(in_A),.B(in_B));
bit_8_ADDER ref_adder(.aPlusb(add_result),.A(in_A),.B(in_B),.carry_in(in_operation[0]));
mux_2X1 ref_mux(.O(mux_result),.I0(and_result),.I1(add_result),.sel(in_operation[1]));
reg [7:0] out_c; always @* case(in_operation) 0: out_c=in_A&in_B; 1: out_c=in_A|in_B; 2: out_c=in_A+in_B; 3: out_c=in_A+~in_B; endcase
endmodule
