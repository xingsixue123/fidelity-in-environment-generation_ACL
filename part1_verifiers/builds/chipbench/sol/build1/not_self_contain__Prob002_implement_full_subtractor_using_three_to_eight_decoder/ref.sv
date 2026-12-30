module RefModule (input A, input B, input Ci, output wire D, output wire Co);

assign D=A^B^Ci;
assign Co=(~A&B)|(~A&Ci)|(B&Ci);
endmodule
