module RefModule(A,B);
input wire [7:0] A;
output wire [15:0] B;
assign B=A*16'h00fb;
endmodule
