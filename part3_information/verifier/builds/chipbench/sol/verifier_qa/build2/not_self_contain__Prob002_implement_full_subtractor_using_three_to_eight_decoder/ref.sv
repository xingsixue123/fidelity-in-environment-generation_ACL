module RefModule(A,B,Ci,D,Co);
input A;input B;input Ci;
output D;output Co;
wire [7:0] dec_n; decoder_38 ref_decoder(.E(1'b1),.A0(A),.A1(B),.A2(Ci),.Y0n(dec_n[0]),.Y1n(dec_n[1]),.Y2n(dec_n[2]),.Y3n(dec_n[3]),.Y4n(dec_n[4]),.Y5n(dec_n[5]),.Y6n(dec_n[6]),.Y7n(dec_n[7]));
assign D=A^B^Ci; assign Co=(~A&B)|(~A&Ci)|(B&Ci);
endmodule
