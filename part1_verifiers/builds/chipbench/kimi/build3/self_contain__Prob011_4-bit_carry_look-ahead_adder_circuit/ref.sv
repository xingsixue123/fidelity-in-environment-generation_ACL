module RefModule(input wire [3:0] A_in,B_in, input wire C_1,
                 output wire [3:0] S, output wire CO);
    wire [3:0] p,g;
    wire c1,c2,c3;
    assign p=A_in^B_in;
    assign g=A_in&B_in;
    assign c1=g[0]|(p[0]&C_1);
    assign c2=g[1]|(p[1]&g[0])|(p[1]&p[0]&C_1);
    assign c3=g[2]|(p[2]&g[1])|(p[2]&p[1]&g[0])|(p[2]&p[1]&p[0]&C_1);
    assign CO=g[3]|(p[3]&g[2])|(p[3]&p[2]&g[1])|(p[3]&p[2]&p[1]&g[0])|(p[3]&p[2]&p[1]&p[0]&C_1);
    assign S=p^{c3,c2,c1,C_1};
endmodule
