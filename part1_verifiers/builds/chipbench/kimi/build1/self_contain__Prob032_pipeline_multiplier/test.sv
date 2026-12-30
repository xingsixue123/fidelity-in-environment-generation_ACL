module tb;
    logic clk=0,rst_n=0;logic [3:0] mul_a=0,mul_b=0;wire [7:0] r,d;integer errors=0,samples=0,i;always #5 clk=~clk;RefModule x(.*,.mul_out(r));TopModule y(.*,.mul_out(d));
    initial for(i=0;i<1200;i=i+1)begin @(negedge clk);mul_a=$urandom;mul_b=$urandom;if(i%211==0)rst_n=0;else rst_n=1;@(posedge clk);#1;samples=samples+1;if(r!==d)errors=errors+1;end
    initial begin wait(samples >= 1200); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
