module tb;
    logic clk=0,rst_n=0,set=0,boost=0;logic [9:0] money=0;wire [9:0] rr,dr;wire ry,rrr,dy,drd;integer errors=0,samples=0,i;always #5 clk=~clk;
    RefModule r(.*,.remain(rr),.yellow(ry),.red(rrr));TopModule d(.*,.remain(dr),.yellow(dy),.red(drd));
    initial for(i=0;i<1800;i=i+1)begin @(negedge clk);set=$urandom;boost=$urandom;money=$urandom;if(i%233==0)rst_n=0;else rst_n=1;#1;samples=samples+1;if({rr,ry,rrr}!=={dr,dy,drd})errors=errors+1;@(posedge clk);#1;samples=samples+1;if({rr,ry,rrr}!=={dr,dy,drd})errors=errors+1;end
    initial begin wait(samples >= 3600); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
