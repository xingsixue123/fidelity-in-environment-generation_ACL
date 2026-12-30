module RefModule(input A, input B, input Ci, output logic D, output logic Co);
assign D=A^B^Ci;assign Co=(~A&B)|(~A&Ci)|(B&Ci);
endmodule
