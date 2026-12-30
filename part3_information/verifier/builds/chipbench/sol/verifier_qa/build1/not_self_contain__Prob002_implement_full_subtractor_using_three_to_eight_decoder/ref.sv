module RefModule(input wire A,
input wire B,
input wire Ci,
output logic D,
output logic Co);
assign D=A^B^Ci;assign Co=(~A&B)|(~A&Ci)|(B&Ci);
decoder_38 supplied_decoder(.E(1'b0),.A0(A),.A1(B),.A2(Ci),.Y0n(),.Y1n(),.Y2n(),.Y3n(),.Y4n(),.Y5n(),.Y6n(),.Y7n());
endmodule
