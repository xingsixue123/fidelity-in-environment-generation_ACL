module RefModule(input [3:0] A_in,input [3:0] B_in,input C_1,output logic [3:0] S,output logic CO);
  logic [5:0] sum;
  always @(*) begin sum={1'b0,A_in}+{1'b0,B_in}+C_1; S=sum[3:0]; CO=sum[4]; end
endmodule
