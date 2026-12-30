module tb;
    logic clk=0,rst_n=0,set=0;logic [3:0] set_num=0;wire rz,dz;wire [3:0] rn,dn;integer errors=0,samples=0,i;always #5 clk=~clk;
    RefModule r(.*,.zero(rz),.number(rn));TopModule d(.*,.zero(dz),.number(dn));
    initial for(i=0;i<1000;i=i+1)begin @(negedge clk);set=$urandom;set_num=$urandom;if(i%113==0)rst_n=0;else rst_n=1;#1;samples=samples+1;if({rz,rn}!=={dz,dn})errors=errors+1;@(posedge clk);#1;samples=samples+1;if({rz,rn}!=={dz,dn})errors=errors+1;end
    initial begin wait(samples >= 2000); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
