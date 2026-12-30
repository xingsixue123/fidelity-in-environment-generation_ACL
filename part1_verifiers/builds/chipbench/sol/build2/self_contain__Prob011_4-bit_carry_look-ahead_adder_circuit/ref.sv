module RefModule(input [3:0] A_in, input [3:0] B_in, input C_1, output logic [3:0] S, output logic CO);
assign {CO,S}={1'b0,A_in}+{1'b0,B_in}+C_1;
endmodule
