module RefModule(in_A,in_B,in_operation,out_c);
input wire [7:0] in_A;
input wire [7:0] in_B;
input wire [1:0] in_operation;
output reg [7:0] out_c;
always @* case(in_operation)0:out_c=in_A&in_B;1:out_c=in_A|in_B;2:out_c=in_A+in_B;3:out_c=in_A+~in_B;endcase
endmodule
