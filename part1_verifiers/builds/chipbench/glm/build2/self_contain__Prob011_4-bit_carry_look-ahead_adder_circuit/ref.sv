module RefModule(
    input [3:0] A_in, B_in, input C_1, output logic [3:0] S, output logic CO
);
    wire [3:0] G=A_in&B_in, P=A_in^B_in;
    wire C0=C_1, C1=G[0]|(P[0]&C0), C2=G[1]|(P[1]&C1), C3=G[2]|(P[2]&C2);
    assign S=P^ {C2,C1,C0,C_1};
    assign CO=G[3]|(P[3]&C3);
endmodule
