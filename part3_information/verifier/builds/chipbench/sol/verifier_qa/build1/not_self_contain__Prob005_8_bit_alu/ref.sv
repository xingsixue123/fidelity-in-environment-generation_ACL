module RefModule(input wire [7:0] in_A,
input wire [7:0] in_B,
input wire [1:0] in_operation,
output logic [7:0] out_c);
always @* case(in_operation) 0:out_c=in_A&in_B;1:out_c=in_A|in_B;2:out_c=in_A+in_B;3:out_c=in_A+~in_B;endcase
bit_8_AND supplied_and(.aANDb(),.A(in_A),.B(in_B));bit_8_OR supplied_or(.aORb(),.A(in_A),.B(in_B));bit_8_ADDER supplied_adder(.aPlusb(),.A(in_A),.B(in_B),.carry_in(in_operation[0]));mux_2X1 supplied_mux(.O(),.I0(in_A),.I1(in_B),.sel(in_operation[0]));
endmodule
