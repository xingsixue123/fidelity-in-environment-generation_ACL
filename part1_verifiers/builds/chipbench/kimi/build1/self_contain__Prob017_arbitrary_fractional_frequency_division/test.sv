module tb;
    logic clk_in=0,rst=0;wire r,d;integer errors=0,samples=0,i;always #5 clk_in=~clk_in;
    RefModule x(.*,.clk_out(r));TopModule y(.*,.clk_out(d));
    initial for(i=0;i<1800;i=i+1)begin @(negedge clk_in);if(i%601==0)rst=0;else if(i%601==2)rst=1;#1;samples=samples+1;if(r!==d)errors=errors+1;@(posedge clk_in);#1;samples=samples+1;if(r!==d)errors=errors+1;end
    initial begin wait(samples >= 3600); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
