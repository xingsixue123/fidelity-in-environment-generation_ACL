module tb;
    logic clk=0,rst=0,data=0;wire r,d;integer errors=0,samples=0,i;always #5 clk=~clk;
    RefModule x(.*,.flag(r));TopModule y(.*,.flag(d));
    initial for(i=0;i<1500;i=i+1)begin @(negedge clk);data=$urandom;if(i%173==0)rst=0;else rst=1;#1;samples=samples+1;if(r!==d)errors=errors+1;@(posedge clk);#1;samples=samples+1;if(r!==d)errors=errors+1;end
    initial begin wait(samples >= 3000); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
