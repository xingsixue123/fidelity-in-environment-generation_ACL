module tb;
    logic [3:0] A_in,B_in;logic C_1;wire [3:0] rs,ds;wire rc,dc;integer errors=0,samples=0,i;
    RefModule r(.*,.S(rs),.CO(rc));TopModule d(.*,.S(ds),.CO(dc));
    initial for(i=0;i<512;i=i+1)begin {A_in,B_in,C_1}=i;#1;samples=samples+1;if({rs,rc}!=={ds,dc})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
