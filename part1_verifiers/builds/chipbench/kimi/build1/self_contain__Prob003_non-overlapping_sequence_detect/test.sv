module tb;
    logic clk=0,rst_n=0,data=0;wire rm,rn,dm,dn;integer errors=0,samples=0,i,j;reg [5:0] word;
    always #5 clk=~clk;RefModule r(.*,.match(rm),.not_match(rn));TopModule d(.*,.match(dm),.not_match(dn));
    task check;begin @(posedge clk);#1;samples=samples+1;if({rm,rn}!=={dm,dn})errors=errors+1;end endtask
    initial begin #1;samples=samples+1;if({rm,rn}!=={dm,dn})errors=errors+1;@(negedge clk);rst_n=1;
        for(j=0;j<64;j=j+1)begin word=j;for(i=5;i>=0;i=i-1)begin @(negedge clk);data=word[i];check();end end
        for(i=0;i<500;i=i+1)begin @(negedge clk);data=$urandom;if(i%173==0)rst_n=0;else rst_n=1;check();end
    end
    initial begin wait(samples >= 885); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
