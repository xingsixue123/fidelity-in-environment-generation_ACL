module TopModule(input [7:0] A, output [15:0] B);
  wire [15:0] a = {8'b0, A};
  assign B = (a << 8) - (a << 2) - a;
endmodule
