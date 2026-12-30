module RefModule (input wire A, input wire B, input wire Ci, output logic D, output logic Co);
always @* begin D=A^B^Ci;Co=(~A&B)|(~A&Ci)|(B&Ci);end
decoder_38 ref_decoder(.E(1'b1),.A0(A),.A1(B),.A2(Ci),.Y0n(),.Y1n(),.Y2n(),.Y3n(),.Y4n(),.Y5n(),.Y6n(),.Y7n());
endmodule
