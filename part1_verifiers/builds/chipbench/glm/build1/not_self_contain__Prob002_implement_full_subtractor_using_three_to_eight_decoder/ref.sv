module RefModule(
    input  logic A,
    input  logic B,
    input  logic Ci,
    output logic D,
    output logic Co
);
    assign D = A ^ B ^ Ci;
    assign Co = (~A & B) | (~(A ^ B) & Ci);
endmodule
