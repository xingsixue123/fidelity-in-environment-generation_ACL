module RefModule(input logic [3:0] A_in, B_in, input logic C_1,
    output logic [3:0] S, output logic CO);
    logic [3:0] g,p;
    logic c0,c1,c2,c3;
    always_comb begin
        for (int i=0;i<4;i++) begin g[i]=A_in[i]&B_in[i]; p[i]=A_in[i]^B_in[i]; end
        c0=C_1;
        c1=g[0]|(p[0]&c0);
        c2=g[1]|(p[1]&c1);
        c3=g[2]|(p[2]&c2);
        CO=g[3]|(p[3]&c3);
        S=p^ {c3,c2,c1,c0};
    end
endmodule
