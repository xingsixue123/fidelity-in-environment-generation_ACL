module RefModule (
    input wire clk,
    input logic [3:0] A_in,
    input logic [3:0] B_in,
    input logic C_1,
    output logic [3:0] S,
    output logic CO
);
    wire g0=A_in[0]&B_in[0], p0=A_in[0]^B_in[0];
    wire g1=A_in[1]&B_in[1], p1=A_in[1]^B_in[1];
    wire g2=A_in[2]&B_in[2], p2=A_in[2]^B_in[2];
    wire g3=A_in[3]&B_in[3], p3=A_in[3]^B_in[3];
    wire c1=g0|(p0&C_1), c2=g1|(p1&c1), c3=g2|(p2&c2), c4=g3|(p3&c3);
    assign S={p3^c3,p2^c2,p1^c1,p0^C_1};
    assign CO=c4;
endmodule

