module RefModule(A_in,B_in,C_1,S,CO);
input wire [3:0] A_in;
input wire [3:0] B_in;
input wire C_1;
output wire [3:0] S;
output wire CO;
assign {CO,S}={1'b0,A_in}+{1'b0,B_in}+C_1;
endmodule
