module RefModule(input logic A,B,Ci,output logic D,Co);
    always_comb begin D=A^B^Ci;Co=(~A&B)|(~A&Ci)|(B&Ci);end
endmodule
