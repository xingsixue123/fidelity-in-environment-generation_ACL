module tb;
    logic clk=0,rst=0,data=0;wire r,d;integer errors=0,samples=0,i,j;reg [7:0] p;
    always #5 clk=~clk;RefModule x(.*,.flag(r));TopModule y(.*,.flag(d));
    task check;begin @(posedge clk);#1;samples=samples+1;if(r!==d)errors=errors+1;end endtask
    initial begin check();@(negedge clk);rst=1;p=8'b10110111;for(i=7;i>=0;i=i-1)begin data=p[i];check();@(negedge clk);end
        for(j=0;j<5;j=j+1)begin p=8'b10111011;for(i=7;i>=0;i=i-1)begin data=p[i];check();@(negedge clk);end end
        for(i=0;i<1200;i=i+1)begin data=$urandom;if(i%251==0)rst=0;else rst=1;check();@(negedge clk);end
    end
    initial begin wait(samples >= 1249); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
