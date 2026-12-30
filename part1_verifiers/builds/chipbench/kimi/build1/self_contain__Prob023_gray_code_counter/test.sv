module tb;
    logic clk=0,rst_n=0;wire [3:0] r,d;integer errors=0,samples=0,i;always #5 clk=~clk;
    RefModule x(.*,.gray_out(r));TopModule y(.*,.gray_out(d));
    initial for(i=0;i<500;i=i+1)begin @(negedge clk);if(i%97==0)rst_n=0;else rst_n=1;#1;samples=samples+1;if(r!==d)errors=errors+1;@(posedge clk);#1;samples=samples+1;if(r!==d)errors=errors+1;end
    initial begin wait(samples >= 1000); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
