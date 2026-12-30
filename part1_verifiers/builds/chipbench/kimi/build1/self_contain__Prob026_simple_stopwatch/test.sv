module tb;
    logic clk=0,rst_n=0;wire [5:0] rs,rm,ds,dm;integer errors=0,samples=0,i;always #5 clk=~clk;
    RefModule r(.*,.second(rs),.minute(rm));TopModule d(.*,.second(ds),.minute(dm));
    initial for(i=0;i<3900;i=i+1)begin @(negedge clk);if(i%1201==0)rst_n=0;else rst_n=1;@(posedge clk);#1;samples=samples+1;if({rs,rm}!=={ds,dm})errors=errors+1;end
    initial begin wait(samples >= 3900); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
