module RefModule(input A, B, Ci, output logic D, Co);
    always_comb begin
        D = A ^ B ^ Ci;
        Co = (~A & B) | (Ci & ~(A ^ B));
    end
endmodule
