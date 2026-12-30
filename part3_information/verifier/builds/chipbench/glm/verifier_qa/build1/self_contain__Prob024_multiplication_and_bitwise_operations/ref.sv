module RefModule(input [7:0] A,output logic [15:0] B);
  always @(*) B=A*8'hfb;
endmodule
